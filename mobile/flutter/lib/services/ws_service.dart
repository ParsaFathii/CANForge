// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'dart:async';
import 'dart:convert';

import 'package:web_socket_channel/io.dart';

import '../models/bus_info.dart';
import '../models/ecu.dart';
import '../models/frame.dart';
import '../models/stats.dart';

/// Transport states of the WebSocket connection.
enum WsConnectionState { disconnected, connecting, live }

/// Minimal transport abstraction over a WebSocket so tests can inject a fake
/// channel without depending on `web_socket_channel` internals.
abstract class WsConnection {
  /// Stream of decoded text messages sent by the server.
  Stream<dynamic> get incoming;

  /// Sink the client writes JSON strings to.
  StreamSink<dynamic> get outgoing;

  /// Closes the transport.
  Future<void> close();
}

/// Factory creating a connected [WsConnection] for [uri]; throws when the
/// connection cannot be established.
typedef WsConnectionFactory = Future<WsConnection> Function(Uri uri);

class _IoWebSocketConnection implements WsConnection {
  _IoWebSocketConnection(this._channel);

  final IOWebSocketChannel _channel;

  @override
  Stream<dynamic> get incoming => _channel.stream;

  @override
  StreamSink<dynamic> get outgoing => _channel.sink;

  @override
  Future<void> close() => _channel.sink.close();
}

Future<WsConnection> _defaultConnectionFactory(Uri uri) async {
  final channel = IOWebSocketChannel.connect(uri);
  try {
    await channel.ready.timeout(const Duration(seconds: 8));
  } on Exception {
    // Best-effort cleanup of the failed socket, then surface the error.
    try {
      unawaited(channel.sink.close());
    } on Exception {
      // Ignored: the channel never connected.
    }
    rethrow;
  }
  return _IoWebSocketConnection(channel);
}

/// Client for the CANForge WebSocket (`/ws`).
///
/// Protocol (shared contract):
/// - client → server: `{"type":"subscribe","channels":[...]}`,
///   `{"type":"unsubscribe","channels":[...]}`, `{"type":"ping"}`
/// - server → client: `{"channel":"frames","data":[FRAME,...]}`,
///   `{"channel":"statistics","data":{...}}`,
///   `{"channel":"ecu_status","data":[{...}]}`,
///   `{"channel":"status","data":{...}}`, `{"type":"pong"}`
///
/// Reconnects automatically with exponential backoff (0.5 s → 15 s) while
/// [connect] has been called and [disconnect] has not.
class WsService {
  /// Creates a service for [wsUrl] (e.g. `ws://10.0.2.2:8000/ws`).
  ///
  /// [connectionFactory] is injectable for tests.
  WsService({
    required String wsUrl,
    WsConnectionFactory? connectionFactory,
  })  : _uri = Uri.parse(wsUrl),
        _connect = connectionFactory ?? _defaultConnectionFactory;

  static const List<Duration> _backoffSteps = [
    Duration(milliseconds: 500),
    Duration(seconds: 1),
    Duration(seconds: 2),
    Duration(seconds: 4),
    Duration(seconds: 8),
    Duration(seconds: 15),
  ];

  /// Maps an HTTP(S) base URL to the CANForge WebSocket endpoint.
  static String wsUrlFromHttpBase(String base) {
    var url = base.trim();
    if (url.startsWith('https://')) {
      url = 'wss://${url.substring('https://'.length)}';
    } else if (url.startsWith('http://')) {
      url = 'ws://${url.substring('http://'.length)}';
    } else if (!url.startsWith('ws://') && !url.startsWith('wss://')) {
      url = 'ws://$url';
    }
    while (url.endsWith('/')) {
      url = url.substring(0, url.length - 1);
    }
    return '$url/ws';
  }

  final Uri _uri;
  final WsConnectionFactory _connect;

  final StreamController<WsConnectionState> _statusCtrl =
      StreamController<WsConnectionState>.broadcast();
  final StreamController<List<CanFrame>> _framesCtrl =
      StreamController<List<CanFrame>>.broadcast();
  final StreamController<Statistics> _statsCtrl =
      StreamController<Statistics>.broadcast();
  final StreamController<List<EcuStatusUpdate>> _ecuStatusCtrl =
      StreamController<List<EcuStatusUpdate>>.broadcast();
  final StreamController<ServerStatus> _serverStatusCtrl =
      StreamController<ServerStatus>.broadcast();
  final StreamController<void> _pongCtrl = StreamController<void>.broadcast();

  WsConnectionState _state = WsConnectionState.disconnected;
  bool _running = false;
  bool _disposed = false;
  int _attempt = 0;
  Timer? _reconnectTimer;
  Timer? _pingTimer;
  StreamSubscription<dynamic>? _subscription;
  WsConnection? _connection;
  final Set<String> _channels = <String>{};

  /// Wall-clock time of the last received message (null before the first).
  DateTime? lastMessageAt;

  /// Current transport state.
  WsConnectionState get state => _state;

  /// Transport state changes.
  Stream<WsConnectionState> get statusStream => _statusCtrl.stream;

  /// Batches of frames from the `frames` channel.
  Stream<List<CanFrame>> get framesStream => _framesCtrl.stream;

  /// Snapshots from the `statistics` channel.
  Stream<Statistics> get statisticsStream => _statsCtrl.stream;

  /// Updates from the `ecu_status` channel.
  Stream<List<EcuStatusUpdate>> get ecuStatusStream => _ecuStatusCtrl.stream;

  /// Updates from the `status` channel.
  Stream<ServerStatus> get serverStatusStream => _serverStatusCtrl.stream;

  /// Pong notifications (server answers to `{"type":"ping"}`).
  Stream<void> get pongStream => _pongCtrl.stream;

  /// Starts connecting and auto-reconnecting until [disconnect] is called.
  void connect() {
    if (_disposed || _running) {
      return;
    }
    _running = true;
    unawaited(_attemptConnect());
  }

  /// Stops the connection and any pending reconnect attempts.
  void disconnect() {
    _running = false;
    _reconnectTimer?.cancel();
    _reconnectTimer = null;
    _stopPingTimer();
    unawaited(_subscription?.cancel() ?? Future<void>.value());
    _subscription = null;
    final connection = _connection;
    _connection = null;
    if (connection != null) {
      try {
        unawaited(connection.close());
      } on Exception {
        // Ignored: transport already closed.
      }
    }
    _setState(WsConnectionState.disconnected);
  }

  /// Releases every resource; the service cannot be used afterwards.
  void dispose() {
    if (_disposed) {
      return;
    }
    disconnect();
    _disposed = true;
    unawaited(_statusCtrl.close());
    unawaited(_framesCtrl.close());
    unawaited(_statsCtrl.close());
    unawaited(_ecuStatusCtrl.close());
    unawaited(_serverStatusCtrl.close());
    unawaited(_pongCtrl.close());
  }

  /// Subscribes to [channels]; re-applied automatically after reconnects.
  void subscribe(List<String> channels) {
    _channels.addAll(channels);
    _sendJson(<String, dynamic>{
      'type': 'subscribe',
      'channels': List<String>.of(channels),
    });
  }

  /// Removes [channels] from the active subscription set.
  void unsubscribe(List<String> channels) {
    _channels.removeAll(channels);
    _sendJson(<String, dynamic>{
      'type': 'unsubscribe',
      'channels': List<String>.of(channels),
    });
  }

  /// Sends a keep-alive ping (`{"type":"ping"}`).
  void ping() => _sendJson(<String, dynamic>{'type': 'ping'});

  Future<void> _attemptConnect() async {
    if (!_running || _disposed) {
      return;
    }
    _setState(WsConnectionState.connecting);
    try {
      final connection = await _connect(_uri);
      if (!_running) {
        try {
          await connection.close();
        } on Exception {
          // Ignored.
        }
        return;
      }
      _connection = connection;
      _subscription = connection.incoming.listen(
        _onData,
        onError: (Object error) => _onTransportClosed(),
        onDone: _onTransportClosed,
        cancelOnError: true,
      );
      _attempt = 0;
      _setState(WsConnectionState.live);
      if (_channels.isNotEmpty) {
        _sendJson(<String, dynamic>{
          'type': 'subscribe',
          'channels': _channels.toList(growable: false),
        });
      }
      _startPingTimer();
    } on Object {
      _onTransportClosed();
    }
  }

  void _onData(dynamic event) {
    if (event is! String) {
      return; // CANForge only exchanges JSON text frames.
    }
    lastMessageAt = DateTime.now();
    _handleMessage(event);
  }

  void _onTransportClosed() {
    if (!_running) {
      return;
    }
    _stopPingTimer();
    unawaited(_subscription?.cancel() ?? Future<void>.value());
    _subscription = null;
    _connection = null;
    _setState(WsConnectionState.disconnected);
    _scheduleReconnect();
  }

  void _scheduleReconnect() {
    if (!_running || _disposed || _reconnectTimer != null) {
      return;
    }
    final index =
        _attempt < _backoffSteps.length ? _attempt : _backoffSteps.length - 1;
    final delay = _backoffSteps[index];
    _attempt++;
    _reconnectTimer = Timer(delay, () {
      _reconnectTimer = null;
      unawaited(_attemptConnect());
    });
  }

  void _startPingTimer() {
    _stopPingTimer();
    _pingTimer = Timer.periodic(const Duration(seconds: 25), (_) {
      if (_running) {
        ping();
      }
    });
  }

  void _stopPingTimer() {
    _pingTimer?.cancel();
    _pingTimer = null;
  }

  void _sendJson(Map<String, dynamic> payload) {
    final connection = _connection;
    if (connection == null) {
      return;
    }
    try {
      connection.outgoing.add(jsonEncode(payload));
    } on Exception {
      // Ignored: transport closed — the reconnect logic takes over.
    }
  }

  void _handleMessage(String raw) {
    final dynamic decoded;
    try {
      decoded = jsonDecode(raw);
    } on FormatException {
      return; // Ignore malformed payloads.
    }
    if (decoded is! Map) {
      return;
    }
    final message = Map<String, dynamic>.from(decoded);

    final type = message['type'];
    if (type == 'pong') {
      _add(_pongCtrl, null);
      return;
    }
    if (type != null) {
      return; // Unknown control message.
    }

    final channel = message['channel'];
    final data = message['data'];
    if (channel == 'frames' && data is List) {
      final frames = <CanFrame>[
        for (final entry in data)
          if (entry is Map) CanFrame.fromJson(Map<String, dynamic>.from(entry)),
      ];
      _add(_framesCtrl, frames);
    } else if (channel == 'statistics' && data is Map) {
      _add(_statsCtrl, Statistics.fromJson(Map<String, dynamic>.from(data)));
    } else if (channel == 'ecu_status' && data is List) {
      final updates = <EcuStatusUpdate>[
        for (final entry in data)
          if (entry is Map)
            EcuStatusUpdate.fromJson(Map<String, dynamic>.from(entry)),
      ];
      _add(_ecuStatusCtrl, updates);
    } else if (channel == 'status' && data is Map) {
      _add(_serverStatusCtrl,
          ServerStatus.fromJson(Map<String, dynamic>.from(data)));
    }
  }

  void _setState(WsConnectionState next) {
    if (_state == next) {
      return;
    }
    _state = next;
    if (!_disposed && !_statusCtrl.isClosed) {
      _statusCtrl.add(next);
    }
  }

  void _add<T>(StreamController<T> controller, T event) {
    if (!controller.isClosed) {
      controller.add(event);
    }
  }
}
