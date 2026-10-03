// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'package:flutter/foundation.dart';

/// Result of the simulated `identify` service:
/// `{"ecu_name":"EngineECU","part_number":"CFG-ENG-01",
/// "serial_number":"CF-SIM-0001","synthetic_vin":"CFSIM2026ENG0001"}`.
@immutable
class IdentifyResult {
  /// Creates an identify result.
  const IdentifyResult({
    required this.ecuName,
    required this.partNumber,
    required this.serialNumber,
    required this.syntheticVin,
  });

  /// Parses the `result` object of the identify response.
  factory IdentifyResult.fromJson(Map<String, dynamic> json) => IdentifyResult(
        ecuName: _asString(json['ecu_name']),
        partNumber: _asString(json['part_number']),
        serialNumber: _asString(json['serial_number']),
        syntheticVin: _asString(json['synthetic_vin']),
      );

  /// ECU name reported by the simulated ECU.
  final String ecuName;

  /// Synthetic part number.
  final String partNumber;

  /// Synthetic serial number.
  final String serialNumber;

  /// Synthetic VIN (always starts with `CFSIM`).
  final String syntheticVin;
}

/// Result of the simulated `read_data` service:
/// `{"ecu":"EngineECU","service":"read_data","did":"0xF190",
/// "value":"CFSIM2026ENG0001","unit":""}`.
@immutable
class DidValue {
  /// Creates a DID value.
  const DidValue({
    required this.did,
    required this.value,
    required this.unit,
  });

  /// Parses the read_data response (fields live at the top level).
  factory DidValue.fromJson(Map<String, dynamic> json) => DidValue(
        did: _asString(json['did']),
        value: _asString(json['value']),
        unit: _asString(json['unit']),
      );

  /// Data identifier that was read, e.g. `0xF190`.
  final String did;

  /// Read value (already formatted by the backend).
  final String value;

  /// Engineering unit, empty when unitless.
  final String unit;
}

/// One simulated diagnostic trouble code:
/// `{"code":"CF101","status":"active",
/// "description":"Simulated: coolant temperature above threshold"}`.
@immutable
class Dtc {
  /// Creates a DTC.
  const Dtc({
    required this.code,
    required this.status,
    required this.description,
  });

  /// Parses the contract JSON representation.
  factory Dtc.fromJson(Map<String, dynamic> json) => Dtc(
        code: _asString(json['code']),
        status: _asString(json['status'], fallback: 'unknown'),
        description: _asString(json['description']),
      );

  /// Synthetic trouble code (starts with `CF`).
  final String code;

  /// `active` or `passive`.
  final String status;

  /// Human readable description (starts with `Simulated:`).
  final String description;

  /// Whether the DTC is currently active.
  bool get isActive => status == 'active';
}

/// Response of `POST /api/v1/diagnostics/read` for any service.
@immutable
class DiagnosticsReadResult {
  /// Creates an identify response.
  const DiagnosticsReadResult.identify({
    required this.ecu,
    required this.identify,
  })  : service = 'identify',
        didValue = null,
        dtcs = const <Dtc>[];

  /// Creates a read_data response.
  const DiagnosticsReadResult.readData({
    required this.ecu,
    required this.didValue,
  })  : service = 'read_data',
        identify = null,
        dtcs = const <Dtc>[];

  /// Creates a read_dtc response.
  const DiagnosticsReadResult.readDtc({
    required this.ecu,
    required this.dtcs,
  })  : service = 'read_dtc',
        identify = null,
        didValue = null;

  /// Parses any of the three service responses based on the `service` field.
  factory DiagnosticsReadResult.fromJson(Map<String, dynamic> json) {
    final service = _asString(json['service']);
    final ecu = _asString(json['ecu']);
    switch (service) {
      case 'identify':
        return DiagnosticsReadResult.identify(
          ecu: ecu,
          identify: IdentifyResult.fromJson(_asMap(json['result'])),
        );
      case 'read_data':
        return DiagnosticsReadResult.readData(
          ecu: ecu,
          didValue: DidValue.fromJson(json),
        );
      case 'read_dtc':
        return DiagnosticsReadResult.readDtc(
          ecu: ecu,
          dtcs: [
            for (final dtc in _asObjectList(json['dtcs'])) Dtc.fromJson(dtc),
          ],
        );
      default:
        throw ArgumentError('Unknown diagnostics service: "$service"');
    }
  }

  /// ECU the request targeted.
  final String ecu;

  /// Service name: `identify`, `read_data` or `read_dtc`.
  final String service;

  /// Identify payload (only for `identify`).
  final IdentifyResult? identify;

  /// Read DID payload (only for `read_data`).
  final DidValue? didValue;

  /// Trouble codes (only for `read_dtc`).
  final List<Dtc> dtcs;
}

/// Response of `POST /api/v1/diagnostics/clear`:
/// `{"ecu":"EngineECU","cleared":2,"remaining":0}`.
@immutable
class ClearDtcResult {
  /// Creates a clear result.
  const ClearDtcResult({
    required this.ecu,
    required this.cleared,
    required this.remaining,
  });

  /// Parses the contract JSON representation.
  factory ClearDtcResult.fromJson(Map<String, dynamic> json) => ClearDtcResult(
        ecu: _asString(json['ecu']),
        cleared: _asInt(json['cleared']),
        remaining: _asInt(json['remaining']),
      );

  /// ECU the clear request targeted.
  final String ecu;

  /// Number of DTCs that were cleared.
  final int cleared;

  /// Number of DTCs remaining after the clear.
  final int remaining;
}

// ---------------------------------------------------------------------------
// Defensive JSON helpers — keep parsing crash free even for unexpected shapes.
// ---------------------------------------------------------------------------

int _asInt(dynamic value, [int fallback = 0]) =>
    value is int ? value : (value is num ? value.toInt() : fallback);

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
