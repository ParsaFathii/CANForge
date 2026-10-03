// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'package:flutter/foundation.dart';

/// Formats a numeric CAN id as uppercase hex, e.g. `0x100`, `0x1FFFFFFF`.
String formatCanId(int id) =>
    '0x${id.toRadixString(16).toUpperCase().padLeft(3, '0')}';

/// A periodic message emitted by a simulated ECU.
@immutable
class PeriodicMessage {
  /// Creates a periodic message descriptor.
  const PeriodicMessage({
    required this.canId,
    required this.dlc,
    required this.periodMs,
    required this.pattern,
  });

  /// Parses `{"can_id":256,"dlc":8,"period_ms":10,"pattern":"rpm_sweep"}`.
  factory PeriodicMessage.fromJson(Map<String, dynamic> json) =>
      PeriodicMessage(
        canId: _asInt(json['can_id']),
        dlc: _asInt(json['dlc']),
        periodMs: _asInt(json['period_ms']),
        pattern: _asString(json['pattern']),
      );

  /// CAN identifier the message is sent on.
  final int canId;

  /// Data length code (0..8).
  final int dlc;

  /// Emission period in milliseconds.
  final int periodMs;

  /// Payload pattern name (`counter`, `rpm_sweep`, `toggle`, `speed_profile`).
  final String pattern;

  /// Hex representation of [canId].
  String get canIdHex => formatCanId(canId);
}

/// A simulated ECU as returned by `GET /api/v1/ecus`.
@immutable
class Ecu {
  /// Creates an ECU.
  const Ecu({
    required this.name,
    required this.bus,
    required this.baseCanId,
    required this.txCount,
    required this.rxCount,
    required this.status,
    required this.periodicMessages,
  });

  /// Parses the contract payload:
  /// `{"name":"EngineECU","bus":"sim_bus_1","base_can_id":"0x100",
  /// "tx_count":10,"rx_count":0,"status":"online","periodic_messages":[...]}`.
  factory Ecu.fromJson(Map<String, dynamic> json) => Ecu(
        name: _asString(json['name']),
        bus: _asString(json['bus']),
        baseCanId: _asString(json['base_can_id']),
        txCount: _asInt(json['tx_count']),
        rxCount: _asInt(json['rx_count']),
        status: _asString(json['status'], fallback: 'offline'),
        periodicMessages: [
          for (final message in _asObjectList(json['periodic_messages']))
            PeriodicMessage.fromJson(message),
        ],
      );

  /// ECU name, e.g. `EngineECU`.
  final String name;

  /// Bus the ECU is attached to, e.g. `sim_bus_1`.
  final String bus;

  /// Base CAN identifier as hex string, e.g. `0x100`.
  final String baseCanId;

  /// Transmitted frame count.
  final int txCount;

  /// Received frame count.
  final int rxCount;

  /// Lifecycle status (`online`, `offline`, ...).
  final String status;

  /// Periodic messages configured for this ECU.
  final List<PeriodicMessage> periodicMessages;

  /// Whether the ECU reports itself online.
  bool get isOnline => status == 'online';

  /// Returns a copy with updated live counters (from WebSocket updates).
  Ecu copyWith({String? status, int? txCount, int? rxCount}) => Ecu(
        name: name,
        bus: bus,
        baseCanId: baseCanId,
        txCount: txCount ?? this.txCount,
        rxCount: rxCount ?? this.rxCount,
        status: status ?? this.status,
        periodicMessages: periodicMessages,
      );
}

/// Live status update pushed on the `ecu_status` WebSocket channel.
@immutable
class EcuStatusUpdate {
  /// Creates a status update.
  const EcuStatusUpdate({
    required this.name,
    required this.bus,
    required this.status,
    required this.txCount,
    required this.rxCount,
  });

  /// Parses `{"name":"EngineECU","bus":"sim_bus_1","status":"online",
  /// "tx_count":10,"rx_count":0}`.
  factory EcuStatusUpdate.fromJson(Map<String, dynamic> json) =>
      EcuStatusUpdate(
        name: _asString(json['name']),
        bus: _asString(json['bus']),
        status: _asString(json['status'], fallback: 'offline'),
        txCount: _asInt(json['tx_count']),
        rxCount: _asInt(json['rx_count']),
      );

  /// ECU name this update refers to.
  final String name;

  /// Bus name.
  final String bus;

  /// Lifecycle status (`online`, `offline`, ...).
  final String status;

  /// Transmitted frame count.
  final int txCount;

  /// Received frame count.
  final int rxCount;
}

// ---------------------------------------------------------------------------
// Defensive JSON helpers — keep parsing crash free even for unexpected shapes.
// ---------------------------------------------------------------------------

int _asInt(dynamic value, [int fallback = 0]) =>
    value is int ? value : (value is num ? value.toInt() : fallback);

String _asString(dynamic value, {String fallback = ''}) =>
    value is String ? value : fallback;

List<Map<String, dynamic>> _asObjectList(dynamic value) => [
      if (value is List)
        for (final entry in value)
          if (entry is Map<String, dynamic>)
            entry
          else if (entry is Map)
            Map<String, dynamic>.from(entry),
    ];
