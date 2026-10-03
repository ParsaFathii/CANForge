// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'dart:async';
import 'dart:convert';
import 'dart:io' show SocketException;

import 'package:http/http.dart' as http;

import '../models/bus_info.dart';
import '../models/diagnostics.dart';
import '../models/ecu.dart';
import '../models/frame.dart';
import '../models/replay.dart';
import '../models/signal.dart';
import '../models/stats.dart';

/// Error thrown for every failing CANForge backend interaction.
///
/// [message] is always safe to show to the user: 400 responses surface the
/// backend `detail` string directly, 422 validation errors are summarized and
/// network failures produce a connection hint.
class ApiException implements Exception {
  /// Creates an API exception.
  const ApiException(
    this.message, {
    this.statusCode,
    this.isNetworkError = false,
  });

  /// Human readable description of the failure.
  final String message;

  /// HTTP status code, when the server answered.
  final int? statusCode;

  /// Whether the backend could not be reached at all.
  final bool isNetworkError;

  @override
  String toString() => message;
}

/// Typed REST client covering every endpoint of the CANForge contract.
class ApiClient {
  /// Creates a client for the backend at [baseUrl].
  ///
  /// [httpClient] is injectable for tests (`http.MockClient`).
  ApiClient({String baseUrl = defaultBaseUrl, http.Client? httpClient})
      : baseUrl = normalizeBaseUrl(baseUrl),
        _client = httpClient ?? http.Client();

  /// Default base URL — the Android emulator loopback, pointing at a backend
  /// running on the host machine (`localhost:8000`).
  static const String defaultBaseUrl = 'http://10.0.2.2:8000';

  /// Prefix shared by every CANForge REST endpoint.
  static const String apiPrefix = '/api/v1';

  static const Duration _timeout = Duration(seconds: 10);

  static const Map<String, String> _jsonHeaders = {
    'Accept': 'application/json',
    'Content-Type': 'application/json',
  };

  final http.Client _client;

  /// Normalized base URL (scheme present, no trailing slash).
  String baseUrl;

  /// Adds a scheme and strips trailing slashes from user-provided URLs.
  static String normalizeBaseUrl(String url) {
    var normalized = url.trim();
    if (normalized.isEmpty) {
      normalized = defaultBaseUrl;
    }
    if (!normalized.startsWith('http://') &&
        !normalized.startsWith('https://')) {
      normalized = 'http://$normalized';
    }
    while (normalized.endsWith('/')) {
      normalized = normalized.substring(0, normalized.length - 1);
    }
    return normalized;
  }

  /// Releases the underlying HTTP client.
  void close() => _client.close();

  Uri _uri(String path, [Map<String, String>? query]) {
    final uri = Uri.parse('$baseUrl$apiPrefix$path');
    if (query == null || query.isEmpty) {
      return uri;
    }
    return uri.replace(queryParameters: query);
  }

  ApiException _unreachable() => ApiException(
        'Cannot reach the CANForge backend at $baseUrl. Check that the server '
        'is running and the address is correct.',
        isNetworkError: true,
      );

  // -- Generic plumbing ------------------------------------------------------

  Future<Map<String, dynamic>> _getJson(
    String path, {
    Map<String, String>? query,
  }) async {
    try {
      final response = await _client
          .get(_uri(path, query), headers: _jsonHeaders)
          .timeout(_timeout);
      return _decodeResponse(response, path);
    } on SocketException {
      throw _unreachable();
    } on http.ClientException {
      throw _unreachable();
    } on TimeoutException {
      throw _timeoutException();
    }
  }

  Future<Map<String, dynamic>> _postJson(
    String path,
    Map<String, dynamic> body,
  ) async {
    try {
      final response = await _client
          .post(_uri(path), headers: _jsonHeaders, body: jsonEncode(body))
          .timeout(_timeout);
      return _decodeResponse(response, path);
    } on SocketException {
      throw _unreachable();
    } on http.ClientException {
      throw _unreachable();
    } on TimeoutException {
      throw _timeoutException();
    }
  }

  ApiException _timeoutException() => ApiException(
        'The CANForge backend did not respond within ${_timeout.inSeconds} '
        'seconds. It may be overloaded or unreachable.',
        isNetworkError: true,
      );

  Map<String, dynamic> _decodeResponse(http.Response response, String path) {
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw _exceptionFor(response, path);
    }
    if (response.bodyBytes.isEmpty) {
      return <String, dynamic>{};
    }
    try {
      final dynamic decoded = jsonDecode(utf8.decode(response.bodyBytes));
      if (decoded is Map<String, dynamic>) {
        return decoded;
      }
      if (decoded is Map) {
        return Map<String, dynamic>.from(decoded);
      }
    } on Exception {
      throw ApiException(
        'The CANForge backend returned an unreadable response for $path.',
      );
    }
    throw ApiException(
      'The CANForge backend returned an unexpected response for $path.',
    );
  }

  ApiException _exceptionFor(http.Response response, String path) {
    var detail = '';
    try {
      final dynamic decoded = jsonDecode(utf8.decode(response.bodyBytes));
      if (decoded is Map) {
        final dynamic rawDetail = decoded['detail'];
        if (rawDetail is String) {
          detail = rawDetail;
        } else if (rawDetail is List) {
          final parts = <String>[];
          for (final entry in rawDetail) {
            if (entry is Map) {
              final dynamic msg = entry['msg'];
              final dynamic loc = entry['loc'];
              var field = '';
              if (loc is List && loc.length > 1) {
                field = '${loc[1]}: ';
              }
              parts.add('$field${msg is String ? msg : 'invalid value'}');
            }
          }
          detail = parts.join('; ');
        }
      }
    } on Exception {
      detail = '';
    }

    switch (response.statusCode) {
      case 400:
        return ApiException(
          detail.isEmpty
              ? 'The request was rejected by the backend ($path).'
              : detail,
          statusCode: 400,
        );
      case 404:
        return ApiException(
          detail.isEmpty
              ? 'The requested resource was not found ($path).'
              : detail,
          statusCode: 404,
        );
      case 422:
        return ApiException(
          'Invalid input${detail.isEmpty ? '.' : ': $detail'}',
          statusCode: 422,
        );
      default:
        final suffix = detail.isEmpty ? '' : ' ($detail)';
        return ApiException(
          'Backend error (HTTP ${response.statusCode}) for $path$suffix.',
          statusCode: response.statusCode,
        );
    }
  }

  // -- Endpoints (contract order) --------------------------------------------

  /// `GET /api/v1/health`
  Future<HealthInfo> health() async =>
      HealthInfo.fromJson(await _getJson('/health'));

  /// `GET /api/v1/buses`
  Future<List<BusInfo>> buses() async {
    final json = await _getJson('/buses');
    return [
      for (final bus in _objectList(json['buses'])) BusInfo.fromJson(bus),
    ];
  }

  /// `GET /api/v1/ecus`
  Future<List<Ecu>> ecus() async {
    final json = await _getJson('/ecus');
    return [
      for (final ecu in _objectList(json['ecus'])) Ecu.fromJson(ecu),
    ];
  }

  /// `GET /api/v1/frames?limit=&can_id=&direction=` (newest first).
  Future<FramePage> frames({
    int limit = 200,
    int? canId,
    String? direction,
  }) async {
    final query = <String, String>{
      'limit': limit.clamp(1, 1000).toString(),
      if (canId != null) 'can_id': canId.toString(),
      if (direction != null) 'direction': direction,
    };
    return FramePage.fromJson(await _getJson('/frames', query: query));
  }

  /// `POST /api/v1/frames` — validates the payload client-side first, using
  /// the same rules as the backend (id range/width, dlc 0..8, data length,
  /// byte range 0..255).
  Future<FrameSendAck> sendFrame({
    required String bus,
    required int canId,
    required int dlc,
    required List<int> data,
    bool extended = false,
    String direction = 'tx',
  }) async {
    _validateOutgoingFrame(
        canId: canId, dlc: dlc, data: data, extended: extended);
    final json = await _postJson('/frames', <String, dynamic>{
      'bus': bus,
      'can_id': canId,
      'dlc': dlc,
      'data': List<int>.of(data),
      'extended': extended,
      'direction': direction,
    });
    return FrameSendAck.fromJson(json);
  }

  /// `GET /api/v1/signals`
  Future<SignalDatabase> signals() async =>
      SignalDatabase.fromJson(await _getJson('/signals'));

  /// `POST /api/v1/signals/decode`
  Future<DecodeResult> decode(
          {required int canId, required List<int> data}) async =>
      DecodeResult.fromJson(await _postJson(
        '/signals/decode',
        <String, dynamic>{
          'can_id': canId,
          'data': List<int>.of(data),
        },
      ));

  /// `GET /api/v1/statistics`
  Future<Statistics> statistics() async =>
      Statistics.fromJson(await _getJson('/statistics'));

  /// `GET /api/v1/logs`
  Future<LogsInfo> logs() async => LogsInfo.fromJson(await _getJson('/logs'));

  /// `GET /api/v1/logs/export?format=json|csv|txt&session=current|<id>`
  Future<LogExport> exportLogs({
    String format = 'json',
    String session = 'current',
  }) async =>
      LogExport.fromJson(await _getJson(
        '/logs/export',
        query: {'format': format, 'session': session},
      ));

  /// `POST /api/v1/simulation/start` — pass [preset] or omit for the backend
  /// default.
  Future<SimulationStartResult> startSimulation({String? preset}) async =>
      SimulationStartResult.fromJson(await _postJson(
        '/simulation/start',
        preset == null
            ? <String, dynamic>{}
            : <String, dynamic>{'preset': preset},
      ));

  /// `POST /api/v1/simulation/stop`
  Future<SimulationStopResult> stopSimulation() async =>
      SimulationStopResult.fromJson(
          await _postJson('/simulation/stop', <String, dynamic>{}));

  /// `POST /api/v1/simulation/replay` — [source] is `sample` or `session`.
  Future<ReplayStartResult> startReplay({
    required String source,
    double speed = 1.0,
  }) async =>
      ReplayStartResult.fromJson(await _postJson(
        '/simulation/replay',
        <String, dynamic>{'source': source, 'speed': speed},
      ));

  /// `POST /api/v1/simulation/replay/control` — [action] is `pause`,
  /// `resume` or `stop`; [speed] is optional.
  Future<ReplayControlResult> replayControl({
    required String action,
    double? speed,
  }) async =>
      ReplayControlResult.fromJson(await _postJson(
        '/simulation/replay/control',
        <String, dynamic>{
          'action': action,
          if (speed != null) 'speed': speed,
        },
      ));

  /// `POST /api/v1/diagnostics/read` — [service] is `identify`, `read_data`
  /// or `read_dtc`; [did] is required for `read_data`.
  Future<DiagnosticsReadResult> diagnosticsRead({
    required String ecu,
    required String service,
    String? did,
  }) async =>
      DiagnosticsReadResult.fromJson(await _postJson(
        '/diagnostics/read',
        <String, dynamic>{
          'ecu': ecu,
          'service': service,
          if (did != null) 'did': did,
        },
      ));

  /// `POST /api/v1/diagnostics/clear`
  Future<ClearDtcResult> diagnosticsClear({required String ecu}) async =>
      ClearDtcResult.fromJson(await _postJson(
        '/diagnostics/clear',
        <String, dynamic>{'ecu': ecu},
      ));

  /// `GET /api/v1/config`
  Future<ServerConfig> config() async =>
      ServerConfig.fromJson(await _getJson('/config'));

  // -- Helpers ---------------------------------------------------------------

  void _validateOutgoingFrame({
    required int canId,
    required int dlc,
    required List<int> data,
    required bool extended,
  }) {
    if (canId < 0 || canId > 0x1FFFFFFF) {
      throw const ApiException('CAN id must be between 0 and 0x1FFFFFFF.');
    }
    if (!extended && canId > 0x7FF) {
      throw const ApiException(
        'Standard (11-bit) CAN ids must not exceed 0x7FF — mark the frame as '
        'extended for 29-bit ids.',
      );
    }
    if (dlc < 0 || dlc > 8) {
      throw const ApiException('DLC must be between 0 and 8 bytes.');
    }
    if (data.length != dlc) {
      throw ApiException(
        'Data length (${data.length} bytes) must match the DLC ($dlc bytes).',
      );
    }
    for (final byte in data) {
      if (byte < 0 || byte > 255) {
        throw const ApiException('Data bytes must be in the range 0..255.');
      }
    }
  }

  static List<Map<String, dynamic>> _objectList(dynamic value) => [
        if (value is List)
          for (final entry in value)
            if (entry is Map<String, dynamic>)
              entry
            else if (entry is Map)
              Map<String, dynamic>.from(entry),
      ];
}
