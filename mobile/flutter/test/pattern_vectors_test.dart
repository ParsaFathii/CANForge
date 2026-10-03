// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'dart:convert';
import 'dart:io';

import 'package:canforge/models/signal.dart';
import 'package:flutter_test/flutter_test.dart';

/// Reference bytes from the C++ engine's `pattern_dump` tool, committed at
/// `examples/fixtures/pattern_vectors.json` (see the shared worklog contract:
/// payload patterns counter / rpm_sweep / toggle / speed_profile, with
/// half-away-from-zero rounding).
///
/// The Flutter client intentionally has no simulation engine of its own — it
/// renders and decodes backend frames — so these tests pin the app against
/// the engine's reference payload bytes in two ways:
/// 1. the fixture itself must still contain the expected reference rows, and
/// 2. the on-device signal decoder must turn those bytes back into the
///    physical values documented in the worklog contract
///    (e.g. rpm_sweep t=0 -> 800 rpm, speed_profile t=0 -> 50 km/h and an
///    odometer of 12345.6 km).
const Map<String, List<int>> kFixtureReferenceRows = <String, List<int>>{
  'counter seq 0': <int>[0, 0, 0, 0, 0, 0, 0, 0],
  'counter seq 1': <int>[1, 0, 0, 0, 0, 0, 0, 0],
  'rpm_sweep t=0.0': <int>[128, 12, 90, 20, 0, 0, 0, 0],
  'rpm_sweep t=2.25': <int>[78, 23, 95, 5, 0, 0, 0, 0],
  'rpm_sweep t=5.0': <int>[128, 12, 90, 7, 0, 0, 0, 0],
  'toggle seq 0': <int>[0, 0, 0, 0, 0, 0, 0, 0],
  'toggle seq 1': <int>[255, 255, 255, 255, 255, 255, 255, 255],
  'speed_profile t=0.0': <int>[136, 19, 64, 226, 1, 0, 75, 0],
  'speed_profile t=5.0': <int>[114, 36, 67, 226, 1, 0, 75, 0],
};

/// Locates [repoRelativePath] inside the CANForge repository.
///
/// `flutter test` runs with the project directory (`mobile/flutter`) as the
/// working directory, so the usual resolution is `../../<repoRelativePath>`;
/// running from the repository root is supported as a fallback.
File _repoFile(String repoRelativePath) {
  final candidates = <String>[
    '../../$repoRelativePath', // run from mobile/flutter (flutter test default)
    '../$repoRelativePath', // run from mobile/
    repoRelativePath, // run from the repository root
  ];
  for (final path in candidates) {
    final file = File(path);
    if (file.existsSync()) {
      return file;
    }
  }
  return File(candidates.first);
}

List<Map<String, dynamic>> _fixtureVectors() {
  final raw = jsonDecode(_repoFile('examples/fixtures/pattern_vectors.json')
      .readAsStringSync()) as Map<String, dynamic>;
  expect(raw['format'], 'canforge-pattern-vectors');
  expect(raw['version'], 1);
  return [
    for (final vector in raw['vectors'] as List) vector as Map<String, dynamic>,
  ];
}

Map<String, dynamic> _vector(List<Map<String, dynamic>> vectors, String name) {
  for (final vector in vectors) {
    if (vector['pattern'] == name) {
      return vector;
    }
  }
  fail('pattern "$name" missing from the fixture');
}

List<int> _sampleData(Map<String, dynamic> vector,
    {required double t, required int seq}) {
  for (final sample in vector['samples'] as List) {
    final map = sample as Map<String, dynamic>;
    if (map['t'] == t && map['seq'] == seq) {
      return [
        for (final byte in map['data'] as List) byte as int,
      ];
    }
  }
  fail('sample (t=$t, seq=$seq) missing from pattern "${vector['pattern']}"');
}

SignalDatabase _demoDatabase() {
  // The demo DBC-like signal database committed at
  // examples/dbc/canforge_demo_dbc.json (same content the backend serves on
  // GET /api/v1/signals, wrapped in the `{"database": ...}` envelope).
  final raw = jsonDecode(
    _repoFile('examples/dbc/canforge_demo_dbc.json').readAsStringSync(),
  ) as Map<String, dynamic>;
  return SignalDatabase.fromJson(<String, dynamic>{'database': raw});
}

double _physical(List<DecodedSignal> decoded, String name) {
  for (final signal in decoded) {
    if (signal.name == name) {
      return signal.physicalValue;
    }
  }
  fail('signal "$name" not decoded');
}

void main() {
  group('pattern_vectors fixture', () {
    test('fixture holds 4 patterns x 10 samples of 8 bytes', () {
      final vectors = _fixtureVectors();
      expect(vectors, hasLength(4));
      for (final vector in vectors) {
        expect(
          (vector['samples'] as List),
          hasLength(10),
          reason: 'pattern "${vector['pattern']}"',
        );
        for (final sample in vector['samples'] as List) {
          expect(
            (sample as Map<String, dynamic>)['data'],
            isA<List>().having((data) => data.length, 'length', 8),
          );
        }
      }
    });

    test('fixture rows match the committed reference bytes', () {
      final vectors = _fixtureVectors();
      expect(
        _sampleData(_vector(vectors, 'counter'), t: 0, seq: 0),
        kFixtureReferenceRows['counter seq 0'],
      );
      expect(
        _sampleData(_vector(vectors, 'counter'), t: 5, seq: 1),
        kFixtureReferenceRows['counter seq 1'],
      );
      expect(
        _sampleData(_vector(vectors, 'toggle'), t: 0, seq: 0),
        kFixtureReferenceRows['toggle seq 0'],
      );
      expect(
        _sampleData(_vector(vectors, 'toggle'), t: 5, seq: 1),
        kFixtureReferenceRows['toggle seq 1'],
      );
      expect(
        _sampleData(_vector(vectors, 'rpm_sweep'), t: 0, seq: 0),
        kFixtureReferenceRows['rpm_sweep t=0.0'],
      );
      expect(
        _sampleData(_vector(vectors, 'rpm_sweep'), t: 2.25, seq: 1),
        kFixtureReferenceRows['rpm_sweep t=2.25'],
      );
      expect(
        _sampleData(_vector(vectors, 'rpm_sweep'), t: 5, seq: 0),
        kFixtureReferenceRows['rpm_sweep t=5.0'],
      );
      expect(
        _sampleData(_vector(vectors, 'speed_profile'), t: 0, seq: 0),
        kFixtureReferenceRows['speed_profile t=0.0'],
      );
      expect(
        _sampleData(_vector(vectors, 'speed_profile'), t: 5, seq: 1),
        kFixtureReferenceRows['speed_profile t=5.0'],
      );
    });
  });

  group('on-device decoding of engine reference payloads', () {
    final database = _demoDatabase();

    test('rpm_sweep bytes decode to the documented physical values', () {
      final vectors = _fixtureVectors();
      final engine = database.messageFor(256); // EngineStatus
      expect(engine, isNotNull);
      expect(engine!.name, 'EngineStatus');

      // t=0.0: raw 3200 * 0.25 = 800 rpm (worklog: 800 + 700*sin(0)),
      // coolant 90 raw + (-40 offset) = 50 degC, throttle 20 * 0.4 = 8 %.
      final atZero = decodeSignals(
        engine,
        _sampleData(_vector(vectors, 'rpm_sweep'), t: 0, seq: 0),
      );
      expect(_physical(atZero, 'EngineRPM'), closeTo(800.0, 1e-6));
      expect(_physical(atZero, 'CoolantTempC'), closeTo(50.0, 1e-6));
      expect(_physical(atZero, 'ThrottlePositionPct'), closeTo(8.0, 1e-6));
      expect(atZero.every((signal) => signal.inRange), isTrue);

      // t=2.25: raw 5966 * 0.25 = 1491.5 rpm, coolant 95 - 40 = 55 degC,
      // throttle 5 * 0.4 = 2 %.
      final atQuarterPastTwo = decodeSignals(
        engine,
        _sampleData(_vector(vectors, 'rpm_sweep'), t: 2.25, seq: 1),
      );
      expect(_physical(atQuarterPastTwo, 'EngineRPM'), closeTo(1491.5, 1e-6));
      expect(_physical(atQuarterPastTwo, 'CoolantTempC'), closeTo(55.0, 1e-6));
      expect(_physical(atQuarterPastTwo, 'ThrottlePositionPct'),
          closeTo(2.0, 1e-6));
    });

    test('speed_profile bytes decode to the documented physical values', () {
      final vectors = _fixtureVectors();
      final cluster = database.messageFor(1024); // InstrumentCluster
      expect(cluster, isNotNull);
      expect(cluster!.name, 'InstrumentCluster');

      // t=0.0: speed raw 5000 * 0.01 = 50 km/h, odometer raw 123456 * 0.1
      // = 12345.6 km, fuel raw 75 * 0.5 = 37.5 %.
      final atZero = decodeSignals(
        cluster,
        _sampleData(_vector(vectors, 'speed_profile'), t: 0, seq: 0),
      );
      expect(_physical(atZero, 'VehicleSpeed'), closeTo(50.0, 1e-6));
      expect(_physical(atZero, 'OdometerKm'), closeTo(12345.6, 1e-6));
      expect(_physical(atZero, 'FuelLevelPct'), closeTo(37.5, 1e-6));

      // t=5.0 exercises the half-away-from-zero rounding documented in the
      // worklog: (12345.6 + 5*0.05) / 0.1 = 123458.5 -> raw 123459
      // -> 12345.9 km (banker's rounding would give 123458 -> 12345.8).
      final atFive = decodeSignals(
        cluster,
        _sampleData(_vector(vectors, 'speed_profile'), t: 5, seq: 1),
      );
      expect(_physical(atFive, 'VehicleSpeed'), closeTo(93.3, 1e-6));
      expect(_physical(atFive, 'OdometerKm'), closeTo(12345.9, 1e-6));
      expect(_physical(atFive, 'FuelLevelPct'), closeTo(37.5, 1e-6));
    });
  });
}
