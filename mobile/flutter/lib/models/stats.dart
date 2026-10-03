// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'package:flutter/foundation.dart';

/// One per-second history sample:
/// `{"t":1.0,"fps":99.1,"bytes_per_second":991.0}`.
@immutable
class HistorySample {
  /// Creates a history sample.
  const HistorySample({
    required this.t,
    required this.fps,
    required this.bytesPerSecond,
  });

  /// Parses the contract JSON representation.
  factory HistorySample.fromJson(Map<String, dynamic> json) => HistorySample(
        t: _asDouble(json['t']),
        fps: _asDouble(json['fps']),
        bytesPerSecond: _asDouble(json['bytes_per_second']),
      );

  /// Seconds since simulation start.
  final double t;

  /// Frames per second at sample time.
  final double fps;

  /// Bytes per second at sample time.
  final double bytesPerSecond;
}

/// Bus statistics as returned by `GET /api/v1/statistics` and pushed on the
/// `statistics` WebSocket channel:
///
/// ```json
/// {"total_frames":1234,"frames_per_second":98.7,"bytes_per_second":987.0,
///  "bus_utilization_pct":0.16,"error_frames":0,"active_ecu_count":4,
///  "uptime_s":12.5,"per_id_counts":{"0x100":310},
///  "history":[{"t":1.0,"fps":99.1,"bytes_per_second":991.0}]}
/// ```
@immutable
class Statistics {
  /// Creates a statistics snapshot.
  const Statistics({
    required this.totalFrames,
    required this.framesPerSecond,
    required this.bytesPerSecond,
    required this.busUtilizationPct,
    required this.errorFrames,
    required this.activeEcuCount,
    required this.uptimeS,
    required this.perIdCounts,
    required this.history,
  });

  /// Parses the contract JSON representation.
  factory Statistics.fromJson(Map<String, dynamic> json) => Statistics(
        totalFrames: _asInt(json['total_frames']),
        framesPerSecond: _asDouble(json['frames_per_second']),
        bytesPerSecond: _asDouble(json['bytes_per_second']),
        busUtilizationPct: _asDouble(json['bus_utilization_pct']),
        errorFrames: _asInt(json['error_frames']),
        activeEcuCount: _asInt(json['active_ecu_count']),
        uptimeS: _asDouble(json['uptime_s']),
        perIdCounts: _asIntMap(json['per_id_counts']),
        history: [
          for (final sample in _asObjectList(json['history']))
            HistorySample.fromJson(sample),
        ],
      );

  /// Neutral zero-value snapshot used before the first server response.
  static const Statistics empty = Statistics(
    totalFrames: 0,
    framesPerSecond: 0,
    bytesPerSecond: 0,
    busUtilizationPct: 0,
    errorFrames: 0,
    activeEcuCount: 0,
    uptimeS: 0,
    perIdCounts: <String, int>{},
    history: <HistorySample>[],
  );

  /// Total frames since the simulation started.
  final int totalFrames;

  /// Frames per second over the last sliding 1-second window.
  final double framesPerSecond;

  /// Bytes per second over the last sliding 1-second window.
  final double bytesPerSecond;

  /// Bus utilization in percent (wire bits vs bitrate).
  final double busUtilizationPct;

  /// Error frames counted since start.
  final int errorFrames;

  /// Currently active ECUs.
  final int activeEcuCount;

  /// Engine uptime in seconds.
  final double uptimeS;

  /// Frame counts keyed by CAN id hex (e.g. `0x100`).
  final Map<String, int> perIdCounts;

  /// Per-second history samples (server keeps the last 600).
  final List<HistorySample> history;
}

/// Formats an uptime in seconds as `59 s`, `1m 23s` or `2h 04m`.
String formatUptime(double seconds) {
  var s = seconds.round();
  if (s < 0) {
    s = 0;
  }
  final hours = s ~/ 3600;
  final minutes = (s % 3600) ~/ 60;
  final rest = s % 60;
  if (hours > 0) {
    return '${hours}h ${minutes.toString().padLeft(2, '0')}m';
  }
  if (minutes > 0) {
    return '${minutes}m ${rest.toString().padLeft(2, '0')}s';
  }
  return '$rest s';
}

// ---------------------------------------------------------------------------
// Defensive JSON helpers — keep parsing crash free even for unexpected shapes.
// ---------------------------------------------------------------------------

int _asInt(dynamic value, [int fallback = 0]) =>
    value is int ? value : (value is num ? value.toInt() : fallback);

double _asDouble(dynamic value, [double fallback = 0]) =>
    value is num ? value.toDouble() : fallback;

Map<String, int> _asIntMap(dynamic value) => {
      if (value is Map)
        for (final entry in value.entries)
          if (entry.key is String)
            entry.key as String:
                entry.value is num ? (entry.value as num).toInt() : 0,
    };

List<Map<String, dynamic>> _asObjectList(dynamic value) => [
      if (value is List)
        for (final entry in value)
          if (entry is Map<String, dynamic>)
            entry
          else if (entry is Map)
            Map<String, dynamic>.from(entry),
    ];
