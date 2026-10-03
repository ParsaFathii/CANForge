// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'dart:async';

import 'package:canforge/models/frame.dart';
import 'package:canforge/services/ws_service.dart';
import 'package:flutter_test/flutter_test.dart';

/// In-memory transport used to fake the CANForge WebSocket endpoint.
class FakeWsConnection implements WsConnection {
  final StreamController<String> _incoming = StreamController<String>();
  final StreamController<String> _outgoing = StreamController<String>();
  bool closed = false;

  @override
  Stream<String> get incoming => _incoming.stream;

  @override
  StreamSink<String> get outgoing => _outgoing.sink;

  /// Everything the client sends (JSON strings).
  Stream<String> get sent => _outgoing.stream;

  @override
  Future<void> close() async {
    closed = true;
    await _incoming.close();
    // Do not await `_outgoing.close()`: a single-subscription controller
    // that nobody listens to never completes its close future (the done
    // event stays buffered), which would hang tests that close a
    // connection whose sent stream has no listener.
    unawaited(_outgoing.close());
  }

  /// Server → client message.
  void push(String message) => _incoming.add(message);
}

const String contractFrame =
    '{"can_id":256,"can_id_hex":"0x100","extended":false,"dlc":8,'
    '"data":[16,39,0,0,0,0,0,0],"data_hex":"10 27 00 00 00 00 00 00",'
    '"timestamp":1234567890.123,"channel":0,"direction":"tx",'
    '"flags":{"rtr":false,"error":false}}';

void main() {
  group('WsService', () {
    test('connects, subscribes and reports the live state', () async {
      final connection = FakeWsConnection();
      final sent = <String>[];
      connection.sent.listen(sent.add);
      final service = WsService(
        wsUrl: 'ws://test:8000/ws',
        connectionFactory: (_) async => connection,
      );
      addTearDown(service.dispose);
      final states = <WsConnectionState>[];
      final subscription = service.statusStream.listen(states.add);
      addTearDown(subscription.cancel);

      service.subscribe(const <String>['frames', 'statistics', 'ecu_status']);
      service.connect();
      await Future<void>.delayed(Duration.zero);

      expect(service.state, WsConnectionState.live);
      expect(states, <WsConnectionState>[
        WsConnectionState.connecting,
        WsConnectionState.live,
      ]);
      expect(
        sent,
        <String>[
          '{"type":"subscribe","channels":["frames","statistics","ecu_status"]}'
        ],
      );
    });

    test('parses frame batches from the frames channel', () async {
      final connection = FakeWsConnection();
      final service = WsService(
        wsUrl: 'ws://test:8000/ws',
        connectionFactory: (_) async => connection,
      );
      addTearDown(service.dispose);
      final batches = <List<CanFrame>>[];
      final subscription = service.framesStream.listen(batches.add);
      addTearDown(subscription.cancel);

      service.connect();
      await Future<void>.delayed(Duration.zero);
      connection.push('{"channel":"frames","data":[$contractFrame]}');
      await Future<void>.delayed(Duration.zero);

      expect(batches, hasLength(1));
      final frame = batches.single.single;
      expect(frame.canId, 256);
      expect(frame.canIdHex, '0x100');
      expect(frame.data, <int>[16, 39, 0, 0, 0, 0, 0, 0]);
      expect(frame.isTx, isTrue);
      expect(service.lastMessageAt, isNotNull);
    });

    test('parses statistics payloads from the statistics channel', () async {
      final connection = FakeWsConnection();
      final service = WsService(
        wsUrl: 'ws://test:8000/ws',
        connectionFactory: (_) async => connection,
      );
      addTearDown(service.dispose);
      final statistics = <Object?>[];
      final subscription = service.statisticsStream.listen(statistics.add);
      addTearDown(subscription.cancel);

      service.connect();
      await Future<void>.delayed(Duration.zero);
      connection.push(
        '{"channel":"statistics","data":{"total_frames":1234,'
        '"frames_per_second":98.7,"bytes_per_second":987.0,'
        '"bus_utilization_pct":0.16,"error_frames":0,"active_ecu_count":4,'
        '"uptime_s":12.5,"per_id_counts":{"0x100":310},'
        '"history":[{"t":1.0,"fps":99.1,"bytes_per_second":991.0}]}}',
      );
      await Future<void>.delayed(Duration.zero);

      expect(statistics, hasLength(1));
    });

    test('parses server status and pong messages', () async {
      final connection = FakeWsConnection();
      final service = WsService(
        wsUrl: 'ws://test:8000/ws',
        connectionFactory: (_) async => connection,
      );
      addTearDown(service.dispose);
      final statuses = <Object?>[];
      final pongs = <Object?>[];
      final statusSubscription =
          service.serverStatusStream.listen(statuses.add);
      final pongSubscription = service.pongStream.listen(pongs.add);
      addTearDown(statusSubscription.cancel);
      addTearDown(pongSubscription.cancel);

      service.connect();
      await Future<void>.delayed(Duration.zero);
      connection.push(
        '{"channel":"status","data":{"connected":true,'
        '"engine_mode":"native","simulation_running":true}}',
      );
      connection.push('{"type":"pong"}');
      await Future<void>.delayed(Duration.zero);

      expect(statuses, hasLength(1));
      expect(pongs, hasLength(1));
    });

    test('reconnects with backoff after a failed connection attempt', () async {
      var attempts = 0;
      FakeWsConnection? second;
      final service = WsService(
        wsUrl: 'ws://test:8000/ws',
        connectionFactory: (_) async {
          attempts++;
          if (attempts == 1) {
            throw StateError('connection refused');
          }
          return second = FakeWsConnection();
        },
      );
      addTearDown(service.dispose);
      final states = <WsConnectionState>[];
      final subscription = service.statusStream.listen(states.add);
      addTearDown(subscription.cancel);

      service.connect();
      await Future<void>.delayed(Duration.zero);
      expect(service.state, WsConnectionState.disconnected);
      expect(attempts, 1);

      // First backoff step is 500 ms.
      await Future<void>.delayed(const Duration(milliseconds: 800));
      expect(attempts, 2);
      expect(service.state, WsConnectionState.live);
      expect(second, isNotNull);
      expect(states, <WsConnectionState>[
        WsConnectionState.connecting,
        WsConnectionState.disconnected,
        WsConnectionState.connecting,
        WsConnectionState.live,
      ]);
    });

    test('reconnects when the transport closes underneath', () async {
      var attempts = 0;
      final connections = <FakeWsConnection>[];
      final service = WsService(
        wsUrl: 'ws://test:8000/ws',
        connectionFactory: (_) async {
          attempts++;
          final connection = FakeWsConnection();
          connections.add(connection);
          return connection;
        },
      );
      addTearDown(service.dispose);

      service.connect();
      await Future<void>.delayed(Duration.zero);
      expect(service.state, WsConnectionState.live);

      await connections.first.close();
      await Future<void>.delayed(const Duration(milliseconds: 800));
      expect(attempts, 2);
      expect(service.state, WsConnectionState.live);
    });

    test('disconnect() stops further reconnection attempts', () async {
      var attempts = 0;
      final service = WsService(
        wsUrl: 'ws://test:8000/ws',
        connectionFactory: (_) async {
          attempts++;
          throw StateError('still refused');
        },
      );
      addTearDown(service.dispose);

      service.connect();
      await Future<void>.delayed(Duration.zero);
      expect(service.state, WsConnectionState.disconnected);
      service.disconnect();
      await Future<void>.delayed(const Duration(milliseconds: 800));
      expect(attempts, 1);
      expect(service.state, WsConnectionState.disconnected);
    });

    test('wsUrlFromHttpBase maps http(s) and bare hosts', () {
      expect(
        WsService.wsUrlFromHttpBase('http://10.0.2.2:8000'),
        'ws://10.0.2.2:8000/ws',
      );
      expect(
        WsService.wsUrlFromHttpBase('http://localhost:8000/'),
        'ws://localhost:8000/ws',
      );
      expect(
        WsService.wsUrlFromHttpBase('https://example.com'),
        'wss://example.com/ws',
      );
      expect(
        WsService.wsUrlFromHttpBase('ws://example.com:8000'),
        'ws://example.com:8000/ws',
      );
      expect(
        WsService.wsUrlFromHttpBase('10.0.2.2:8000'),
        'ws://10.0.2.2:8000/ws',
      );
    });
  });
}
