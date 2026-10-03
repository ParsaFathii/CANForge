// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'package:flutter/foundation.dart';

/// A single CAN frame, mirroring the shared CANForge API contract:
///
/// ```json
/// {"can_id":256,"can_id_hex":"0x100","extended":false,"dlc":8,
///  "data":[16,39,0,0,0,0,0,0],"data_hex":"10 27 00 00 00 00 00 00",
///  "timestamp":1234567890.123,"channel":0,"direction":"tx",
///  "flags":{"rtr":false,"error":false}}
/// ```
@immutable
class CanFrame {
  /// Creates a CAN frame.
  const CanFrame({
    required this.canId,
    required this.canIdHex,
    required this.extended,
    required this.dlc,
    required this.data,
    required this.dataHex,
    required this.timestamp,
    required this.channel,
    required this.direction,
    required this.rtr,
    required this.error,
  });

  /// Parses a frame from the contract JSON representation.
  factory CanFrame.fromJson(Map<String, dynamic> json) {
    final flags = _asMap(json['flags']);
    return CanFrame(
      canId: _asInt(json['can_id']),
      canIdHex: _asString(json['can_id_hex']),
      extended: _asBool(json['extended']),
      dlc: _asInt(json['dlc']),
      data: _asIntList(json['data']),
      dataHex: _asString(json['data_hex']),
      timestamp: _asDouble(json['timestamp']),
      channel: _asInt(json['channel']),
      direction: _asString(json['direction'], fallback: 'tx'),
      rtr: _asBool(flags['rtr']),
      error: _asBool(flags['error']),
    );
  }

  /// Numeric CAN identifier (256 for `0x100`).
  final int canId;

  /// Human readable hex identifier, e.g. `0x100`.
  final String canIdHex;

  /// Whether the identifier uses the 29-bit extended format.
  final bool extended;

  /// Data length code (0..8).
  final int dlc;

  /// Payload bytes (length == dlc).
  final List<int> data;

  /// Payload as space separated uppercase hex.
  final String dataHex;

  /// Unix timestamp in seconds with millisecond precision.
  final double timestamp;

  /// Virtual channel index.
  final int channel;

  /// `tx` or `rx`.
  final String direction;

  /// Remote transmission request flag.
  final bool rtr;

  /// Error frame flag.
  final bool error;

  /// Whether this frame was transmitted on the virtual bus.
  bool get isTx => direction == 'tx';

  /// Serializes back to the contract JSON representation.
  Map<String, dynamic> toJson() => <String, dynamic>{
        'can_id': canId,
        'can_id_hex': canIdHex,
        'extended': extended,
        'dlc': dlc,
        'data': List<int>.of(data),
        'data_hex': dataHex,
        'timestamp': timestamp,
        'channel': channel,
        'direction': direction,
        'flags': <String, dynamic>{'rtr': rtr, 'error': error},
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is CanFrame &&
          other.canId == canId &&
          other.extended == extended &&
          other.dlc == dlc &&
          other.timestamp == timestamp &&
          other.channel == channel &&
          other.direction == direction &&
          other.rtr == rtr &&
          other.error == error &&
          listEquals(other.data, data);

  @override
  int get hashCode => Object.hash(canId, extended, dlc, timestamp, channel,
      direction, rtr, error, Object.hashAll(data));

  @override
  String toString() => 'CanFrame($canIdHex, $dataHex, $direction)';
}

/// One page of frames as returned by `GET /api/v1/frames`.
@immutable
class FramePage {
  /// Creates a frame page.
  const FramePage({
    required this.frames,
    required this.total,
    required this.returned,
  });

  /// Parses the contract payload:
  /// `{"frames":[FRAME,...],"total":1234,"returned":200}`.
  factory FramePage.fromJson(Map<String, dynamic> json) => FramePage(
        frames: [
          for (final frame in _asObjectList(json['frames']))
            CanFrame.fromJson(frame),
        ],
        total: _asInt(json['total']),
        returned: _asInt(json['returned']),
      );

  /// Frames, newest first.
  final List<CanFrame> frames;

  /// Total frames currently buffered by the backend.
  final int total;

  /// Number of frames returned in this page.
  final int returned;
}

/// Acknowledgement returned by `POST /api/v1/frames` (HTTP 202).
@immutable
class FrameSendAck {
  /// Creates an acknowledgement.
  const FrameSendAck({required this.accepted, required this.frame});

  /// Parses `{"accepted":true,"frame":FRAME}`.
  factory FrameSendAck.fromJson(Map<String, dynamic> json) => FrameSendAck(
        accepted: _asBool(json['accepted']),
        frame: CanFrame.fromJson(_asMap(json['frame'])),
      );

  /// Whether the backend accepted the frame for transmission.
  final bool accepted;

  /// The frame as recorded by the backend.
  final CanFrame frame;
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

List<int> _asIntList(dynamic value) => [
      if (value is List)
        for (final entry in value)
          if (entry is num) entry.toInt(),
    ];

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
