// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:provider/provider.dart';

import '../models/frame.dart';
import '../services/ws_service.dart';
import '../state/app_controller.dart';
import '../theme.dart';
import '../widgets/empty_state.dart';
import '../widgets/frame_tile.dart';
import '../widgets/status_chip.dart';

/// Live CAN frame monitor: pausable list, CAN id filter (hex) and direction
/// filter; pull-to-refresh works as a fallback while the WebSocket is down.
class CanMonitorScreen extends StatefulWidget {
  /// Creates the monitor screen.
  const CanMonitorScreen({super.key});

  @override
  State<CanMonitorScreen> createState() => _CanMonitorScreenState();
}

/// Parses a CAN id filter: accepts `0x100` or plain hex like `100`.
/// Returns null for empty or invalid input.
int? parseCanIdFilter(String raw) {
  final text = raw.trim().toLowerCase();
  if (text.isEmpty) {
    return null;
  }
  final hex = text.startsWith('0x') ? text.substring(2) : text;
  if (hex.isEmpty || hex.length > 8) {
    return null;
  }
  if (!RegExp(r'^[0-9a-f]+$').hasMatch(hex)) {
    return null;
  }
  return int.tryParse(hex, radix: 16);
}

class _CanMonitorScreenState extends State<CanMonitorScreen> {
  final TextEditingController _idFilterController = TextEditingController();
  int? _parsedId;
  bool _idValid = true;
  int _direction = 0; // 0 = all, 1 = tx, 2 = rx
  bool _paused = false;
  List<CanFrame> _pausedFrames = const <CanFrame>[];

  @override
  void dispose() {
    _idFilterController.dispose();
    super.dispose();
  }

  int? get _activeIdFilter => _idValid ? _parsedId : null;

  String? get _activeDirection =>
      _direction == 1 ? 'tx' : (_direction == 2 ? 'rx' : null);

  bool _matches(CanFrame frame) {
    if (_activeIdFilter != null && frame.canId != _activeIdFilter) {
      return false;
    }
    if (_direction == 1 && !frame.isTx) {
      return false;
    }
    if (_direction == 2 && frame.isTx) {
      return false;
    }
    return true;
  }

  List<CanFrame> _visibleFrames(List<CanFrame> source) => <CanFrame>[
        for (final frame in source)
          if (_matches(frame)) frame
      ];

  void _onFilterChanged(String value) {
    setState(() {
      _parsedId = parseCanIdFilter(value);
      _idValid = value.trim().isEmpty || _parsedId != null;
    });
  }

  void _togglePause(List<CanFrame> currentVisible) {
    setState(() {
      if (_paused) {
        _paused = false;
        _pausedFrames = const <CanFrame>[];
      } else {
        _paused = true;
        _pausedFrames = List<CanFrame>.of(currentVisible);
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<AppController>();
    final theme = Theme.of(context);
    final liveFrames = _visibleFrames(controller.frames);
    final frames = _paused ? _pausedFrames : liveFrames;
    final live = controller.wsState == WsConnectionState.live;

    return Column(
      children: <Widget>[
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
          child: Column(
            children: <Widget>[
              Row(
                children: <Widget>[
                  Expanded(
                    child: TextField(
                      controller: _idFilterController,
                      onChanged: _onFilterChanged,
                      inputFormatters: <TextInputFormatter>[
                        FilteringTextInputFormatter.allow(
                          RegExp(r'[0-9a-fA-FxX]'),
                        ),
                      ],
                      decoration: InputDecoration(
                        labelText: 'CAN ID filter',
                        hintText: 'Hex, e.g. 0x100',
                        errorText:
                            _idValid ? null : 'Enter a hex id like 0x100',
                        isDense: true,
                        prefixIcon: const Icon(
                          Icons.filter_alt_outlined,
                          size: 18,
                        ),
                      ),
                      style: CanForgeTheme.mono(
                        fontSize: 14,
                        color: theme.colorScheme.onSurface,
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),
                  IconButton(
                    tooltip: _paused
                        ? 'Resume the live list'
                        : 'Pause the live list',
                    onPressed: () => _togglePause(frames),
                    icon: Icon(_paused ? Icons.play_arrow : Icons.pause),
                  ),
                ],
              ),
              const SizedBox(height: 4),
              Row(
                children: <Widget>[
                  SegmentedButton<int>(
                    segments: const <ButtonSegment<int>>[
                      ButtonSegment<int>(
                        value: 0,
                        label: Text('All'),
                      ),
                      ButtonSegment<int>(
                        value: 1,
                        label: Text('TX'),
                      ),
                      ButtonSegment<int>(
                        value: 2,
                        label: Text('RX'),
                      ),
                    ],
                    selected: <int>{_direction},
                    onSelectionChanged: (selection) =>
                        setState(() => _direction = selection.first),
                    showSelectedIcon: false,
                    style: const ButtonStyle(
                      visualDensity: VisualDensity.compact,
                    ),
                  ),
                  const SizedBox(width: 10),
                  const Expanded(child: ConnectionChip()),
                ],
              ),
              if (!live)
                Padding(
                  padding: const EdgeInsets.only(top: 10),
                  child: Row(
                    children: <Widget>[
                      Icon(Icons.wifi_off_outlined,
                          size: 15, color: theme.hintColor),
                      const SizedBox(width: 6),
                      Expanded(
                        child: Text(
                          'Live stream offline — pull down to refresh frames '
                          'from the backend.',
                          style: theme.textTheme.bodySmall
                              ?.copyWith(color: theme.hintColor),
                        ),
                      ),
                    ],
                  ),
                ),
            ],
          ),
        ),
        Expanded(
          child: RefreshIndicator(
            onRefresh: () => controller.refreshFrames(
              canId: _activeIdFilter,
              direction: _activeDirection,
            ),
            child: frames.isEmpty
                ? ListView(
                    children: <Widget>[
                      EmptyState(
                        icon: Icons.receipt_long_outlined,
                        title: _paused ? 'List paused' : 'No frames',
                        message: _paused
                            ? 'The list is paused. Resume to follow live '
                                'traffic again.'
                            : 'No frames match the current filters, or the bus '
                                'is idle. Start the simulation and check the '
                                'filters.',
                      ),
                    ],
                  )
                : ListView.builder(
                    padding: const EdgeInsets.fromLTRB(8, 4, 8, 16),
                    itemCount: frames.length,
                    itemBuilder: (context, index) => FrameTile(
                      frame: frames[index],
                      onTap: () => Navigator.of(context).pushNamed(
                        '/frame-details',
                        arguments: frames[index],
                      ),
                    ),
                  ),
          ),
        ),
      ],
    );
  }
}
