// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:provider/provider.dart';

import '../models/stats.dart';
import '../services/api_client.dart';
import '../state/app_controller.dart';
import '../theme.dart';
import '../widgets/empty_state.dart';
import '../widgets/frame_tile.dart';
import '../widgets/sparkline.dart';
import '../widgets/stat_card.dart';
import '../widgets/status_chip.dart';

/// Landing tab: backend health, simulation control, KPI cards, fps sparkline
/// and the most recent frames.
class DashboardScreen extends StatelessWidget {
  /// Creates the dashboard.
  const DashboardScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<AppController>();
    final stats = controller.statistics;
    final historyFps = <double>[
      for (final sample in stats.history) sample.fps,
    ];

    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
      children: <Widget>[
        const _ConnectionCard(),
        const SizedBox(height: 12),
        const _SimulationCard(),
        const SizedBox(height: 12),
        GridView.count(
          crossAxisCount: 2,
          shrinkWrap: true,
          physics: const NeverScrollableScrollPhysics(),
          mainAxisSpacing: 12,
          crossAxisSpacing: 12,
          childAspectRatio: 1.85,
          children: <Widget>[
            StatCard(
              label: 'Frames/s',
              value: NumberFormat('0.0').format(stats.framesPerSecond),
              icon: Icons.speed,
              sublabel: 'current rate',
            ),
            StatCard(
              label: 'Total frames',
              value: NumberFormat('#,##0').format(stats.totalFrames),
              icon: Icons.bar_chart,
            ),
            StatCard(
              label: 'Active ECUs',
              value: stats.activeEcuCount.toString(),
              icon: Icons.memory,
            ),
            StatCard(
              label: 'Bus load',
              value: NumberFormat('0.00').format(stats.busUtilizationPct),
              unit: '%',
              icon: Icons.donut_large,
              sublabel: 'utilization',
            ),
          ],
        ),
        const SizedBox(height: 12),
        _FpsCard(values: historyFps, current: stats.framesPerSecond),
        const SizedBox(height: 12),
        const _RecentFramesCard(),
      ],
    );
  }
}

class _ConnectionCard extends StatelessWidget {
  const _ConnectionCard();

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<AppController>();
    final theme = Theme.of(context);

    if (!controller.serverReachable) {
      final connecting = controller.connectionError == null;
      return Container(
        padding: const EdgeInsets.all(16),
        decoration: CanForgeTheme.panel(context),
        child: Row(
          children: <Widget>[
            connecting
                ? const SizedBox(
                    width: 22,
                    height: 22,
                    child: CircularProgressIndicator(strokeWidth: 2.4),
                  )
                : const Icon(Icons.cloud_off_outlined,
                    color: CanForgeColors.red),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Text(
                    connecting
                        ? 'Connecting to backend…'
                        : 'Backend unreachable',
                    style: theme.textTheme.titleSmall
                        ?.copyWith(fontWeight: FontWeight.w700),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    connecting
                        ? 'Contacting ${controller.baseUrl} — this may take a '
                            'moment.'
                        : controller.connectionError ??
                            'Unknown connection problem.',
                    style: theme.textTheme.bodySmall
                        ?.copyWith(color: theme.hintColor),
                  ),
                ],
              ),
            ),
            if (!connecting)
              TextButton.icon(
                onPressed: controller.refreshAll,
                icon: const Icon(Icons.refresh),
                label: const Text('Retry'),
              ),
          ],
        ),
      );
    }

    final health = controller.health;
    final engineMode =
        health?.engine.mode ?? controller.serverStatus?.engineMode ?? '—';
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: CanForgeTheme.panel(context),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Icon(
                Icons.verified_outlined,
                size: 18,
                color: theme.colorScheme.primary,
              ),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  'Backend online',
                  style: theme.textTheme.titleSmall
                      ?.copyWith(fontWeight: FontWeight.w700),
                ),
              ),
              const ConnectionChip(),
            ],
          ),
          const SizedBox(height: 10),
          Wrap(
            spacing: 8,
            runSpacing: 6,
            children: <Widget>[
              StatusChip(
                label: 'v${health?.version ?? '—'}',
                tone: StatusTone.neutral,
                dense: true,
              ),
              StatusChip(
                label: 'engine: $engineMode',
                tone: StatusTone.info,
                dense: true,
              ),
              if (controller.simulationActive)
                const StatusChip(
                  label: 'SIMULATION RUNNING',
                  tone: StatusTone.positive,
                  dense: true,
                )
              else
                const StatusChip(
                  label: 'SIMULATION IDLE',
                  tone: StatusTone.neutral,
                  dense: true,
                ),
              StatusChip(
                label: 'uptime ${formatUptime(controller.statistics.uptimeS)}',
                tone: StatusTone.neutral,
                dense: true,
              ),
            ],
          ),
          const SizedBox(height: 6),
          Text(
            'Backend: ${controller.baseUrl} — change it in Settings.',
            style: theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
          ),
        ],
      ),
    );
  }
}

class _SimulationCard extends StatelessWidget {
  const _SimulationCard();

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<AppController>();
    final theme = Theme.of(context);
    final active = controller.simulationActive;
    final summary = controller.lastSummary;
    final session = controller.sessionId;

    return Container(
      padding: const EdgeInsets.all(16),
      decoration: CanForgeTheme.panel(context),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Icon(
                Icons.science_outlined,
                size: 18,
                color: theme.colorScheme.secondary,
              ),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  'Simulation — demo_vehicle preset',
                  style: theme.textTheme.titleSmall
                      ?.copyWith(fontWeight: FontWeight.w700),
                ),
              ),
              if (controller.simulationBusy)
                const SizedBox(
                  width: 16,
                  height: 16,
                  child: CircularProgressIndicator(strokeWidth: 2.2),
                ),
            ],
          ),
          const SizedBox(height: 6),
          Text(
            active
                ? 'The virtual bus is generating synthetic CAN traffic from four '
                    'demo ECUs.'
                : 'Stopped. Start the simulation to generate synthetic CAN '
                    'traffic on sim_bus_1.',
            style: theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
          ),
          if (session != null && session.isNotEmpty) ...<Widget>[
            const SizedBox(height: 6),
            Text(
              'Session ${session.substring(0, session.length > 8 ? 8 : session.length)}…',
              style: theme.textTheme.bodySmall?.copyWith(
                color: theme.hintColor,
                fontFeatures: const <FontFeature>[FontFeature.tabularFigures()],
              ),
            ),
          ],
          if (summary != null) ...<Widget>[
            const SizedBox(height: 6),
            Text(
              'Last session: ${NumberFormat('#,##0').format(summary.totalFrames)} '
              'frames · ${summary.avgFramesPerSecond.toStringAsFixed(1)} fps '
              'average · ${summary.durationS.toStringAsFixed(1)} s',
              style:
                  theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
            ),
          ],
          const SizedBox(height: 12),
          Row(
            children: <Widget>[
              Expanded(
                child: active
                    ? FilledButton.icon(
                        onPressed: controller.simulationBusy
                            ? null
                            : () => _stopSimulation(context, controller),
                        icon: const Icon(Icons.stop_circle_outlined),
                        label: const Text('Stop simulation'),
                      )
                    : FilledButton.icon(
                        onPressed: controller.simulationBusy
                            ? null
                            : () => _startSimulation(context, controller),
                        icon: const Icon(Icons.play_circle_fill),
                        label: const Text('Start simulation'),
                      ),
              ),
              const SizedBox(width: 10),
              OutlinedButton(
                onPressed: controller.refreshAll,
                child: const Icon(Icons.refresh, size: 18),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Future<void> _startSimulation(
    BuildContext context,
    AppController controller,
  ) async {
    final messenger = ScaffoldMessenger.of(context);
    try {
      final result = await controller.startSimulation();
      messenger.showSnackBar(
        SnackBar(
          content: Text(
            'Simulation started — engine ${result.engineMode}, session '
            '${result.sessionId.substring(0, 8)}…',
          ),
        ),
      );
    } on ApiException catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(error.message)));
    }
  }

  Future<void> _stopSimulation(
    BuildContext context,
    AppController controller,
  ) async {
    final messenger = ScaffoldMessenger.of(context);
    try {
      final result = await controller.stopSimulation();
      messenger.showSnackBar(
        SnackBar(
          content: Text(
            'Simulation stopped — ${NumberFormat('#,##0').format(result.summary.totalFrames)} frames in '
            '${result.summary.durationS.toStringAsFixed(1)} s.',
          ),
        ),
      );
    } on ApiException catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(error.message)));
    }
  }
}

class _FpsCard extends StatelessWidget {
  const _FpsCard({required this.values, required this.current});

  final List<double> values;
  final double current;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final recent =
        values.length > 120 ? values.sublist(values.length - 120) : values;
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: CanForgeTheme.panel(context),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Expanded(
                child: Text(
                  'Frames per second',
                  style: theme.textTheme.titleSmall
                      ?.copyWith(fontWeight: FontWeight.w700),
                ),
              ),
              Text(
                NumberFormat('0.0').format(current),
                style: CanForgeTheme.mono(
                  fontSize: 16,
                  color: theme.colorScheme.primary,
                  fontWeight: FontWeight.w700,
                ),
              ),
              const SizedBox(width: 4),
              Text(
                'fps',
                style:
                    theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
              ),
            ],
          ),
          const SizedBox(height: 10),
          if (recent.length < 2)
            Text(
              'Collecting samples — the statistics history fills at one sample '
              'per second.',
              style:
                  theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
            )
          else ...<Widget>[
            Sparkline(data: recent, height: 64),
            const SizedBox(height: 6),
            Row(
              children: <Widget>[
                Text(
                  'last ${recent.length} s',
                  style: theme.textTheme.bodySmall
                      ?.copyWith(color: theme.hintColor),
                ),
                const Spacer(),
                Text(
                  'min ${_format(recent.reduce((a, b) => a < b ? a : b))} · '
                  'max ${_format(recent.reduce((a, b) => a > b ? a : b))}',
                  style: theme.textTheme.bodySmall
                      ?.copyWith(color: theme.hintColor),
                ),
              ],
            ),
          ],
        ],
      ),
    );
  }

  String _format(double value) =>
      value >= 100 ? value.round().toString() : value.toStringAsFixed(1);
}

class _RecentFramesCard extends StatelessWidget {
  const _RecentFramesCard();

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<AppController>();
    final theme = Theme.of(context);
    final frames = controller.frames.take(6).toList(growable: false);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 10),
      decoration: CanForgeTheme.panel(context),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Padding(
            padding: const EdgeInsets.fromLTRB(10, 0, 10, 2),
            child: Row(
              children: <Widget>[
                Expanded(
                  child: Text(
                    'Recent frames',
                    style: theme.textTheme.titleSmall
                        ?.copyWith(fontWeight: FontWeight.w700),
                  ),
                ),
                Text(
                  '${controller.frames.length} buffered',
                  style: theme.textTheme.bodySmall
                      ?.copyWith(color: theme.hintColor),
                ),
              ],
            ),
          ),
          if (frames.isEmpty)
            const Padding(
              padding: EdgeInsets.all(12),
              child: EmptyState(
                icon: Icons.inbox_outlined,
                title: 'No frames yet',
                message: 'Start the simulation to generate CAN traffic.',
                compact: true,
              ),
            )
          else
            for (final frame in frames)
              FrameTile(
                frame: frame,
                onTap: () => Navigator.of(context)
                    .pushNamed('/frame-details', arguments: frame),
              ),
          Padding(
            padding: const EdgeInsets.fromLTRB(10, 8, 10, 0),
            child: Text(
              'Tap a frame for full details and decoded signals.',
              style:
                  theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
            ),
          ),
        ],
      ),
    );
  }
}
