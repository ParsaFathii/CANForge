// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'dart:async';

import 'package:flutter/material.dart' show ChangeNotifier, ThemeMode;

import '../models/bus_info.dart';
import '../models/diagnostics.dart';
import '../models/ecu.dart';
import '../models/frame.dart';
import '../models/replay.dart';
import '../models/signal.dart';
import '../models/stats.dart';
import '../services/api_client.dart';
import '../services/ws_service.dart';

/// Central application state: connection handling, the live frame ring
/// buffer, statistics, ECU list, simulation and replay control.
///
/// Data loads (`refresh*`) swallow [ApiException]s and surface them through
/// [connectionError]; mutating operations (`startSimulation`, replay and
/// diagnostics calls) rethrow so screens can show snackbars.
class AppController extends ChangeNotifier {
  /// Creates a controller bound to [baseUrl] (or injected service instances
  /// for tests).
  AppController({
    String baseUrl = ApiClient.defaultBaseUrl,
    ApiClient? apiClient,
    WsService? wsService,
  })  : _api = apiClient ?? ApiClient(baseUrl: baseUrl),
        _ws = wsService ??
            WsService(
              wsUrl: WsService.wsUrlFromHttpBase(
                ApiClient.normalizeBaseUrl(baseUrl),
              ),
            ) {
    _wireStreams();
  }

  /// Capacity of the live frame ring buffer.
  static const int maxFrames = 300;

  ApiClient _api;
  WsService _ws;
  final List<StreamSubscription<void>> _streamSubs =
      <StreamSubscription<void>>[];
  bool _disposed = false;

  HealthInfo? _health;
  String? _connectionError;
  bool _serverReachable = false;
  ThemeMode _themeMode = ThemeMode.dark;

  final List<CanFrame> _frames = <CanFrame>[];
  Statistics _statistics = Statistics.empty;
  List<Ecu> _ecus = <Ecu>[];
  List<BusInfo> _buses = <BusInfo>[];
  SignalDatabase? _signalDb;
  List<LogSession> _sessions = <LogSession>[];
  ServerStatus? _serverStatus;

  bool _simulationBusy = false;
  bool _simulationActive = false;
  String? _sessionId;
  SimulationSummary? _lastSummary;

  ReplayState _replayState = ReplayState.stopped;
  double _replaySpeed = 1.0;
  int? _replayFrameCount;

  // -- Getters ----------------------------------------------------------------

  /// Backend base URL currently in use.
  String get baseUrl => _api.baseUrl;

  /// Last successful health snapshot (null before the first response).
  HealthInfo? get health => _health;

  /// User-facing connection problem, null when the backend answers.
  String? get connectionError => _connectionError;

  /// Whether the REST backend answered the last health check.
  bool get serverReachable => _serverReachable;

  /// App theme preference.
  ThemeMode get themeMode => _themeMode;

  /// Live frames, newest first, capped at [maxFrames].
  List<CanFrame> get frames => List<CanFrame>.unmodifiable(_frames);

  /// Latest bus statistics.
  Statistics get statistics => _statistics;

  /// ECU list, merged with live `ecu_status` WebSocket updates.
  List<Ecu> get ecus => List<Ecu>.unmodifiable(_ecus);

  /// Known virtual buses.
  List<BusInfo> get buses => List<BusInfo>.unmodifiable(_buses);

  /// Signal database for on-device decoding (null until loaded).
  SignalDatabase? get signalDatabase => _signalDb;

  /// Recorded log sessions.
  List<LogSession> get sessions => List<LogSession>.unmodifiable(_sessions);

  /// Server status pushed on the WebSocket `status` channel.
  ServerStatus? get serverStatus => _serverStatus;

  /// WebSocket transport state.
  WsConnectionState get wsState => _ws.state;

  /// Wall-clock time of the last WebSocket message (null before the first).
  DateTime? get lastWsMessageAt => _ws.lastMessageAt;

  /// Whether a start/stop simulation request is in flight.
  bool get simulationBusy => _simulationBusy;

  /// Whether the simulation is currently running.
  bool get simulationActive => _simulationActive;

  /// Session id of the running (or last) simulation.
  String? get sessionId => _sessionId;

  /// Summary of the last stopped simulation session.
  SimulationSummary? get lastSummary => _lastSummary;

  /// Current replay state.
  ReplayState get replayState => _replayState;

  /// Active replay speed factor.
  double get replaySpeed => _replaySpeed;

  /// Frame count of the running replay.
  int? get replayFrameCount => _replayFrameCount;

  /// Live frame batches as pushed by the WebSocket.
  Stream<List<CanFrame>> get frameBatches => _ws.framesStream;

  /// Name of the bus new frames are sent on by default.
  String get primaryBusName =>
      _buses.isNotEmpty ? _buses.first.name : 'sim_bus_1';

  // -- Lifecycle ---------------------------------------------------------------

  /// Connects the WebSocket and performs the initial data load.
  Future<void> initialize() async {
    _ws.connect();
    _ws.subscribe(const <String>['frames', 'statistics', 'ecu_status']);
    await refreshAll();
  }

  @override
  void dispose() {
    if (_disposed) {
      return;
    }
    _disposed = true;
    for (final subscription in _streamSubs) {
      unawaited(subscription.cancel());
    }
    _streamSubs.clear();
    _ws.dispose();
    _api.close();
    super.dispose();
  }

  // -- Settings ----------------------------------------------------------------

  /// Switches between the light, dark and system themes.
  void setThemeMode(ThemeMode mode) {
    _themeMode = mode;
    _safeNotify();
  }

  /// Points the app at a different backend, rebuilding the service layer and
  /// reloading everything.
  Future<void> setBaseUrl(String url) async {
    final normalized = ApiClient.normalizeBaseUrl(url);
    if (normalized == _api.baseUrl) {
      return;
    }
    for (final subscription in _streamSubs) {
      unawaited(subscription.cancel());
    }
    _streamSubs.clear();
    _ws.dispose();
    _api.close();

    _api = ApiClient(baseUrl: normalized);
    _ws = WsService(wsUrl: WsService.wsUrlFromHttpBase(normalized));

    _health = null;
    _serverReachable = false;
    _connectionError = null;
    _frames.clear();
    _statistics = Statistics.empty;
    _ecus = <Ecu>[];
    _buses = <BusInfo>[];
    _signalDb = null;
    _sessions = <LogSession>[];
    _serverStatus = null;
    _simulationActive = false;
    _replayState = ReplayState.stopped;
    _safeNotify();

    _wireStreams();
    await initialize();
  }

  // -- Data refresh (swallow errors, update [connectionError]) ------------------

  /// Reloads every screen's backing data.
  Future<void> refreshAll() async {
    await Future.wait(<Future<void>>[
      checkHealth(),
      refreshFrames(),
      refreshStatistics(),
      refreshEcus(),
      refreshBuses(),
      loadSignalDatabase(),
      loadSessions(),
    ]);
  }

  /// `GET /api/v1/health`
  Future<void> checkHealth() async {
    try {
      final health = await _api.health();
      _health = health;
      _serverReachable = health.isOk;
      _connectionError =
          health.isOk ? null : 'Backend reported status "${health.status}".';
      _safeNotify();
    } on ApiException catch (error) {
      _serverReachable = false;
      _connectionError = error.message;
      _safeNotify();
    }
  }

  /// `GET /api/v1/frames` — replaces the ring buffer with the newest page.
  Future<void> refreshFrames({int? canId, String? direction}) async {
    try {
      final page = await _api.frames(canId: canId, direction: direction);
      _frames
        ..clear()
        ..addAll(page.frames);
      _trimFrames();
      _safeNotify();
    } on ApiException catch (error) {
      _handleDataError(error);
    }
  }

  /// `GET /api/v1/statistics`
  Future<void> refreshStatistics() async {
    try {
      _statistics = await _api.statistics();
      _safeNotify();
    } on ApiException catch (error) {
      _handleDataError(error);
    }
  }

  /// `GET /api/v1/ecus`
  Future<void> refreshEcus() async {
    try {
      _ecus = await _api.ecus();
      _safeNotify();
    } on ApiException catch (error) {
      _handleDataError(error);
    }
  }

  /// `GET /api/v1/buses`
  Future<void> refreshBuses() async {
    try {
      _buses = await _api.buses();
      _safeNotify();
    } on ApiException catch (error) {
      _handleDataError(error);
    }
  }

  /// `GET /api/v1/signals`
  Future<void> loadSignalDatabase() async {
    try {
      _signalDb = await _api.signals();
      _safeNotify();
    } on ApiException catch (error) {
      _handleDataError(error);
    }
  }

  /// `GET /api/v1/logs`
  Future<void> loadSessions() async {
    try {
      final logs = await _api.logs();
      _sessions = logs.sessions;
      _safeNotify();
    } on ApiException catch (error) {
      _handleDataError(error);
    }
  }

  // -- Mutating operations (rethrow [ApiException]) ------------------------------

  /// `POST /api/v1/simulation/start`
  Future<SimulationStartResult> startSimulation() async {
    _simulationBusy = true;
    _safeNotify();
    try {
      final result = await _api.startSimulation(preset: 'demo_vehicle');
      _simulationActive = true;
      _sessionId = result.sessionId;
      _lastSummary = null;
      return result;
    } finally {
      _simulationBusy = false;
      _safeNotify();
    }
  }

  /// `POST /api/v1/simulation/stop`
  Future<SimulationStopResult> stopSimulation() async {
    _simulationBusy = true;
    _safeNotify();
    try {
      final result = await _api.stopSimulation();
      _simulationActive = false;
      _lastSummary = result.summary;
      return result;
    } finally {
      _simulationBusy = false;
      _safeNotify();
    }
  }

  /// `POST /api/v1/simulation/replay` — [source] is `sample` or `session`.
  Future<ReplayStartResult> startReplay({
    required String source,
    required double speed,
  }) async {
    final result = await _api.startReplay(source: source, speed: speed);
    _replayState = ReplayState.running;
    _replaySpeed = result.speed;
    _replayFrameCount = result.frameCount;
    _safeNotify();
    return result;
  }

  /// `POST /api/v1/simulation/replay/control` — [action] is `pause`, `resume`
  /// or `stop`.
  Future<ReplayControlResult> replayControl({
    required String action,
    double? speed,
  }) async {
    final result = await _api.replayControl(action: action, speed: speed);
    _replayState = result.state;
    if (speed != null) {
      _replaySpeed = speed;
    }
    if (result.state == ReplayState.stopped) {
      _replayFrameCount = null;
    }
    _safeNotify();
    return result;
  }

  /// `POST /api/v1/frames` — transmits a frame on the virtual bus.
  Future<FrameSendAck> sendFrame({
    required String bus,
    required int canId,
    required int dlc,
    required List<int> data,
    bool extended = false,
    String direction = 'tx',
  }) =>
      _api.sendFrame(
        bus: bus,
        canId: canId,
        dlc: dlc,
        data: data,
        extended: extended,
        direction: direction,
      );

  /// `POST /api/v1/signals/decode`
  Future<DecodeResult> decodeFrame(CanFrame frame) =>
      _api.decode(canId: frame.canId, data: List<int>.of(frame.data));

  /// `POST /api/v1/diagnostics/read`
  Future<DiagnosticsReadResult> diagnosticsRead({
    required String ecu,
    required String service,
    String? did,
  }) =>
      _api.diagnosticsRead(ecu: ecu, service: service, did: did);

  /// `POST /api/v1/diagnostics/clear`
  Future<ClearDtcResult> diagnosticsClear({required String ecu}) =>
      _api.diagnosticsClear(ecu: ecu);

  /// `GET /api/v1/logs/export`
  Future<LogExport> exportLogs(
          {String format = 'json', String session = 'current'}) =>
      _api.exportLogs(format: format, session: session);

  // -- WebSocket wiring ---------------------------------------------------------

  void _wireStreams() {
    _streamSubs
      ..add(_ws.statusStream.listen((_) => _safeNotify()))
      ..add(_ws.framesStream.listen(_onFramesBatch))
      ..add(_ws.statisticsStream.listen(_onStatistics))
      ..add(_ws.ecuStatusStream.listen(_onEcuStatus))
      ..add(_ws.serverStatusStream.listen(_onServerStatus));
  }

  void _onFramesBatch(List<CanFrame> batch) {
    if (batch.isEmpty) {
      return;
    }
    final sorted = List<CanFrame>.of(batch)
      ..sort((a, b) => b.timestamp.compareTo(a.timestamp));
    _frames.insertAll(0, sorted);
    _trimFrames();
    _safeNotify();
  }

  void _onStatistics(Statistics statistics) {
    _statistics = statistics;
    _safeNotify();
  }

  void _onEcuStatus(List<EcuStatusUpdate> updates) {
    if (updates.isEmpty || _ecus.isEmpty) {
      return;
    }
    final byName = <String, EcuStatusUpdate>{
      for (final update in updates) update.name: update,
    };
    _ecus = <Ecu>[
      for (final ecu in _ecus) _mergedEcu(ecu, byName[ecu.name]),
    ];
    _safeNotify();
  }

  Ecu _mergedEcu(Ecu ecu, EcuStatusUpdate? update) {
    if (update == null) {
      return ecu;
    }
    return ecu.copyWith(
      status: update.status,
      txCount: update.txCount,
      rxCount: update.rxCount,
    );
  }

  void _onServerStatus(ServerStatus status) {
    _serverStatus = status;
    _simulationActive = status.simulationRunning;
    _safeNotify();
  }

  // -- Internals -----------------------------------------------------------------

  void _trimFrames() {
    if (_frames.length > maxFrames) {
      _frames.removeRange(0, _frames.length - maxFrames);
    }
  }

  void _handleDataError(ApiException error) {
    if (error.isNetworkError) {
      _serverReachable = false;
    }
    _connectionError = error.message;
    _safeNotify();
  }

  void _safeNotify() {
    if (!_disposed) {
      notifyListeners();
    }
  }
}
