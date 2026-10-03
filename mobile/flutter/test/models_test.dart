// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'dart:convert';

import 'package:canforge/models/bus_info.dart';
import 'package:canforge/models/diagnostics.dart';
import 'package:canforge/models/ecu.dart';
import 'package:canforge/models/frame.dart';
import 'package:canforge/models/replay.dart';
import 'package:canforge/models/signal.dart';
import 'package:canforge/models/stats.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('CanFrame', () {
    const contractFrame =
        '{"can_id":256,"can_id_hex":"0x100","extended":false,"dlc":8,'
        '"data":[16,39,0,0,0,0,0,0],"data_hex":"10 27 00 00 00 00 00 00",'
        '"timestamp":1234567890.123,"channel":0,"direction":"tx",'
        '"flags":{"rtr":false,"error":false}}';

    test('fromJson parses the contract frame exactly', () {
      final frame =
          CanFrame.fromJson(jsonDecode(contractFrame) as Map<String, dynamic>);
      expect(frame.canId, 256);
      expect(frame.canIdHex, '0x100');
      expect(frame.extended, isFalse);
      expect(frame.dlc, 8);
      expect(frame.data, <int>[16, 39, 0, 0, 0, 0, 0, 0]);
      expect(frame.dataHex, '10 27 00 00 00 00 00 00');
      expect(frame.timestamp, 1234567890.123);
      expect(frame.channel, 0);
      expect(frame.direction, 'tx');
      expect(frame.rtr, isFalse);
      expect(frame.error, isFalse);
      expect(frame.isTx, isTrue);
    });

    test('toJson round-trips the contract representation', () {
      final frame =
          CanFrame.fromJson(jsonDecode(contractFrame) as Map<String, dynamic>);
      expect(frame.toJson(), jsonDecode(contractFrame));
    });

    test('rx frames with rtr/error flags map correctly', () {
      const json =
          '{"can_id":536870911,"can_id_hex":"0x1FFFFFFF","extended":true,'
          '"dlc":1,"data":[255],"data_hex":"FF","timestamp":1.5,"channel":2,'
          '"direction":"rx","flags":{"rtr":true,"error":true}}';
      final frame = CanFrame.fromJson(jsonDecode(json) as Map<String, dynamic>);
      expect(frame.isTx, isFalse);
      expect(frame.extended, isTrue);
      expect(frame.rtr, isTrue);
      expect(frame.error, isTrue);
      expect(frame.data, <int>[255]);
    });
  });

  group('FramePage / FrameSendAck', () {
    test('parses the frames page payload', () {
      const json =
          '{"frames":[{"can_id":256,"can_id_hex":"0x100","extended":false,'
          '"dlc":8,"data":[16,39,0,0,0,0,0,0],'
          '"data_hex":"10 27 00 00 00 00 00 00","timestamp":1234567890.123,'
          '"channel":0,"direction":"tx","flags":{"rtr":false,"error":false}}],'
          '"total":1234,"returned":1}';
      final page = FramePage.fromJson(jsonDecode(json) as Map<String, dynamic>);
      expect(page.total, 1234);
      expect(page.returned, 1);
      expect(page.frames, hasLength(1));
      expect(page.frames.single.canIdHex, '0x100');
    });

    test('parses the send-frame acknowledgement', () {
      const json =
          '{"accepted":true,"frame":{"can_id":256,"can_id_hex":"0x100",'
          '"extended":false,"dlc":3,"data":[1,2,3],"data_hex":"01 02 03",'
          '"timestamp":10.25,"channel":0,"direction":"tx",'
          '"flags":{"rtr":false,"error":false}}}';
      final ack =
          FrameSendAck.fromJson(jsonDecode(json) as Map<String, dynamic>);
      expect(ack.accepted, isTrue);
      expect(ack.frame.dlc, 3);
      expect(ack.frame.data, <int>[1, 2, 3]);
    });
  });

  group('Statistics', () {
    const contractStats = '{"total_frames":1234,"frames_per_second":98.7,'
        '"bytes_per_second":987.0,"bus_utilization_pct":0.16,"error_frames":0,'
        '"active_ecu_count":4,"uptime_s":12.5,"per_id_counts":{"0x100":310},'
        '"history":[{"t":1.0,"fps":99.1,"bytes_per_second":991.0}]}';

    test('fromJson parses the contract payload', () {
      final stats = Statistics.fromJson(
          jsonDecode(contractStats) as Map<String, dynamic>);
      expect(stats.totalFrames, 1234);
      expect(stats.framesPerSecond, 98.7);
      expect(stats.bytesPerSecond, 987.0);
      expect(stats.busUtilizationPct, 0.16);
      expect(stats.errorFrames, 0);
      expect(stats.activeEcuCount, 4);
      expect(stats.uptimeS, 12.5);
      expect(stats.perIdCounts, <String, int>{'0x100': 310});
      expect(stats.history, hasLength(1));
      expect(stats.history.single.t, 1.0);
      expect(stats.history.single.fps, 99.1);
      expect(stats.history.single.bytesPerSecond, 991.0);
    });

    test('empty snapshot has neutral defaults', () {
      const stats = Statistics.empty;
      expect(stats.totalFrames, 0);
      expect(stats.history, isEmpty);
      expect(stats.perIdCounts, isEmpty);
    });

    test('formatUptime formats durations', () {
      expect(formatUptime(0), '0 s');
      expect(formatUptime(59.4), '59 s');
      expect(formatUptime(83.2), '1m 23s');
      expect(formatUptime(3725), '1h 02m');
    });
  });

  group('Signal decoding', () {
    const engineStatus = MessageDefinition(
      canId: 256,
      name: 'EngineStatus',
      length: 8,
      signals: <SignalDefinition>[
        SignalDefinition(
          name: 'EngineRPM',
          startBit: 0,
          bitLength: 16,
          byteOrder: 'intel',
          isSigned: false,
          scale: 0.25,
          offset: 0,
          minimum: 0,
          maximum: 8000,
          unit: 'rpm',
        ),
        SignalDefinition(
          name: 'CoolantTempC',
          startBit: 16,
          bitLength: 8,
          byteOrder: 'intel',
          isSigned: true,
          scale: 1,
          offset: -40,
          minimum: -40,
          maximum: 150,
          unit: 'degC',
        ),
        SignalDefinition(
          name: 'ThrottlePositionPct',
          startBit: 24,
          bitLength: 8,
          byteOrder: 'intel',
          isSigned: false,
          scale: 0.4,
          offset: 0,
          minimum: 0,
          maximum: 100,
          unit: '%',
        ),
      ],
    );

    test('DecodeResult.fromJson maps the contract fields', () {
      const json = '{"message":"EngineStatus","signals":[{"name":"EngineRPM",'
          '"raw_value":4000,"physical_value":1000.0,"unit":"rpm",'
          '"in_range":true}]}';
      final result =
          DecodeResult.fromJson(jsonDecode(json) as Map<String, dynamic>);
      expect(result.message, 'EngineStatus');
      final signal = result.signals.single;
      expect(signal.name, 'EngineRPM');
      expect(signal.rawValue, 4000);
      expect(signal.physicalValue, 1000.0);
      expect(signal.unit, 'rpm');
      expect(signal.inRange, isTrue);
    });

    test('local decode matches the backend rules for EngineStatus', () {
      // raw 4000 (0x0FA0) * 0.25 = 1000 rpm; coolant 90 - 40 = 50 degC;
      // throttle 50 * 0.4 = 20 %.
      final decoded =
          decodeSignals(engineStatus, <int>[0xA0, 0x0F, 90, 50, 0, 0, 0, 0]);
      expect(decoded[0].rawValue, 4000);
      expect(decoded[0].physicalValue, 1000.0);
      expect(decoded[0].inRange, isTrue);
      expect(decoded[1].physicalValue, 50.0);
      expect(decoded[2].physicalValue, 20.0);
      // Throttle 251 * 0.4 = 100.4 % → out of range.
      final outOfRange = decodeSignals(
        engineStatus,
        <int>[0, 0, 0, 251, 0, 0, 0, 0],
      )[2];
      expect(outOfRange.physicalValue, 100.4);
      expect(outOfRange.inRange, isFalse);
    });

    test('motorola bit numbering extracts MSB-first fields', () {
      const message = MessageDefinition(
        canId: 1,
        name: 'MotoTest',
        length: 8,
        signals: <SignalDefinition>[
          SignalDefinition(
            name: 'Value',
            startBit: 7,
            bitLength: 16,
            byteOrder: 'motorola',
            isSigned: false,
            scale: 1,
            offset: 0,
            unit: '',
          ),
        ],
      );
      final decoded =
          decodeSignals(message, <int>[0xAB, 0xCD, 0, 0, 0, 0, 0, 0]);
      expect(decoded.single.rawValue, 0xABCD);
    });

    test('signed intel signals wrap to negative values', () {
      const message = MessageDefinition(
        canId: 2,
        name: 'SignedTest',
        length: 8,
        signals: <SignalDefinition>[
          SignalDefinition(
            name: 'Torque',
            startBit: 0,
            bitLength: 16,
            byteOrder: 'intel',
            isSigned: true,
            scale: 1,
            offset: 0,
            unit: 'Nm',
          ),
        ],
      );
      final decoded =
          decodeSignals(message, <int>[0xF0, 0xFF, 0, 0, 0, 0, 0, 0]);
      expect(decoded.single.rawValue, -16);
      expect(decoded.single.physicalValue, -16.0);
    });

    test('SignalDatabase.fromJson parses the demo database shape', () {
      const json = '{"database":{"namespace":"CANForgeDemoVehicle","messages":['
          '{"can_id":256,"name":"EngineStatus","length":8,"signals":['
          '{"name":"EngineRPM","start_bit":0,"bit_length":16,"byte_order":'
          '"intel","is_signed":false,"scale":0.25,"offset":0.0,"minimum":0.0,'
          '"maximum":8000.0,"unit":"rpm"}]}]}}';
      final database =
          SignalDatabase.fromJson(jsonDecode(json) as Map<String, dynamic>);
      expect(database.namespace, 'CANForgeDemoVehicle');
      expect(database.messages, hasLength(1));
      expect(database.messageFor(256)?.name, 'EngineStatus');
      expect(database.messageFor(999), isNull);
    });

    test('formatPhysicalValue keeps values compact', () {
      expect(formatPhysicalValue(1000.0), '1,000');
      expect(formatPhysicalValue(20.0), '20');
      expect(formatPhysicalValue(12.25), '12.25');
      expect(formatPhysicalValue(12.5), '12.5');
    });
  });

  group('Ecu / EcuStatusUpdate', () {
    const contractEcu =
        '{"name":"EngineECU","bus":"sim_bus_1","base_can_id":"0x100",'
        '"tx_count":10,"rx_count":0,"status":"online","periodic_messages":['
        '{"can_id":256,"dlc":8,"period_ms":10,"pattern":"rpm_sweep"}]}';

    test('Ecu.fromJson parses the contract payload', () {
      final ecu = Ecu.fromJson(jsonDecode(contractEcu) as Map<String, dynamic>);
      expect(ecu.name, 'EngineECU');
      expect(ecu.bus, 'sim_bus_1');
      expect(ecu.baseCanId, '0x100');
      expect(ecu.txCount, 10);
      expect(ecu.rxCount, 0);
      expect(ecu.status, 'online');
      expect(ecu.isOnline, isTrue);
      final periodic = ecu.periodicMessages.single;
      expect(periodic.canId, 256);
      expect(periodic.dlc, 8);
      expect(periodic.periodMs, 10);
      expect(periodic.pattern, 'rpm_sweep');
      expect(periodic.canIdHex, '0x100');
    });

    test('copyWith merges live counters', () {
      final ecu = Ecu.fromJson(jsonDecode(contractEcu) as Map<String, dynamic>);
      final merged = ecu.copyWith(status: 'offline', txCount: 42);
      expect(merged.status, 'offline');
      expect(merged.txCount, 42);
      expect(merged.rxCount, 0);
      expect(merged.periodicMessages, hasLength(1));
    });

    test('EcuStatusUpdate.fromJson parses WebSocket payloads', () {
      const json = '{"name":"EngineECU","bus":"sim_bus_1","status":"online",'
          '"tx_count":10,"rx_count":0}';
      final update =
          EcuStatusUpdate.fromJson(jsonDecode(json) as Map<String, dynamic>);
      expect(update.name, 'EngineECU');
      expect(update.status, 'online');
      expect(update.txCount, 10);
    });

    test('formatCanId pads short ids', () {
      expect(formatCanId(0), '0x000');
      expect(formatCanId(256), '0x100');
      expect(formatCanId(0x1FFFFFFF), '0x1FFFFFFF');
    });
  });

  group('Diagnostics models', () {
    test('identify response parses', () {
      const json = '{"ecu":"EngineECU","service":"identify","result":{'
          '"ecu_name":"EngineECU","part_number":"CFG-ENG-01",'
          '"serial_number":"CF-SIM-0001","synthetic_vin":"CFSIM2026ENG0001"}}';
      final result = DiagnosticsReadResult.fromJson(
          jsonDecode(json) as Map<String, dynamic>);
      expect(result.service, 'identify');
      expect(result.identify!.partNumber, 'CFG-ENG-01');
      expect(result.identify!.syntheticVin, 'CFSIM2026ENG0001');
      expect(result.didValue, isNull);
      expect(result.dtcs, isEmpty);
    });

    test('read_data response parses', () {
      const json = '{"ecu":"EngineECU","service":"read_data","did":"0xF190",'
          '"value":"CFSIM2026ENG0001","unit":""}';
      final result = DiagnosticsReadResult.fromJson(
          jsonDecode(json) as Map<String, dynamic>);
      expect(result.service, 'read_data');
      expect(result.didValue!.did, '0xF190');
      expect(result.didValue!.value, 'CFSIM2026ENG0001');
      expect(result.didValue!.unit, '');
    });

    test('read_dtc response parses', () {
      const json =
          '{"ecu":"EngineECU","service":"read_dtc","dtcs":[{"code":"CF101",'
          '"status":"active","description":"Simulated: coolant temperature '
          'above threshold"}]}';
      final result = DiagnosticsReadResult.fromJson(
          jsonDecode(json) as Map<String, dynamic>);
      expect(result.service, 'read_dtc');
      final dtc = result.dtcs.single;
      expect(dtc.code, 'CF101');
      expect(dtc.isActive, isTrue);
      expect(dtc.description, startsWith('Simulated:'));
    });

    test('clear response parses', () {
      const json = '{"ecu":"EngineECU","cleared":2,"remaining":0}';
      final result =
          ClearDtcResult.fromJson(jsonDecode(json) as Map<String, dynamic>);
      expect(result.ecu, 'EngineECU');
      expect(result.cleared, 2);
      expect(result.remaining, 0);
    });
  });

  group('Replay / simulation / logs models', () {
    test('replay start result parses', () {
      const json = '{"started":true,"replay_id":"replay-1","frame_count":500,'
          '"speed":1.0}';
      final result =
          ReplayStartResult.fromJson(jsonDecode(json) as Map<String, dynamic>);
      expect(result.started, isTrue);
      expect(result.replayId, 'replay-1');
      expect(result.frameCount, 500);
      expect(result.speed, 1.0);
    });

    test('replay control result maps states', () {
      const paused = '{"ok":true,"state":"paused"}';
      expect(
        ReplayControlResult.fromJson(
            jsonDecode(paused) as Map<String, dynamic>),
        isA<ReplayControlResult>().having(
          (r) => r.state,
          'state',
          ReplayState.paused,
        ),
      );
      const stopped = '{"ok":true,"state":"stopped"}';
      expect(
        replayStateFromString(
          (jsonDecode(stopped) as Map<String, dynamic>)['state'] as String,
        ),
        ReplayState.stopped,
      );
    });

    test('simulation start/stop parse', () {
      const start =
          '{"started":true,"session_id":"abc-123","preset":"demo_vehicle",'
          '"engine_mode":"native"}';
      final startResult = SimulationStartResult.fromJson(
          jsonDecode(start) as Map<String, dynamic>);
      expect(startResult.sessionId, 'abc-123');
      expect(startResult.engineMode, 'native');

      const stop =
          '{"stopped":true,"summary":{"duration_s":10.0,"total_frames":987,'
          '"avg_frames_per_second":98.7}}';
      final stopResult = SimulationStopResult.fromJson(
          jsonDecode(stop) as Map<String, dynamic>);
      expect(stopResult.summary.totalFrames, 987);
      expect(stopResult.summary.avgFramesPerSecond, 98.7);
    });

    test('logs info parses sessions and epoch start times', () {
      const json =
          '{"current_buffer_frames":5000,"sessions":[{"session_id":"s1",'
          '"started_at":1700000000.5,"duration_s":12.0,"total_frames":800}]}';
      final logs = LogsInfo.fromJson(jsonDecode(json) as Map<String, dynamic>);
      expect(logs.currentBufferFrames, 5000);
      final session = logs.sessions.single;
      expect(session.sessionId, 's1');
      expect(session.durationS, 12.0);
      expect(session.totalFrames, 800);
      expect(session.startedAt, contains('2023'));
    });

    test('log export parses', () {
      const json = '{"format":"csv","filename":"canforge_session_current.csv",'
          '"content":"a,b\\n1,2"}';
      final export =
          LogExport.fromJson(jsonDecode(json) as Map<String, dynamic>);
      expect(export.format, 'csv');
      expect(export.filename, 'canforge_session_current.csv');
      expect(export.content, contains(','));
    });
  });

  group('Bus / health / status models', () {
    test('BusInfo parses the contract payload', () {
      const json = '{"name":"sim_bus_1","bitrate":500000,"ecu_count":4,'
          '"frame_count":1234,"status":"running"}';
      final bus = BusInfo.fromJson(jsonDecode(json) as Map<String, dynamic>);
      expect(bus.name, 'sim_bus_1');
      expect(bus.bitrate, 500000);
      expect(bus.isRunning, isTrue);
    });

    test('HealthInfo parses the contract payload', () {
      const json =
          '{"status":"ok","version":"1.0.0","engine":{"mode":"native"},'
          '"uptime_s":12.3}';
      final health =
          HealthInfo.fromJson(jsonDecode(json) as Map<String, dynamic>);
      expect(health.isOk, isTrue);
      expect(health.version, '1.0.0');
      expect(health.engine.mode, 'native');
      expect(health.uptimeS, 12.3);
    });

    test('ServerStatus parses the WebSocket status channel', () {
      const json =
          '{"connected":true,"engine_mode":"native","simulation_running":true}';
      final status =
          ServerStatus.fromJson(jsonDecode(json) as Map<String, dynamic>);
      expect(status.connected, isTrue);
      expect(status.engineMode, 'native');
      expect(status.simulationRunning, isTrue);
    });

    test('ServerConfig parses the config payload', () {
      const json = '{"version":"1.0.0","engine":{"mode_setting":"auto"},'
          '"defaults":{"preset":"demo_vehicle"},"limits":{'
          '"frame_buffer":10000,"ws_batch_ms":100}}';
      final config =
          ServerConfig.fromJson(jsonDecode(json) as Map<String, dynamic>);
      expect(config.version, '1.0.0');
      expect(config.engineModeSetting, 'auto');
      expect(config.defaultPreset, 'demo_vehicle');
      expect(config.frameBufferLimit, 10000);
      expect(config.wsBatchMs, 100);
    });
  });
}
