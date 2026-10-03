// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'package:flutter/material.dart';

import '../theme.dart';

/// Classic hex dump view: offset column, hex bytes and an ASCII column.
class HexView extends StatelessWidget {
  /// Creates a hex view for [data].
  const HexView({
    super.key,
    required this.data,
    this.bytesPerRow = 8,
    this.showAscii = true,
    this.label,
  });

  /// Payload bytes to render.
  final List<int> data;

  /// Bytes per row (CAN payloads fit in one row of 8).
  final int bytesPerRow;

  /// Whether to show the ASCII column.
  final bool showAscii;

  /// Optional heading above the dump.
  final String? label;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final rows = (data.length / bytesPerRow).ceil();
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(14),
      decoration: CanForgeTheme.panel(context),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          if (label != null) ...<Widget>[
            Text(
              label!,
              style:
                  theme.textTheme.labelMedium?.copyWith(color: theme.hintColor),
            ),
            const SizedBox(height: 8),
          ],
          if (data.isEmpty)
            Text(
              'No payload bytes (DLC 0).',
              style:
                  theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
            )
          else
            for (var row = 0; row < rows; row++)
              Padding(
                padding: EdgeInsets.only(bottom: row == rows - 1 ? 0 : 4),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    SizedBox(
                      width: 26,
                      child: Text(
                        (row * bytesPerRow)
                            .toRadixString(16)
                            .padLeft(2, '0')
                            .toUpperCase(),
                        style: CanForgeTheme.mono(
                          fontSize: 11,
                          color: theme.hintColor,
                        ),
                      ),
                    ),
                    for (var i = row * bytesPerRow;
                        i < (row + 1) * bytesPerRow;
                        i++)
                      Padding(
                        padding: const EdgeInsets.only(right: 8),
                        child: Text(
                          i < data.length
                              ? data[i]
                                  .toRadixString(16)
                                  .toUpperCase()
                                  .padLeft(2, '0')
                              : '  ',
                          style: CanForgeTheme.mono(
                            fontSize: 13,
                            color: i >= data.length || data[i] == 0
                                ? theme.hintColor
                                : theme.colorScheme.onSurface,
                          ),
                        ),
                      ),
                    if (showAscii) ...<Widget>[
                      const SizedBox(width: 10),
                      Text(
                        _asciiRow(row),
                        style: CanForgeTheme.mono(
                          fontSize: 12,
                          color: theme.hintColor,
                        ),
                      ),
                    ],
                  ],
                ),
              ),
        ],
      ),
    );
  }

  String _asciiRow(int row) {
    final buffer = StringBuffer();
    for (var i = row * bytesPerRow;
        i < (row + 1) * bytesPerRow && i < data.length;
        i++) {
      final byte = data[i];
      buffer.write(byte >= 32 && byte <= 126 ? String.fromCharCode(byte) : '.');
    }
    return buffer.toString();
  }
}
