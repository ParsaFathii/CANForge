// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'package:flutter/foundation.dart';

import 'ecu.dart' show formatCanId;

/// Signal definition inside a DBC-like message, per the shared contract:
/// `{"name":"EngineRPM","start_bit":0,"bit_length":16,"byte_order":"intel",
/// "is_signed":false,"scale":0.25,"offset":0.0,"minimum":0.0,
/// "maximum":8000.0,"unit":"rpm"}`.
@immutable
class SignalDefinition {
  /// Creates a signal definition.
  const SignalDefinition({
    required this.name,
    required this.startBit,
    required this.bitLength,
    required this.byteOrder,
    required this.isSigned,
    required this.scale,
    required this.offset,
    this.minimum,
    this.maximum,
    required this.unit,
  });

  /// Parses the contract JSON representation.
  factory SignalDefinition.fromJson(Map<String, dynamic> json) =>
      SignalDefinition(
        name: _asString(json['name']),
        startBit: _asInt(json['start_bit']),
        bitLength: _asInt(json['bit_length']),
        byteOrder: _asString(json['byte_order'], fallback: 'intel'),
        isSigned: _asBool(json['is_signed']),
        scale: _asDouble(json['scale'], 1),
        offset: _asDouble(json['offset']),
        minimum:
            json['minimum'] is num ? (json['minimum'] as num).toDouble() : null,
        maximum:
            json['maximum'] is num ? (json['maximum'] as num).toDouble() : null,
        unit: _asString(json['unit']),
      );

  /// Signal name, e.g. `EngineRPM`.
  final String name;

  /// Start bit (intel: LSB of the field; motorola: MSB in DBC numbering).
  final int startBit;

  /// Field length in bits (1..64).
  final int bitLength;

  /// `intel` (little-endian) or `motorola` (big-endian bit numbering).
  final String byteOrder;

  /// Whether the raw value is interpreted as signed.
  final bool isSigned;

  /// Physical = raw * scale + offset.
  final double scale;

  /// Physical = raw * scale + offset.
  final double offset;

  /// Optional lower physical bound (null when absent).
  final double? minimum;

  /// Optional upper physical bound (null when absent).
  final double? maximum;

  /// Engineering unit, e.g. `rpm` (empty string when unitless).
  final String unit;

  /// Whether this signal uses little-endian (`intel`) extraction.
  bool get isIntel => byteOrder.toLowerCase() != 'motorola';
}

/// A DBC-like message definition:
/// `{"can_id":256,"name":"EngineStatus","length":8,"signals":[SIGNAL,...]}`.
@immutable
class MessageDefinition {
  /// Creates a message definition.
  const MessageDefinition({
    required this.canId,
    required this.name,
    required this.length,
    required this.signals,
  });

  /// Parses the contract JSON representation.
  factory MessageDefinition.fromJson(Map<String, dynamic> json) =>
      MessageDefinition(
        canId: _asInt(json['can_id']),
        name: _asString(json['name']),
        length: _asInt(json['length']),
        signals: [
          for (final signal in _asObjectList(json['signals']))
            SignalDefinition.fromJson(signal),
        ],
      );

  /// Numeric CAN identifier of the message.
  final int canId;

  /// Message name, e.g. `EngineStatus`.
  final String name;

  /// Payload length in bytes (0..8).
  final int length;

  /// Signals contained in the message.
  final List<SignalDefinition> signals;

  /// Hex representation of [canId].
  String get canIdHex => formatCanId(canId);
}

/// The whole signal database returned by `GET /api/v1/signals`:
/// `{"database":{"namespace":"CANForgeDemoVehicle","messages":[MESSAGE,...]}}`.
@immutable
class SignalDatabase {
  /// Creates a signal database.
  const SignalDatabase({required this.namespace, required this.messages});

  /// Parses the contract JSON representation.
  factory SignalDatabase.fromJson(Map<String, dynamic> json) {
    final database = _asMap(json['database']);
    return SignalDatabase(
      namespace: _asString(database['namespace']),
      messages: [
        for (final message in _asObjectList(database['messages']))
          MessageDefinition.fromJson(message),
      ],
    );
  }

  /// Namespace of the demo vehicle database.
  final String namespace;

  /// All known messages.
  final List<MessageDefinition> messages;

  /// Returns the message definition for [canId], or null when unknown.
  MessageDefinition? messageFor(int canId) {
    for (final message in messages) {
      if (message.canId == canId) {
        return message;
      }
    }
    return null;
  }
}

/// One decoded signal as returned by `POST /api/v1/signals/decode`:
/// `{"name":"EngineRPM","raw_value":4000,"physical_value":1000.0,
/// "unit":"rpm","in_range":true}`.
@immutable
class DecodedSignal {
  /// Creates a decoded signal.
  const DecodedSignal({
    required this.name,
    required this.rawValue,
    required this.physicalValue,
    required this.unit,
    required this.inRange,
  });

  /// Parses the contract JSON representation.
  factory DecodedSignal.fromJson(Map<String, dynamic> json) => DecodedSignal(
        name: _asString(json['name']),
        rawValue: json['raw_value'] is num ? json['raw_value'] as num : 0,
        physicalValue: _asDouble(json['physical_value']),
        unit: _asString(json['unit']),
        inRange: _asBool(json['in_range'], fallback: true),
      );

  /// Signal name.
  final String name;

  /// Raw extraction result before scale/offset are applied.
  final num rawValue;

  /// `rawValue * scale + offset`.
  final double physicalValue;

  /// Engineering unit (empty when unitless).
  final String unit;

  /// Whether physicalValue lies within [SignalDefinition.minimum] and
  /// [SignalDefinition.maximum] (true when unbounded).
  final bool inRange;
}

/// Decode response: `{"message":"EngineStatus","signals":[SIGNAL,...]}`.
@immutable
class DecodeResult {
  /// Creates a decode result.
  const DecodeResult({required this.message, required this.signals});

  /// Parses the contract JSON representation.
  factory DecodeResult.fromJson(Map<String, dynamic> json) => DecodeResult(
        message: _asString(json['message']),
        signals: [
          for (final signal in _asObjectList(json['signals']))
            DecodedSignal.fromJson(signal),
        ],
      );

  /// Name of the matched message.
  final String message;

  /// Decoded signals.
  final List<DecodedSignal> signals;
}

/// Extracts the unsigned raw value of [signal] from [data].
///
/// Bit numbering follows the shared contract:
/// - `intel`: [SignalDefinition.startBit] counts from the LSB of byte 0
///   upward (little-endian, contiguous).
/// - `motorola`: [SignalDefinition.startBit] is the MSB position in the
///   standard DBC numbering (bit 7 = MSB of byte 0, bit 8 = LSB of byte 1).
int extractRawValue(List<int> data, SignalDefinition signal) {
  var value = 0;
  if (signal.isIntel) {
    for (var i = 0; i < signal.bitLength; i++) {
      final absoluteBit = signal.startBit + i;
      final byteIndex = absoluteBit ~/ 8;
      if (byteIndex >= data.length) {
        break;
      }
      final bit = (data[byteIndex] >> (absoluteBit % 8)) & 1;
      value |= bit << i;
    }
    return value;
  }
  var bitNumber = signal.startBit;
  for (var i = 0; i < signal.bitLength; i++) {
    final byteIndex = bitNumber ~/ 8;
    if (byteIndex >= data.length) {
      break;
    }
    final bit = (data[byteIndex] >> (bitNumber % 8)) & 1;
    value = (value << 1) | bit;
    // Walk MSB -> LSB within a byte, then jump to the MSB of the next byte.
    bitNumber = bitNumber % 8 == 0 ? bitNumber + 15 : bitNumber - 1;
  }
  return value;
}

/// Decodes all signals of [message] from [data] on the device, using the same
/// rules as the backend: `physical = raw * scale + offset` and range checks
/// against minimum/maximum when present.
List<DecodedSignal> decodeSignals(MessageDefinition message, List<int> data) {
  final results = <DecodedSignal>[];
  for (final signal in message.signals) {
    var raw = extractRawValue(data, signal);
    if (signal.isSigned && signal.bitLength < 64) {
      final signBit = 1 << (signal.bitLength - 1);
      if ((raw & signBit) != 0) {
        raw -= 1 << signal.bitLength;
      }
    }
    final physical = raw * signal.scale + signal.offset;
    var inRange = true;
    if (signal.minimum != null && physical < signal.minimum!) {
      inRange = false;
    }
    if (signal.maximum != null && physical > signal.maximum!) {
      inRange = false;
    }
    results.add(DecodedSignal(
      name: signal.name,
      rawValue: raw,
      physicalValue: physical,
      unit: signal.unit,
      inRange: inRange,
    ));
  }
  return results;
}

/// Formats a physical value for compact display (integers without decimals,
/// small values with up to two decimals, large values grouped).
String formatPhysicalValue(double value) {
  if (value.abs() >= 1000) {
    return formatThousands(value.round());
  }
  if (value == value.roundToDouble()) {
    return value.toInt().toString();
  }
  final fixed = value.toStringAsFixed(2);
  return fixed.endsWith('0') ? fixed.substring(0, fixed.length - 1) : fixed;
}

String formatThousands(int value) {
  final digits = value.abs().toString();
  final buffer = StringBuffer();
  var leading = digits.length % 3;
  if (leading == 0) {
    leading = 3;
  }
  buffer.write(digits.substring(0, leading));
  for (var i = leading; i < digits.length; i += 3) {
    buffer.write(',');
    buffer.write(digits.substring(i, i + 3));
  }
  return value < 0 ? '-${buffer.toString()}' : buffer.toString();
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
