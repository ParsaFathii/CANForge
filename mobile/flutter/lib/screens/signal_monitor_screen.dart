// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'dart:async';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/frame.dart';
import '../models/signal.dart';
import '../services/ws_service.dart';
import '../state/app_controller.dart';
import '../theme.dart';
import '../widgets/empty_state.dart';
import '../widgets/sparkline.dart';
import '../widgets/status_chip.dart';

/// Signal monitor: pick a message from the signal database and follow its
/// decoded signal values live. Decoding happens on-device from the WebSocket
/// frame stream (no per-frame API calls).
class SignalMonitorScreen extends StatefulWidget {
  /// Creates the signal monitor screen.
  const SignalMonitorScreen({super.key});

  @override
  State<SignalMonitorScreen> createState() => _SignalMonitorScreenState();
}

class _SignalMonitorScreenState extends State<SignalMonitorScreen> {
  static const int _maxHistory = 48;

  StreamSubscription<List<CanFrame>>? _subscription;
  MessageDefinition? _selected;
  final Map<String, List<double>> _history = <String, List<double>>{};
  Map<String, DecodedSignal> _latest = <String, DecodedSignal>{};
  bool _started = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_started) {
      return;
    }
    _started = true;
    final controller = context.read<AppController>();
    _subscription = controller.frameBatches.listen(_onBatch);
    if (controller.signalDatabase == null) {
      controller.loadSignalDatabase().then((_) {
        if (mounted) {
          _selectDefault();
        }
      });
    } else {
      _selectDefault();
    }
  }

  @override
  void dispose() {
    _subscription?.cancel();
    super.dispose();
  }

  void _selectDefault() {
    final database = context.read<AppController>().signalDatabase;
    if (_selected == null && database != null && database.messages.isNotEmpty) {
      _select(database.messages.first);
    }
  }

  void _select(MessageDefinition message) {
    setState(() {
      _selected = message;
      _history.clear();
      _latest = <String, DecodedSignal>{};
    });
  }

  void _onBatch(List<CanFrame> batch) {
    final message = _selected;
    if (message == null) {
      return;
    }
    final matching = <CanFrame>[
      for (final frame in batch)
        if (frame.canId == message.canId) frame,
    ]..sort((a, b) => a.timestamp.compareTo(b.timestamp));
    if (matching.isEmpty) {
      return;
    }
    var latest = _latest;
    for (final frame in matching) {
      final decoded = decodeSignals(message, frame.data);
      for (final signal in decoded) {
        final series = _history.putIfAbsent(signal.name, () => <double>[]);
        series.add(signal.physicalValue);
        if (series.length > _maxHistory) {
          series.removeRange(0, series.length - _maxHistory);
        }
      }
      latest = <String, DecodedSignal>{
        for (final signal in decoded) signal.name: signal,
      };
    }
    if (!mounted) {
      return;
    }
    setState(() => _latest = latest);
  }

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<AppController>();
    final theme = Theme.of(context);
    final database = controller.signalDatabase;
    final live = controller.wsState == WsConnectionState.live;

    if (database == null) {
      return ListView(
        children: const <Widget>[
          EmptyState(
            icon: Icons.download_outlined,
            title: 'Loading signal database…',
            message: 'Fetching the DBC-like signal definitions from the '
                'backend.',
          ),
        ],
      );
    }
    if (database.messages.isEmpty) {
      return ListView(
        children: <Widget>[
          EmptyState(
            icon: Icons.insights_outlined,
            title: 'No signal definitions',
            message: 'The backend returned an empty signal database.',
            actionLabel: 'Retry',
            onAction: controller.loadSignalDatabase,
          ),
        ],
      );
    }

    final selected = _selected != null && database.messages.contains(_selected)
        ? _selected!
        : null;

    return Column(
      children: <Widget>[
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              DropdownButtonFormField<MessageDefinition>(
                initialValue: selected,
                isExpanded: true,
                decoration: const InputDecoration(
                  labelText: 'Monitored message',
                  prefixIcon: Icon(Icons.insights_outlined, size: 18),
                ),
                items: <DropdownMenuItem<MessageDefinition>>[
                  for (final message in database.messages)
                    DropdownMenuItem<MessageDefinition>(
                      value: message,
                      child: Text('${message.canIdHex} · ${message.name}'),
                    ),
                ],
                onChanged: (message) {
                  if (message != null) {
                    _select(message);
                  }
                },
              ),
              const SizedBox(height: 8),
              Row(
                children: <Widget>[
                  Expanded(
                    child: Text(
                      'Values are decoded on-device from live frames '
                      '(${database.namespace}).',
                      style: theme.textTheme.bodySmall
                          ?.copyWith(color: theme.hintColor),
                    ),
                  ),
                  if (!live)
                    const StatusChip(
                        label: 'OFFLINE',
                        tone: StatusTone.negative,
                        dense: true),
                ],
              ),
            ],
          ),
        ),
        Expanded(
          child: selected == null
              ? const EmptyState(
                  icon: Icons.touch_app_outlined,
                  title: 'Pick a message',
                  message: 'Select a message above to monitor its signals.',
                )
              : _latest.isEmpty
                  ? ListView(
                      children: <Widget>[
                        EmptyState(
                          icon: Icons.show_chart,
                          title: 'Waiting for frames',
                          message: 'Listening for CAN id ${selected.canIdHex} '
                              '(${selected.name}). Start the simulation to '
                              'produce traffic.',
                        ),
                      ],
                    )
                  : GridView.count(
                      padding: const EdgeInsets.fromLTRB(16, 12, 16, 20),
                      crossAxisCount:
                          MediaQuery.of(context).size.width > 640 ? 3 : 2,
                      mainAxisSpacing: 12,
                      crossAxisSpacing: 12,
                      childAspectRatio: 0.98,
                      children: <Widget>[
                        for (final signal in selected.signals)
                          _SignalTile(
                            signal: signal,
                            latest: _latest[signal.name],
                            history: _history[signal.name] ?? const <double>[],
                          ),
                      ],
                    ),
        ),
      ],
    );
  }
}

class _SignalTile extends StatelessWidget {
  const _SignalTile({
    required this.signal,
    required this.latest,
    required this.history,
  });

  final SignalDefinition signal;
  final DecodedSignal? latest;
  final List<double> history;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final value = latest;
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: CanForgeTheme.panel(context),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Expanded(
                child: Text(
                  signal.name,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: theme.textTheme.labelLarge
                      ?.copyWith(fontWeight: FontWeight.w700),
                ),
              ),
              StatusChip(
                label: value == null ? '-' : (value.inRange ? 'OK' : 'RANGE'),
                tone: value == null
                    ? StatusTone.neutral
                    : (value.inRange
                        ? StatusTone.positive
                        : StatusTone.negative),
                dense: true,
              ),
            ],
          ),
          const Spacer(),
          FittedBox(
            fit: BoxFit.scaleDown,
            alignment: Alignment.centerLeft,
            child: Text(
              value == null ? '-' : formatPhysicalValue(value.physicalValue),
              style: CanForgeTheme.mono(
                fontSize: 22,
                color: theme.colorScheme.onSurface,
                fontWeight: FontWeight.w700,
              ),
            ),
          ),
          if (value != null && value.unit.isNotEmpty)
            Text(
              value.unit,
              style:
                  theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
            ),
          const SizedBox(height: 8),
          Sparkline(data: history, height: 30),
        ],
      ),
    );
  }
}
