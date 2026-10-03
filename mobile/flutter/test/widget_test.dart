// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'dart:async';

import 'package:canforge/models/frame.dart';
import 'package:canforge/screens/can_monitor_screen.dart';
import 'package:canforge/screens/dashboard_screen.dart';
import 'package:canforge/services/api_client.dart';
import 'package:canforge/services/ws_service.dart';
import 'package:canforge/state/app_controller.dart';
import 'package:canforge/theme.dart';
import 'package:canforge/widgets/empty_state.dart';
import 'package:canforge/widgets/frame_tile.dart';
import 'package:canforge/widgets/stat_card.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';

const String contractFrame =
    '{"can_id":256,"can_id_hex":"0x100","extended":false,"dlc":8,'
    '"data":[16,39,0,0,0,0,0,0],"data_hex":"10 27 00 00 00 00 00 00",'
    '"timestamp":1234567890.123,"channel":0,"direction":"tx",'
    '"flags":{"rtr":false,"error":false}}';

const String contractStats =
    '{"total_frames":1234,"frames_per_second":98.7,"bytes_per_second":987.0,'
    '"bus_utilization_pct":0.16,"error_frames":0,"active_ecu_count":4,'
    '"uptime_s":12.5,"per_id_counts":{"0x100":310},'
    '"history":[{"t":1.0,"fps":99.1,"bytes_per_second":991.0}]}';

const String contractEcus =
    '{"ecus":[{"name":"EngineECU","bus":"sim_bus_1","base_can_id":"0x100",'
    '"tx_count":10,"rx_count":0,"status":"online","periodic_messages":['
    '{"can_id":256,"dlc":8,"period_ms":10,"pattern":"rpm_sweep"}]}]}';

/// In-memory WebSocket transport (same behavior as the service test fake).
class _FakeWsConnection implements WsConnection {
  final StreamController<String> _incoming = StreamController<String>();
  final StreamController<String> _outgoing = StreamController<String>();

  @override
  Stream<String> get incoming => _incoming.stream;

  @override
  StreamSink<String> get outgoing => _outgoing.sink;

  @override
  Future<void> close() async {
    await _incoming.close();
    await _outgoing.close();
  }
}

http.Client _backendMock({bool emptyFrames = false}) {
  return MockClient((request) async {
    switch (request.url.path) {
      case '/api/v1/health':
        return http.Response(
          '{"status":"ok","version":"1.0.0","engine":{"mode":"native"},'
          '"uptime_s":12.3}',
          200,
        );
      case '/api/v1/statistics':
        return http.Response(contractStats, 200);
      case '/api/v1/frames':
        return http.Response(
          emptyFrames
              ? '{"frames":[],"total":0,"returned":0}'
              : '{"frames":[$contractFrame],"total":1234,"returned":1}',
          200,
        );
      case '/api/v1/ecus':
        return http.Response(contractEcus, 200);
      case '/api/v1/signals':
        return http.Response(
          '{"database":{"namespace":"CANForgeDemoVehicle","messages":['
          '{"can_id":256,"name":"EngineStatus","length":8,"signals":['
          '{"name":"EngineRPM","start_bit":0,"bit_length":16,"byte_order":'
          '"intel","is_signed":false,"scale":0.25,"offset":0.0,"minimum":0.0,'
          '"maximum":8000.0,"unit":"rpm"}]}]}}',
          200,
        );
      case '/api/v1/buses':
        return http.Response(
          '{"buses":[{"name":"sim_bus_1","bitrate":500000,"ecu_count":4,'
          '"frame_count":1234,"status":"running"}]}',
          200,
        );
      case '/api/v1/logs':
        return http.Response(
          '{"current_buffer_frames":100,"sessions":[]}',
          200,
        );
      default:
        return http.Response('{"detail":"not found"}', 404);
    }
  });
}

AppController _controllerFor(http.Client client) => AppController(
      apiClient: ApiClient(baseUrl: 'http://test:8000', httpClient: client),
      wsService: WsService(
        wsUrl: 'ws://test:8000/ws',
        connectionFactory: (_) async => _FakeWsConnection(),
      ),
    );

void main() {
  testWidgets('StatCard renders label and value', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: CanForgeTheme.dark(),
        home: const Scaffold(
          body: StatCard(label: 'Frames/s', value: '98.7', icon: Icons.speed),
        ),
      ),
    );
    expect(find.text('Frames/s'), findsOneWidget);
    expect(find.text('98.7'), findsOneWidget);
  });

  testWidgets('StatCard renders unit and sublabel', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: CanForgeTheme.dark(),
        home: const Scaffold(
          body: StatCard(
            label: 'Bus load',
            value: '0.16',
            unit: '%',
            sublabel: 'utilization',
          ),
        ),
      ),
    );
    expect(find.text('0.16'), findsOneWidget);
    expect(find.text(' %'), findsOneWidget);
    expect(find.text('utilization'), findsOneWidget);
  });

  testWidgets('FrameTile shows direction badge, id and payload',
      (tester) async {
    const frame = CanFrame(
      canId: 256,
      canIdHex: '0x100',
      extended: false,
      dlc: 8,
      data: <int>[16, 39, 0, 0, 0, 0, 0, 0],
      dataHex: '10 27 00 00 00 00 00 00',
      timestamp: 1234567890.123,
      channel: 0,
      direction: 'tx',
      rtr: false,
      error: false,
    );
    var taps = 0;
    await tester.pumpWidget(
      MaterialApp(
        theme: CanForgeTheme.dark(),
        home: Scaffold(
          body: FrameTile(frame: frame, onTap: () => taps++),
        ),
      ),
    );
    expect(find.text('0x100'), findsOneWidget);
    expect(find.text('TX'), findsOneWidget);
    expect(find.text('DLC 8'), findsOneWidget);
    expect(find.text('10 27 00 00 00 00 00 00'), findsOneWidget);
    await tester.tap(find.text('0x100'));
    expect(taps, 1);
  });

  testWidgets('EmptyState renders message and action', (tester) async {
    var fired = 0;
    await tester.pumpWidget(
      MaterialApp(
        theme: CanForgeTheme.dark(),
        home: Scaffold(
          body: EmptyState(
            icon: Icons.inbox_outlined,
            title: 'No frames yet',
            message: 'Start the simulation to generate traffic.',
            actionLabel: 'Start',
            onAction: () => fired++,
          ),
        ),
      ),
    );
    expect(find.text('No frames yet'), findsOneWidget);
    expect(
        find.text('Start the simulation to generate traffic.'), findsOneWidget);
    await tester.tap(find.text('Start'));
    expect(fired, 1);
  });

  testWidgets('DashboardScreen renders KPI cards from the controller state',
      (tester) async {
    final controller = _controllerFor(_backendMock());
    addTearDown(controller.dispose);
    await controller.initialize();

    await tester.pumpWidget(
      ChangeNotifierProvider<AppController>.value(
        value: controller,
        child: MaterialApp(
          theme: CanForgeTheme.dark(),
          home: const Scaffold(body: DashboardScreen()),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Frames/s'), findsOneWidget);
    expect(find.text('Total frames'), findsOneWidget);
    expect(find.text('Active ECUs'), findsOneWidget);
    expect(find.text('Bus load'), findsOneWidget);
    expect(find.text('1,234'), findsOneWidget);
    expect(find.text('98.7'), findsWidgets);
    expect(find.text('Backend online'), findsOneWidget);
    expect(find.text('Start simulation'), findsOneWidget);

    // The dashboard scrolls on the 800x600 test surface — reveal the recent
    // frames section before asserting on it.
    await tester.drag(find.byType(ListView), const Offset(0, -500));
    await tester.pumpAndSettle();
    expect(find.text('Recent frames'), findsOneWidget);

    // Dispose before the test body ends so the WebSocket keep-alive timer
    // is cancelled before the framework checks for pending timers.
    controller.dispose();
  });

  testWidgets(
      'DashboardScreen shows an error card with retry when the '
      'backend is unreachable', (tester) async {
    final failing = MockClient((request) async {
      throw http.ClientException('refused', Uri.parse('http://test:8000'));
    });
    final controller = _controllerFor(failing);
    addTearDown(controller.dispose);
    await controller.initialize();

    await tester.pumpWidget(
      ChangeNotifierProvider<AppController>.value(
        value: controller,
        child: MaterialApp(
          theme: CanForgeTheme.dark(),
          home: const Scaffold(body: DashboardScreen()),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Backend unreachable'), findsOneWidget);
    expect(find.text('Retry'), findsOneWidget);
    expect(find.textContaining('Cannot reach'), findsOneWidget);

    // Dispose before the test body ends so the WebSocket keep-alive timer
    // is cancelled before the framework checks for pending timers.
    controller.dispose();
  });

  testWidgets('CanMonitorScreen renders the empty state without frames',
      (tester) async {
    final controller = _controllerFor(_backendMock(emptyFrames: true));
    addTearDown(controller.dispose);
    await controller.initialize();

    await tester.pumpWidget(
      ChangeNotifierProvider<AppController>.value(
        value: controller,
        child: MaterialApp(
          theme: CanForgeTheme.dark(),
          home: const Scaffold(body: CanMonitorScreen()),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('No frames'), findsOneWidget);
    expect(find.text('CAN ID filter'), findsOneWidget);

    // Dispose before the test body ends so the WebSocket keep-alive timer
    // is cancelled before the framework checks for pending timers.
    controller.dispose();
  });

  testWidgets('CanMonitorScreen lists buffered frames', (tester) async {
    final controller = _controllerFor(_backendMock());
    addTearDown(controller.dispose);
    await controller.initialize();

    await tester.pumpWidget(
      ChangeNotifierProvider<AppController>.value(
        value: controller,
        child: MaterialApp(
          theme: CanForgeTheme.dark(),
          home: const Scaffold(body: CanMonitorScreen()),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('0x100'), findsOneWidget);
    // 'TX' also appears as a direction-filter segment label, so scope the
    // assertion to the frame tile badge.
    expect(
      find.descendant(of: find.byType(FrameTile), matching: find.text('TX')),
      findsOneWidget,
    );
    expect(find.text('10 27 00 00 00 00 00 00'), findsOneWidget);

    // Dispose before the test body ends so the WebSocket keep-alive timer
    // is cancelled before the framework checks for pending timers.
    controller.dispose();
  });
}
