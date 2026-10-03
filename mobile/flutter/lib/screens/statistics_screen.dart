// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:intl/intl.dart' show NumberFormat;
import 'package:provider/provider.dart';

import '../models/stats.dart';
import '../services/api_client.dart';
import '../state/app_controller.dart';
import '../theme.dart';
import '../widgets/stat_card.dart';

/// Compact number formatter shared by the KPI cards and the chart labels.
final NumberFormat _compact = NumberFormat.compact();

/// Statistics tab: fps / bytes-per-second history chart (CustomPainter), KPI
/// cards, per-CAN-id frame counts and a session log export.
class StatisticsScreen extends StatefulWidget {
  /// Creates the statistics screen.
  const StatisticsScreen({super.key});

  @override
  State<StatisticsScreen> createState() => _StatisticsScreenState();
}

class _StatisticsScreenState extends State<StatisticsScreen> {
  int _metric = 0; // 0 = frames/s, 1 = bytes/s
  String _exportFormat = 'json';
  bool _exporting = false;

  Future<void> _export(AppController controller) async {
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _exporting = true);
    try {
      final export = await controller.exportLogs(
          format: _exportFormat, session: 'current');
      if (!mounted) {
        return;
      }
      await showDialog<void>(
        context: context,
        builder: (dialogContext) => AlertDialog(
          title: Text(export.filename),
          content: SizedBox(
            width: 480,
            child: SingleChildScrollView(
              child: SelectableText(
                export.content.isEmpty ? '(empty export)' : export.content,
                style: CanForgeTheme.mono(
                  fontSize: 11,
                  color: Theme.of(dialogContext).colorScheme.onSurface,
                ),
              ),
            ),
          ),
          actions: <Widget>[
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(),
              child: const Text('Close'),
            ),
          ],
        ),
      );
    } on ApiException catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(error.message)));
    } finally {
      if (mounted) {
        setState(() => _exporting = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<AppController>();
    final stats = controller.statistics;
    final entries = stats.perIdCounts.entries.toList()
      ..sort((a, b) => b.value.compareTo(a.value));
    final maxCount = entries.isEmpty ? 0 : entries.first.value;

    return RefreshIndicator(
      onRefresh: controller.refreshStatistics,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
        children: <Widget>[
          SegmentedButton<int>(
            segments: const <ButtonSegment<int>>[
              ButtonSegment<int>(value: 0, label: Text('Frames / second')),
              ButtonSegment<int>(value: 1, label: Text('Bytes / second')),
            ],
            selected: <int>{_metric},
            onSelectionChanged: (selection) =>
                setState(() => _metric = selection.first),
            style: const ButtonStyle(visualDensity: VisualDensity.compact),
          ),
          const SizedBox(height: 12),
          _HistoryPanel(samples: stats.history, metric: _metric),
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
                label: 'Total frames',
                value: NumberFormat('#,##0').format(stats.totalFrames),
                icon: Icons.bar_chart,
              ),
              StatCard(
                label: 'Error frames',
                value: NumberFormat('#,##0').format(stats.errorFrames),
                icon: Icons.error_outline,
                accent: stats.errorFrames > 0 ? CanForgeColors.red : null,
              ),
              StatCard(
                label: 'Active ECUs',
                value: stats.activeEcuCount.toString(),
                icon: Icons.memory,
              ),
              StatCard(
                label: 'Bus utilization',
                value: NumberFormat('0.00').format(stats.busUtilizationPct),
                unit: '%',
                icon: Icons.donut_large,
              ),
              StatCard(
                label: 'Throughput',
                value: _compact.format(stats.bytesPerSecond),
                unit: 'B/s',
                icon: Icons.swap_vert,
              ),
              StatCard(
                label: 'Uptime',
                value: formatUptime(stats.uptimeS),
                icon: Icons.schedule,
              ),
            ],
          ),
          const SizedBox(height: 12),
          _PerIdPanel(entries: entries, maxCount: maxCount),
          const SizedBox(height: 12),
          _ExportPanel(
            format: _exportFormat,
            exporting: _exporting,
            onFormatChanged: (format) => setState(() => _exportFormat = format),
            onExport: () => _export(controller),
          ),
        ],
      ),
    );
  }
}

class _HistoryPanel extends StatelessWidget {
  const _HistoryPanel({required this.samples, required this.metric});

  final List<HistorySample> samples;
  final int metric;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final values = <double>[
      for (final sample in samples)
        metric == 0 ? sample.fps : sample.bytesPerSecond,
    ];
    return Container(
      padding: const EdgeInsets.fromLTRB(12, 16, 12, 10),
      decoration: CanForgeTheme.panel(context),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Expanded(
                child: Text(
                  metric == 0 ? 'Frame rate history' : 'Throughput history',
                  style: theme.textTheme.titleSmall
                      ?.copyWith(fontWeight: FontWeight.w700),
                ),
              ),
              Text(
                samples.isEmpty
                    ? 'no samples yet'
                    : 'last ${NumberFormat('#,##0').format(
                        (samples.last.t - samples.first.t).round(),
                      )} s',
                style:
                    theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
              ),
            ],
          ),
          const SizedBox(height: 8),
          SizedBox(
            height: 190,
            width: double.infinity,
            child: values.length < 2
                ? Center(
                    child: Text(
                      'Collecting samples — one point per second, up to ten '
                      'minutes of history.',
                      textAlign: TextAlign.center,
                      style: theme.textTheme.bodySmall
                          ?.copyWith(color: theme.hintColor),
                    ),
                  )
                : CustomPaint(
                    size: Size.infinite,
                    painter: _HistoryChartPainter(
                      values: values,
                      color: metric == 0
                          ? CanForgeColors.emerald
                          : CanForgeColors.teal,
                      formatValue: metric == 0
                          ? (value) => value.round().toString()
                          : (value) => _compact.format(value),
                    ),
                  ),
          ),
        ],
      ),
    );
  }
}

class _PerIdPanel extends StatelessWidget {
  const _PerIdPanel({required this.entries, required this.maxCount});

  final List<MapEntry<String, int>> entries;
  final int maxCount;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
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
                  'Frames per CAN ID',
                  style: theme.textTheme.titleSmall
                      ?.copyWith(fontWeight: FontWeight.w700),
                ),
              ),
              Text(
                '${entries.length} ids',
                style:
                    theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
              ),
            ],
          ),
          if (entries.isEmpty)
            Padding(
              padding: const EdgeInsets.only(top: 12),
              child: Text(
                'No per-ID statistics available yet — start the simulation.',
                style:
                    theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
              ),
            )
          else
            for (final entry in entries)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 6),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Row(
                      children: <Widget>[
                        Text(
                          entry.key,
                          style: CanForgeTheme.mono(
                            fontSize: 13,
                            color: theme.colorScheme.onSurface,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                        const Spacer(),
                        Text(
                          NumberFormat('#,##0').format(entry.value),
                          style: theme.textTheme.bodySmall?.copyWith(
                            fontFeatures: const <FontFeature>[
                              FontFeature.tabularFigures(),
                            ],
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 4),
                    ClipRRect(
                      borderRadius: BorderRadius.circular(8),
                      child: LinearProgressIndicator(
                        value: maxCount == 0 ? 0 : entry.value / maxCount,
                        minHeight: 5,
                        backgroundColor: theme.dividerColor,
                        valueColor: AlwaysStoppedAnimation<Color>(
                          theme.colorScheme.primary,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
        ],
      ),
    );
  }
}

class _ExportPanel extends StatelessWidget {
  const _ExportPanel({
    required this.format,
    required this.exporting,
    required this.onFormatChanged,
    required this.onExport,
  });

  final String format;
  final bool exporting;
  final ValueChanged<String> onFormatChanged;
  final VoidCallback onExport;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: CanForgeTheme.panel(context),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Text(
            'Session log export',
            style: theme.textTheme.titleSmall
                ?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 4),
          Text(
            'Exports the current backend buffer as JSON, CSV or plain text '
            '(GET /api/v1/logs/export).',
            style: theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
          ),
          const SizedBox(height: 12),
          Row(
            children: <Widget>[
              SegmentedButton<String>(
                segments: const <ButtonSegment<String>>[
                  ButtonSegment<String>(value: 'json', label: Text('JSON')),
                  ButtonSegment<String>(value: 'csv', label: Text('CSV')),
                  ButtonSegment<String>(value: 'txt', label: Text('TXT')),
                ],
                selected: <String>{format},
                onSelectionChanged: (selection) =>
                    onFormatChanged(selection.first),
                style: const ButtonStyle(visualDensity: VisualDensity.compact),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: OutlinedButton.icon(
                  onPressed: exporting ? null : onExport,
                  icon: exporting
                      ? const SizedBox(
                          width: 16,
                          height: 16,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.file_download_outlined),
                  label: const Text('Export'),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _HistoryChartPainter extends CustomPainter {
  _HistoryChartPainter({
    required this.values,
    required this.color,
    required this.formatValue,
  });

  final List<double> values;
  final Color color;
  final String Function(double) formatValue;

  @override
  void paint(Canvas canvas, Size size) {
    const leftGutter = 46.0;
    const rightPad = 10.0;
    const topPad = 6.0;
    const bottomPad = 20.0;
    final plot = Rect.fromLTRB(
      leftGutter,
      topPad,
      size.width - rightPad,
      size.height - bottomPad,
    );

    var min = values.reduce(math.min);
    var max = values.reduce(math.max);
    if ((max - min).abs() < 1e-9) {
      min -= 1;
      max += 1;
    }

    final dimColor = CanForgeTheme.soften(color, 0.55);
    final gridPaint = Paint()
      ..color = CanForgeTheme.soften(color, 0.18)
      ..strokeWidth = 1;

    // Grid lines + Y labels (max / mid / min).
    for (var i = 0; i <= 2; i++) {
      final y = plot.top + (plot.height / 2) * i;
      canvas.drawLine(Offset(plot.left, y), Offset(plot.right, y), gridPaint);
      final value = max - (max - min) / 2 * i;
      _drawText(
        canvas,
        formatValue(value),
        Offset(0, y - 6),
        width: leftGutter - 6,
        alignRight: true,
        color: dimColor,
      );
    }

    // X labels.
    _drawText(
      canvas,
      '-${values.length - 1} s',
      Offset(plot.left, plot.bottom + 6),
      color: dimColor,
    );
    _drawText(
      canvas,
      'now',
      Offset(plot.right - 24, plot.bottom + 6),
      color: dimColor,
    );

    // Line + fill.
    final points = <Offset>[
      for (var i = 0; i < values.length; i++)
        Offset(
          plot.left + i / (values.length - 1) * plot.width,
          plot.bottom - (values[i] - min) / (max - min) * plot.height,
        ),
    ];
    final path = Path()..moveTo(points.first.dx, points.first.dy);
    for (final point in points.skip(1)) {
      path.lineTo(point.dx, point.dy);
    }
    final linePaint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2
      ..strokeJoin = StrokeJoin.round
      ..isAntiAlias = true;
    canvas.drawPath(path, linePaint);

    final fillPath = Path.from(path)
      ..lineTo(plot.right, plot.bottom)
      ..lineTo(plot.left, plot.bottom)
      ..close();
    canvas.drawPath(
      fillPath,
      Paint()..color = CanForgeTheme.soften(color, 0.12),
    );

    // Dot on the newest sample.
    canvas.drawCircle(
      points.last,
      3,
      Paint()..color = color,
    );
  }

  void _drawText(
    Canvas canvas,
    String text,
    Offset offset, {
    double width = 40,
    bool alignRight = false,
    Color? color,
  }) {
    final painter = TextPainter(
      text: TextSpan(
        text: text,
        style:
            TextStyle(fontSize: 9.5, color: color ?? const Color(0xFF8CA0BE)),
      ),
      textDirection: TextDirection.ltr,
      maxLines: 1,
    )..layout(maxWidth: width);
    final dx = alignRight ? offset.dx + width - painter.width : offset.dx;
    painter.paint(canvas, Offset(dx, offset.dy));
    painter.dispose();
  }

  @override
  bool shouldRepaint(covariant _HistoryChartPainter oldDelegate) =>
      !identical(oldDelegate.values, values) || oldDelegate.color != color;
}
