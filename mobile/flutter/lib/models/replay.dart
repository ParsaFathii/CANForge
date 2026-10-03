// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'package:flutter/foundation.dart';

/// Lifecycle state of a replay session.
enum ReplayState { running, paused, stopped }

/// Maps the backend replay state strings (`running`, `paused`, `stopped`).
ReplayState replayStateFromString(String value) {
  switch (value) {
    case 'running':
      return ReplayState.running;
    case 'paused':
      return ReplayState.paused;
    default:
      return ReplayState.stopped;
  }
}

/// Response of `POST /api/v1/simulation/replay`:
/// `{"started":true,"replay_id":"...","frame_count":500,"speed":1.0}`.
@immutable
class ReplayStartResult {
  /// Creates a replay start result.
  const ReplayStartResult({
    required this.started,
    required this.replayId,
    required this.frameCount,
    required this.speed,
  });

  /// Parses the contract JSON representation.
  factory ReplayStartResult.fromJson(Map<String, dynamic> json) =>
      ReplayStartResult(
        started: _asBool(json['started']),
        replayId: _asString(json['replay_id']),
        frameCount: _asInt(json['frame_count']),
        speed: _asDouble(json['speed'], 1),
      );

  /// Whether the replay actually started.
  final bool started;

  /// Backend-side replay identifier.
  final String replayId;

  /// Number of frames that will be replayed.
  final int frameCount;

  /// Effective speed factor (0.1..10).
  final double speed;
}

/// Response of `POST /api/v1/simulation/replay/control`:
/// `{"ok":true,"state":"paused"}`.
@immutable
class ReplayControlResult {
  /// Creates a replay control result.
  const ReplayControlResult({required this.ok, required this.state});

  /// Parses the contract JSON representation.
  factory ReplayControlResult.fromJson(Map<String, dynamic> json) =>
      ReplayControlResult(
        ok: _asBool(json['ok'], fallback: true),
        state: replayStateFromString(
            _asString(json['state'], fallback: 'stopped')),
      );

  /// Whether the control action succeeded.
  final bool ok;

  /// Replay state after the action.
  final ReplayState state;
}

/// Response of `POST /api/v1/simulation/start`:
///
/// ```json
/// {"started":true,"session_id":"<uuid>","preset":"demo_vehicle",
///  "engine_mode":"native"}
/// ```
@immutable
class SimulationStartResult {
  /// Creates a simulation start result.
  const SimulationStartResult({
    required this.started,
    required this.sessionId,
    required this.preset,
    required this.engineMode,
  });

  /// Parses the contract JSON representation.
  factory SimulationStartResult.fromJson(Map<String, dynamic> json) =>
      SimulationStartResult(
        started: _asBool(json['started']),
        sessionId: _asString(json['session_id']),
        preset: _asString(json['preset']),
        engineMode: _asString(json['engine_mode']),
      );

  /// Whether the simulation actually started.
  final bool started;

  /// Session identifier assigned by the backend.
  final String sessionId;

  /// Preset that was loaded (`demo_vehicle`).
  final String preset;

  /// Engine mode (`native` or `fallback`).
  final String engineMode;
}

/// Summary of a finished simulation session:
/// `{"duration_s":10.0,"total_frames":987,"avg_frames_per_second":98.7}`.
@immutable
class SimulationSummary {
  /// Creates a summary.
  const SimulationSummary({
    required this.durationS,
    required this.totalFrames,
    required this.avgFramesPerSecond,
  });

  /// Parses the contract JSON representation.
  factory SimulationSummary.fromJson(Map<String, dynamic> json) =>
      SimulationSummary(
        durationS: _asDouble(json['duration_s']),
        totalFrames: _asInt(json['total_frames']),
        avgFramesPerSecond: _asDouble(json['avg_frames_per_second']),
      );

  /// Wall-clock duration of the session in seconds.
  final double durationS;

  /// Total frames generated during the session.
  final int totalFrames;

  /// Average frames per second over the session.
  final double avgFramesPerSecond;
}

/// Response of `POST /api/v1/simulation/stop`:
/// `{"stopped":true,"summary":{...}}`.
@immutable
class SimulationStopResult {
  /// Creates a stop result.
  const SimulationStopResult({required this.stopped, required this.summary});

  /// Parses the contract JSON representation.
  factory SimulationStopResult.fromJson(Map<String, dynamic> json) =>
      SimulationStopResult(
        stopped: _asBool(json['stopped']),
        summary: SimulationSummary.fromJson(_asMap(json['summary'])),
      );

  /// Whether the simulation stopped.
  final bool stopped;

  /// Session summary.
  final SimulationSummary summary;
}

/// One recorded session from `GET /api/v1/logs`:
/// `{"session_id":"...","started_at":...,"duration_s":...,"total_frames":...}`.
@immutable
class LogSession {
  /// Creates a log session descriptor.
  const LogSession({
    required this.sessionId,
    required this.startedAt,
    required this.durationS,
    required this.totalFrames,
  });

  /// Parses the contract JSON representation. `started_at` is accepted both
  /// as an epoch number and as an ISO-8601 string.
  factory LogSession.fromJson(Map<String, dynamic> json) {
    final raw = json['started_at'];
    String startedAt;
    if (raw is num) {
      startedAt = DateTime.fromMillisecondsSinceEpoch(
        (raw.toDouble() * 1000).round(),
      ).toIso8601String();
    } else if (raw is String) {
      startedAt = raw;
    } else {
      startedAt = '';
    }
    return LogSession(
      sessionId: _asString(json['session_id']),
      startedAt: startedAt,
      durationS: _asDouble(json['duration_s']),
      totalFrames: _asInt(json['total_frames']),
    );
  }

  /// Backend-side session identifier.
  final String sessionId;

  /// Session start (epoch seconds or ISO-8601, as reported by the backend).
  final String startedAt;

  /// Recorded duration in seconds.
  final double durationS;

  /// Total frames in the session.
  final int totalFrames;
}

/// Response of `GET /api/v1/logs`:
/// `{"current_buffer_frames":5000,"sessions":[SESSION,...]}`.
@immutable
class LogsInfo {
  /// Creates a logs info object.
  const LogsInfo({required this.currentBufferFrames, required this.sessions});

  /// Parses the contract JSON representation.
  factory LogsInfo.fromJson(Map<String, dynamic> json) => LogsInfo(
        currentBufferFrames: _asInt(json['current_buffer_frames']),
        sessions: [
          for (final session in _asObjectList(json['sessions']))
            LogSession.fromJson(session),
        ],
      );

  /// Frames currently held in the backend buffer.
  final int currentBufferFrames;

  /// Recorded sessions, newest first.
  final List<LogSession> sessions;
}

/// Response of `GET /api/v1/logs/export`:
/// `{"format":"csv","filename":"canforge_session_<id>.csv","content":"..."}`.
@immutable
class LogExport {
  /// Creates a log export.
  const LogExport({
    required this.format,
    required this.filename,
    required this.content,
  });

  /// Parses the contract JSON representation.
  factory LogExport.fromJson(Map<String, dynamic> json) => LogExport(
        format: _asString(json['format']),
        filename: _asString(json['filename']),
        content: _asString(json['content']),
      );

  /// Export format (`json`, `csv` or `txt`).
  final String format;

  /// Suggested file name.
  final String filename;

  /// Exported content.
  final String content;
}

// ---------------------------------------------------------------------------
// Defensive JSON helpers — keep parsing crash free even for unexpected shapes.
// ---------------------------------------------------------------------------

int _asInt(dynamic value, [int fallback = 0]) =>
    value is int ? value : (value is num ? value.toInt() : fallback);

double _asDouble(dynamic value, [double fallback = 0]) =>
    value is num ? value.toDouble() : fallback;

bool _asBool(dynamic value, {bool fallback = false}) =>
    value is bool ? value : fallback;

String _asString(dynamic value, {String fallback = ''}) =>
    value is String ? value : fallback;

Map<String, dynamic> _asMap(dynamic value) => value is Map<String, dynamic>
    ? value
    : (value is Map ? Map<String, dynamic>.from(value) : <String, dynamic>{});

List<Map<String, dynamic>> _asObjectList(dynamic value) => [
      if (value is List)
        for (final entry in value)
          if (entry is Map<String, dynamic>)
            entry
          else if (entry is Map)
            Map<String, dynamic>.from(entry),
    ];
