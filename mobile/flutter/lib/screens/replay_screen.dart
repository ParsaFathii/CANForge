// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:provider/provider.dart';

import '../models/replay.dart';
import '../services/api_client.dart';
import '../state/app_controller.dart';
import '../theme.dart';
import '../widgets/empty_state.dart';
import '../widgets/frame_tile.dart';
import '../widgets/status_chip.dart';

/// Replay control: source picker (sample log / recorded session), speed
/// slider 0.1×–10×, start/pause/resume/stop buttons and a preview of the
/// frames replayed onto the virtual bus.
class ReplayScreen extends StatefulWidget {
  /// Creates the replay screen.
  const ReplayScreen({super.key});

  @override
  State<ReplayScreen> createState() => _ReplayScreenState();
}

class _ReplayScreenState extends State<ReplayScreen> {
  String _source = 'sample';
  double _speed = 1.0;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    context.read<AppController>().loadSessions();
  }

  Future<void> _start(BuildContext context, AppController controller) async {
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _busy = true);
    try {
      final result = await controller.startReplay(
        source: _source,
        speed: _speed,
      );
      messenger.showSnackBar(
        SnackBar(
          content: Text(
            'Replay started — ${NumberFormat('#,##0').format(result.frameCount)} '
            'frames at ×${result.speed.toStringAsFixed(1)}.',
          ),
        ),
      );
    } on ApiException catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(error.message)));
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  Future<void> _control(
    BuildContext context,
    AppController controller,
    String action,
  ) async {
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _busy = true);
    try {
      await controller.replayControl(
        action: action,
        speed: action == 'resume' ? _speed : null,
      );
    } on ApiException catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(error.message)));
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<AppController>();
    final theme = Theme.of(context);
    final state = controller.replayState;
    final sessions = controller.sessions;

    return Scaffold(
      appBar: AppBar(title: const Text('Replay control')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: <Widget>[
          // -- Source -----------------------------------------------------
          Container(
            padding: const EdgeInsets.all(16),
            decoration: CanForgeTheme.panel(context),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(
                  'Source',
                  style: theme.textTheme.titleSmall
                      ?.copyWith(fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 10),
                SegmentedButton<String>(
                  segments: const <ButtonSegment<String>>[
                    ButtonSegment<String>(
                      value: 'sample',
                      label: Text('Sample log'),
                      icon: Icon(Icons.library_books_outlined),
                    ),
                    ButtonSegment<String>(
                      value: 'session',
                      label: Text('Session'),
                      icon: Icon(Icons.history),
                    ),
                  ],
                  selected: <String>{_source},
                  onSelectionChanged: (selection) =>
                      setState(() => _source = selection.first),
                ),
                if (_source == 'session') ...<Widget>[
                  const SizedBox(height: 12),
                  Text(
                    'The backend replays the latest recorded session. '
                    'Recorded sessions:',
                    style: theme.textTheme.bodySmall
                        ?.copyWith(color: theme.hintColor),
                  ),
                  const SizedBox(height: 6),
                  if (sessions.isEmpty)
                    Text(
                      'No recorded sessions yet — run a simulation first.',
                      style: theme.textTheme.bodySmall
                          ?.copyWith(color: theme.hintColor),
                    )
                  else
                    for (final session in sessions.take(5))
                      Padding(
                        padding: const EdgeInsets.symmetric(vertical: 2),
                        child: Text(
                          '${session.sessionId.substring(0, 8)}… · '
                          '${NumberFormat('#,##0').format(session.totalFrames)} '
                          'frames · ${session.durationS.toStringAsFixed(0)} s',
                          style: theme.textTheme.bodySmall?.copyWith(
                            color: theme.hintColor,
                            fontFeatures: const <FontFeature>[
                              FontFeature.tabularFigures(),
                            ],
                          ),
                        ),
                      ),
                ],
              ],
            ),
          ),
          const SizedBox(height: 12),
          // -- Speed ------------------------------------------------------
          Container(
            padding: const EdgeInsets.all(16),
            decoration: CanForgeTheme.panel(context),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Row(
                  children: <Widget>[
                    Expanded(
                      child: Text(
                        'Speed',
                        style: theme.textTheme.titleSmall
                            ?.copyWith(fontWeight: FontWeight.w700),
                      ),
                    ),
                    Text(
                      '×${_speed.toStringAsFixed(1)}',
                      style: CanForgeTheme.mono(
                        fontSize: 16,
                        color: theme.colorScheme.primary,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ],
                ),
                Slider(
                  value: _speed,
                  min: 0.1,
                  max: 10,
                  divisions: 99,
                  label: '×${_speed.toStringAsFixed(1)}',
                  onChanged: (value) =>
                      setState(() => _speed = (value * 10).round() / 10),
                ),
                Text(
                  '0.1× to 10× real time. Applied when the replay starts and '
                  'on resume.',
                  style: theme.textTheme.bodySmall
                      ?.copyWith(color: theme.hintColor),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          // -- Controls ---------------------------------------------------
          Container(
            padding: const EdgeInsets.all(16),
            decoration: CanForgeTheme.panel(context),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Row(
                  children: <Widget>[
                    Expanded(
                      child: Text(
                        'Replay state',
                        style: theme.textTheme.titleSmall
                            ?.copyWith(fontWeight: FontWeight.w700),
                      ),
                    ),
                    StatusChip(
                      label: state.name.toUpperCase(),
                      tone: state == ReplayState.running
                          ? StatusTone.positive
                          : (state == ReplayState.paused
                              ? StatusTone.warning
                              : StatusTone.neutral),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                if (_busy)
                  const Padding(
                    padding: EdgeInsets.only(bottom: 10),
                    child: LinearProgressIndicator(minHeight: 3),
                  ),
                _controls(context, controller, state),
                if (controller.replayFrameCount != null &&
                    state != ReplayState.stopped)
                  Padding(
                    padding: const EdgeInsets.only(top: 10),
                    child: Text(
                      'Replaying ${NumberFormat('#,##0').format(controller.replayFrameCount)} frames at '
                      '×${controller.replaySpeed.toStringAsFixed(1)}.',
                      style: theme.textTheme.bodySmall
                          ?.copyWith(color: theme.hintColor),
                    ),
                  ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          // -- Preview ----------------------------------------------------
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 10),
            decoration: CanForgeTheme.panel(context),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 10),
                  child: Row(
                    children: <Widget>[
                      Expanded(
                        child: Text(
                          'Replayed frame preview',
                          style: theme.textTheme.titleSmall
                              ?.copyWith(fontWeight: FontWeight.w700),
                        ),
                      ),
                      const ConnectionChip(),
                    ],
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.fromLTRB(10, 4, 10, 6),
                  child: Text(
                    'Replayed frames are re-transmitted on the virtual bus — '
                    'they appear below and in the CAN monitor.',
                    style: theme.textTheme.bodySmall
                        ?.copyWith(color: theme.hintColor),
                  ),
                ),
                if (controller.frames.isEmpty)
                  const Padding(
                    padding: EdgeInsets.all(10),
                    child: EmptyState(
                      icon: Icons.replay_outlined,
                      title: 'Waiting for frames',
                      message: 'No bus traffic yet — start a replay or the '
                          'simulation.',
                      compact: true,
                    ),
                  )
                else
                  for (final frame in controller.frames.take(5))
                    FrameTile(
                      frame: frame,
                      onTap: () => Navigator.of(context)
                          .pushNamed('/frame-details', arguments: frame),
                    ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _controls(
    BuildContext context,
    AppController controller,
    ReplayState state,
  ) {
    if (state == ReplayState.stopped) {
      return Row(
        children: <Widget>[
          Expanded(
            child: FilledButton.icon(
              onPressed: _busy ? null : () => _start(context, controller),
              icon: const Icon(Icons.play_arrow),
              label: const Text('Start replay'),
            ),
          ),
        ],
      );
    }
    return Row(
      children: <Widget>[
        Expanded(
          child: FilledButton.tonal(
            onPressed: _busy
                ? null
                : () => _control(
                      context,
                      controller,
                      state == ReplayState.running ? 'pause' : 'resume',
                    ),
            child: state == ReplayState.running
                ? const Row(
                    mainAxisSize: MainAxisSize.min,
                    children: <Widget>[
                      Icon(Icons.pause),
                      SizedBox(width: 8),
                      Text('Pause'),
                    ],
                  )
                : const Row(
                    mainAxisSize: MainAxisSize.min,
                    children: <Widget>[
                      Icon(Icons.play_arrow),
                      SizedBox(width: 8),
                      Text('Resume'),
                    ],
                  ),
          ),
        ),
        const SizedBox(width: 10),
        Expanded(
          child: OutlinedButton.icon(
            onPressed:
                _busy ? null : () => _control(context, controller, 'stop'),
            icon: const Icon(Icons.stop),
            label: const Text('Stop'),
          ),
        ),
      ],
    );
  }
}
