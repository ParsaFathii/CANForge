// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../theme.dart';

/// Minimal line chart (CustomPainter) used for fps histories and live signal
/// values. Renders a translucent area fill, the line and a dot on the most
/// recent value.
class Sparkline extends StatelessWidget {
  /// Creates a sparkline for [data].
  const Sparkline({
    super.key,
    required this.data,
    this.color,
    this.height = 40,
    this.lineWidth = 1.6,
    this.fill = true,
  });

  /// Y values, oldest first. Fewer than two points render a flat baseline.
  final List<double> data;

  /// Line color (defaults to the theme primary).
  final Color? color;

  /// Widget height; width fills the parent.
  final double height;

  /// Stroke width of the line.
  final double lineWidth;

  /// Whether to draw the translucent area below the line.
  final bool fill;

  @override
  Widget build(BuildContext context) {
    final lineColor = color ?? Theme.of(context).colorScheme.primary;
    return SizedBox(
      height: height,
      width: double.infinity,
      child: CustomPaint(
        painter: _SparklinePainter(
          data: data,
          color: lineColor,
          lineWidth: lineWidth,
          fill: fill,
        ),
      ),
    );
  }
}

class _SparklinePainter extends CustomPainter {
  _SparklinePainter({
    required this.data,
    required this.color,
    required this.lineWidth,
    required this.fill,
  });

  final List<double> data;
  final Color color;
  final double lineWidth;
  final bool fill;

  @override
  void paint(Canvas canvas, Size size) {
    final linePaint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = lineWidth
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round
      ..isAntiAlias = true;

    if (data.length < 2) {
      final baseline = Paint()
        ..color = CanForgeTheme.soften(color, 0.25)
        ..strokeWidth = 1;
      canvas.drawLine(
        Offset(0, size.height - 1),
        Offset(size.width, size.height - 1),
        baseline,
      );
      return;
    }

    var min = data.reduce(math.min);
    var max = data.reduce(math.max);
    if ((max - min).abs() < 1e-9) {
      min -= 1;
      max += 1;
    }
    final innerHeight = size.height - 3;
    final points = <Offset>[
      for (var i = 0; i < data.length; i++)
        Offset(
          i / (data.length - 1) * size.width,
          size.height - 1.5 - (data[i] - min) / (max - min) * innerHeight,
        ),
    ];

    final path = Path()..moveTo(points.first.dx, points.first.dy);
    for (final point in points.skip(1)) {
      path.lineTo(point.dx, point.dy);
    }
    canvas.drawPath(path, linePaint);

    if (fill) {
      final fillPath = Path.from(path)
        ..lineTo(points.last.dx, size.height)
        ..lineTo(points.first.dx, size.height)
        ..close();
      canvas.drawPath(
        fillPath,
        Paint()..color = CanForgeTheme.soften(color, 0.15),
      );
    }

    // Highlight the most recent value.
    canvas.drawCircle(
      points.last,
      lineWidth + 0.8,
      linePaint..style = PaintingStyle.fill,
    );
  }

  @override
  bool shouldRepaint(covariant _SparklinePainter oldDelegate) =>
      !identical(oldDelegate.data, data) ||
      oldDelegate.color != color ||
      oldDelegate.lineWidth != lineWidth ||
      oldDelegate.fill != fill;
}
