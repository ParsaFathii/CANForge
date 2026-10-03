// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'dart:convert';

import 'package:canforge/services/api_client.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

const String frameJson =
    '{"can_id":256,"can_id_hex":"0x100","extended":false,"dlc":8,'
    '"data":[16,39,0,0,0,0,0,0],"data_hex":"10 27 00 00 00 00 00 00",'
    '"timestamp":1234567890.123,"channel":0,"direction":"tx",'
    '"flags":{"rtr":false,"error":false}}';

void main() {
  group('ApiClient', () {
    test('health() hits /api/v1/health and parses the payload', () async {
      Uri? requested;
      final client = MockClient((request) async {
        requested = request.url;
        return http.Response(
          '{"status":"ok","version":"1.0.0","engine":{"mode":"native"},'
          '"uptime_s":12.3}',
          200,
        );
      });
      final api =
          ApiClient(baseUrl: 'http://localhost:8000', httpClient: client);
      final health = await api.health();
      expect(requested.toString(), 'http://localhost:8000/api/v1/health');
      expect(health.isOk, isTrue);
      expect(health.version, '1.0.0');
      expect(health.engine.mode, 'native');
      expect(health.uptimeS, 12.3);
    });

    test('frames() applies query parameters and parses frames', () async {
      Uri? requested;
      final client = MockClient((request) async {
        requested = request.url;
        return http.Response(
            '{"frames":[$frameJson],"total":1234,"returned":1}', 200);
      });
      final api =
          ApiClient(baseUrl: 'http://localhost:8000', httpClient: client);
      final page = await api.frames(limit: 50, canId: 256, direction: 'tx');
      expect(requested!.path, '/api/v1/frames');
      expect(requested!.query, 'limit=50&can_id=256&direction=tx');
      expect(page.total, 1234);
      expect(page.returned, 1);
      expect(page.frames.single.canIdHex, '0x100');
      expect(page.frames.single.dlc, 8);
    });

    test('decode() posts the contract body and parses signals', () async {
      http.Request? captured;
      final client = MockClient((request) async {
        captured = request;
        return http.Response(
          '{"message":"EngineStatus","signals":[{"name":"EngineRPM",'
          '"raw_value":4000,"physical_value":1000.0,"unit":"rpm",'
          '"in_range":true}]}',
          200,
        );
      });
      final api =
          ApiClient(baseUrl: 'http://localhost:8000', httpClient: client);
      final result =
          await api.decode(canId: 256, data: const <int>[0xA0, 0x0F]);
      expect(captured!.method, 'POST');
      expect(captured!.url.path, '/api/v1/signals/decode');
      expect(
        jsonDecode(captured!.body) as Map<String, dynamic>,
        <String, dynamic>{
          'can_id': 256,
          'data': <int>[160, 15]
        },
      );
      expect(result.message, 'EngineStatus');
      expect(result.signals.single.physicalValue, 1000.0);
    });

    test('startSimulation() posts the preset and parses the response',
        () async {
      http.Request? captured;
      final client = MockClient((request) async {
        captured = request;
        return http.Response(
          '{"started":true,"session_id":"uuid-1","preset":"demo_vehicle",'
          '"engine_mode":"native"}',
          200,
        );
      });
      final api =
          ApiClient(baseUrl: 'http://localhost:8000', httpClient: client);
      final result = await api.startSimulation(preset: 'demo_vehicle');
      expect(captured!.method, 'POST');
      expect(captured!.url.path, '/api/v1/simulation/start');
      expect(
        jsonDecode(captured!.body) as Map<String, dynamic>,
        <String, dynamic>{'preset': 'demo_vehicle'},
      );
      expect(result.sessionId, 'uuid-1');
      expect(result.engineMode, 'native');
    });

    test('400 responses map to a user-friendly ApiException', () async {
      final client = MockClient((request) async => http.Response(
            '{"detail":"Unknown DID 0xF999 for ECU EngineECU"}',
            400,
          ));
      final api =
          ApiClient(baseUrl: 'http://localhost:8000', httpClient: client);
      try {
        await api.diagnosticsRead(
          ecu: 'EngineECU',
          service: 'read_data',
          did: '0xF999',
        );
        fail('Expected an ApiException');
      } on ApiException catch (error) {
        expect(error.statusCode, 400);
        expect(error.isNetworkError, isFalse);
        expect(error.message, 'Unknown DID 0xF999 for ECU EngineECU');
      }
    });

    test('422 validation errors are summarized readably', () async {
      final client = MockClient((request) async => http.Response(
            '{"detail":['
            '{"loc":["body","speed"],"msg":"ensure this value is between '
            '0.1 and 10","type":"value_error"},'
            '{"loc":["query","limit"],"msg":"Input should be an integer",'
            '"type":"int_parsing"}]}',
            422,
          ));
      final api =
          ApiClient(baseUrl: 'http://localhost:8000', httpClient: client);
      try {
        await api.startReplay(source: 'sample', speed: 42);
        fail('Expected an ApiException');
      } on ApiException catch (error) {
        expect(error.statusCode, 422);
        expect(
          error.message,
          'Invalid input: speed: ensure this value is between 0.1 and 10; '
          'limit: Input should be an integer',
        );
      }
    });

    test('network failures map to a connection hint', () async {
      final client = MockClient((request) async {
        throw http.ClientException(
            'refused', Uri.parse('http://localhost:8000'));
      });
      final api =
          ApiClient(baseUrl: 'http://localhost:8000', httpClient: client);
      try {
        await api.health();
        fail('Expected an ApiException');
      } on ApiException catch (error) {
        expect(error.isNetworkError, isTrue);
        expect(error.message, contains('Cannot reach'));
        expect(error.message, contains('http://localhost:8000'));
      }
    });

    test('sendFrame validates the payload before calling the backend',
        () async {
      var called = false;
      // Echoes the accepted frame like the real backend does (contract:
      // HTTP 202 `{"accepted":true,"frame":FRAME}` where FRAME reflects the
      // frame that was actually accepted for transmission).
      final client = MockClient((request) async {
        called = true;
        final body = jsonDecode(request.body) as Map<String, dynamic>;
        final canId = body['can_id'] as int;
        final dlc = body['dlc'] as int;
        final data = (body['data'] as List).cast<int>();
        final frame = <String, dynamic>{
          'can_id': canId,
          'can_id_hex':
              '0x${canId.toRadixString(16).toUpperCase().padLeft(3, '0')}',
          'extended': body['extended'] as bool,
          'dlc': dlc,
          'data': data,
          'data_hex': [
            for (final byte in data)
              byte.toRadixString(16).toUpperCase().padLeft(2, '0'),
          ].join(' '),
          'timestamp': 10.25,
          'channel': 0,
          'direction': body['direction'] as String,
          'flags': <String, dynamic>{'rtr': false, 'error': false},
        };
        return http.Response(
          jsonEncode(<String, dynamic>{'accepted': true, 'frame': frame}),
          202,
        );
      });
      final api =
          ApiClient(baseUrl: 'http://localhost:8000', httpClient: client);
      try {
        await api.sendFrame(
          bus: 'sim_bus_1',
          canId: 256,
          dlc: 3,
          data: const <int>[1, 2],
        );
        fail('Expected an ApiException');
      } on ApiException catch (error) {
        expect(error.message, contains('must match the DLC'));
      }
      expect(called, isFalse);

      // A valid frame is accepted (HTTP 202) and echoed back.
      final ack = await api.sendFrame(
        bus: 'sim_bus_1',
        canId: 256,
        dlc: 3,
        data: const <int>[1, 2, 3],
      );
      expect(called, isTrue);
      expect(ack.accepted, isTrue);
      expect(ack.frame.dlc, 3);
      expect(ack.frame.data, <int>[1, 2, 3]);
      expect(ack.frame.dataHex, '01 02 03');
    });

    test('sendFrame rejects standard ids above 0x7FF', () async {
      final client = MockClient((request) async => http.Response('{}', 202));
      final api =
          ApiClient(baseUrl: 'http://localhost:8000', httpClient: client);
      try {
        await api.sendFrame(
          bus: 'sim_bus_1',
          canId: 0x800,
          dlc: 1,
          data: const <int>[0],
        );
        fail('Expected an ApiException');
      } on ApiException catch (error) {
        expect(error.message, contains('0x7FF'));
      }
    });

    test('normalizeBaseUrl adds schemes and strips slashes', () {
      expect(
        ApiClient.normalizeBaseUrl('http://10.0.2.2:8000/'),
        'http://10.0.2.2:8000',
      );
      expect(
        ApiClient.normalizeBaseUrl('10.0.2.2:8000'),
        'http://10.0.2.2:8000',
      );
      expect(ApiClient.normalizeBaseUrl('  '), ApiClient.defaultBaseUrl);
    });
  });
}
