// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'package:flutter/foundation.dart';

/// One virtual CAN bus as returned by `GET /api/v1/buses`:
/// `{"name":"sim_bus_1","bitrate":500000,"ecu_count":4,"frame_count":1234,
/// "status":"running"}`.
@immutable
class BusInfo {
  /// Creates a bus descriptor.
  const BusInfo({
    required this.name,
    required this.bitrate,
    required this.ecuCount,
    required this.frameCount,
    required this.status,
  });

  /// Parses the contract JSON representation.
  factory BusInfo.fromJson(Map<String, dynamic> json) => BusInfo(
        name: _asString(json['name']),
        bitrate: _asInt(json['bitrate']),
        ecuCount: _asInt(json['ecu_count']),
        frameCount: _asInt(json['frame_count']),
        status: _asString(json['status'], fallback: 'idle'),
      );

  /// Bus name, e.g. `sim_bus_1`.
  final String name;

  /// Configured bitrate in bits/second.
  final int bitrate;

  /// Number of ECUs attached to the bus.
  final int ecuCount;

  /// Frames seen on the bus.
  final int frameCount;

  /// `running` or `idle`.
  final String status;

  /// Whether the bus is currently running.
  bool get isRunning => status == 'running';
}

/// Engine descriptor inside the health payload: `{"mode":"native"}`.
@immutable
class EngineInfo {
  /// Creates an engine descriptor.
  const EngineInfo({required this.mode});

  /// Parses the contract JSON representation.
  factory EngineInfo.fromJson(Map<String, dynamic> json) =>
      EngineInfo(mode: _asString(json['mode'], fallback: 'unknown'));

  /// Engine mode: `native` (C++ engine) or `fallback` (Python engine).
  final String mode;
}

/// Response of `GET /api/v1/health`:
/// `{"status":"ok","version":"1.0.0","engine":{"mode":"native"},
/// "uptime_s":12.3}`.
@immutable
class HealthInfo {
  /// Creates a health snapshot.
  const HealthInfo({
    required this.status,
    required this.version,
    required this.engine,
    required this.uptimeS,
  });

  /// Parses the contract JSON representation.
  factory HealthInfo.fromJson(Map<String, dynamic> json) => HealthInfo(
        status: _asString(json['status']),
        version: _asString(json['version']),
        engine: EngineInfo.fromJson(_asMap(json['engine'])),
        uptimeS: _asDouble(json['uptime_s']),
      );

  /// Backend status (expected `ok`).
  final String status;

  /// Backend version.
  final String version;

  /// Engine details.
  final EngineInfo engine;

  /// Backend uptime in seconds.
  final double uptimeS;

  /// Whether the backend reports itself healthy.
  bool get isOk => status == 'ok';
}

/// Payload of the WebSocket `status` channel:
/// `{"connected":true,"engine_mode":"native","simulation_running":true}`.
@immutable
class ServerStatus {
  /// Creates a server status.
  const ServerStatus({
    required this.connected,
    required this.engineMode,
    required this.simulationRunning,
  });

  /// Parses the contract JSON representation.
  factory ServerStatus.fromJson(Map<String, dynamic> json) => ServerStatus(
        connected: _asBool(json['connected']),
        engineMode: _asString(json['engine_mode'], fallback: 'unknown'),
        simulationRunning: _asBool(json['simulation_running']),
      );

  /// Whether the backend considers the client connection active.
  final bool connected;

  /// Engine mode (`native` or `fallback`).
  final String engineMode;

  /// Whether the simulation is currently running.
  final bool simulationRunning;
}

/// Response of `GET /api/v1/config`:
/// `{"version":"1.0.0","engine":{"mode_setting":"auto"},
/// "defaults":{"preset":"demo_vehicle"},
/// "limits":{"frame_buffer":10000,"ws_batch_ms":100}}`.
@immutable
class ServerConfig {
  /// Creates a server config snapshot.
  const ServerConfig({
    required this.version,
    required this.engineModeSetting,
    required this.defaultPreset,
    required this.frameBufferLimit,
    required this.wsBatchMs,
  });

  /// Parses the contract JSON representation.
  factory ServerConfig.fromJson(Map<String, dynamic> json) => ServerConfig(
        version: _asString(json['version']),
        engineModeSetting: _asString(_asMap(json['engine'])['mode_setting']),
        defaultPreset: _asString(_asMap(json['defaults'])['preset']),
        frameBufferLimit: _asInt(_asMap(json['limits'])['frame_buffer']),
        wsBatchMs: _asInt(_asMap(json['limits'])['ws_batch_ms']),
      );

  /// Backend version.
  final String version;

  /// Engine mode setting (`auto`, `native`, `fallback`).
  final String engineModeSetting;

  /// Default simulation preset.
  final String defaultPreset;

  /// Maximum frames kept in the backend buffer.
  final int frameBufferLimit;

  /// WebSocket batch interval in milliseconds.
  final int wsBatchMs;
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
