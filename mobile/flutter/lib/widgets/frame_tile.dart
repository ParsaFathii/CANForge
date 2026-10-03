// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../models/frame.dart';
import '../theme.dart';

/// One row in a live CAN frame list: direction badge, CAN id, payload hex,
/// DLC and timestamp.
class FrameTile extends StatelessWidget {
  /// Creates a frame row.
  const FrameTile({
    super.key,
    required this.frame,
    this.onTap,
    this.showTimestamp = true,
  });

  /// Frame to render.
  final CanFrame frame;

  /// Called when the row is tapped (opens frame details).
  final VoidCallback? onTap;

  /// Whether to show the timestamp column.
  final bool showTimestamp;

  static final DateFormat _timeFormat = DateFormat('HH:mm:ss.SSS');

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isTx = frame.isTx;
    final badgeColor = isTx ? theme.colorScheme.primary : CanForgeColors.amber;
    final time =
        DateTime.fromMillisecondsSinceEpoch((frame.timestamp * 1000).round());
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(10),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: <Widget>[
            Container(
              margin: const EdgeInsets.only(top: 2),
              padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
              decoration: BoxDecoration(
                color: CanForgeTheme.soften(badgeColor, 0.16),
                borderRadius: BorderRadius.circular(6),
              ),
              child: Text(
                isTx ? 'TX' : 'RX',
                style: CanForgeTheme.mono(
                  fontSize: 10,
                  color: badgeColor,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Row(
                    children: <Widget>[
                      Text(
                        frame.canIdHex,
                        style: CanForgeTheme.mono(
                          fontSize: 13,
                          color: theme.colorScheme.onSurface,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      const SizedBox(width: 6),
                      if (frame.extended)
                        _tag(context, 'EXT', theme.colorScheme.secondary),
                      if (frame.rtr) ...<Widget>[
                        const SizedBox(width: 4),
                        _tag(context, 'RTR', CanForgeColors.amber),
                      ],
                      if (frame.error) ...<Widget>[
                        const SizedBox(width: 4),
                        _tag(context, 'ERR', CanForgeColors.red),
                      ],
                      const Spacer(),
                      Text(
                        'DLC ${frame.dlc}',
                        style: theme.textTheme.bodySmall
                            ?.copyWith(color: theme.hintColor),
                      ),
                    ],
                  ),
                  const SizedBox(height: 3),
                  Text(
                    frame.dataHex.isEmpty ? '-' : frame.dataHex,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: CanForgeTheme.mono(
                      fontSize: 12,
                      color: theme.hintColor,
                    ),
                  ),
                ],
              ),
            ),
            if (showTimestamp) ...<Widget>[
              const SizedBox(width: 10),
              Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: <Widget>[
                  Text(
                    _timeFormat.format(time),
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: theme.hintColor,
                      fontFeatures: const <FontFeature>[
                        FontFeature.tabularFigures(),
                      ],
                    ),
                  ),
                  Text(
                    'CH ${frame.channel}',
                    style: theme.textTheme.bodySmall
                        ?.copyWith(color: theme.hintColor),
                  ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _tag(BuildContext context, String label, Color color) {
    final theme = Theme.of(context);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 1),
      decoration: BoxDecoration(
        border: Border.all(color: CanForgeTheme.soften(color, 0.55)),
        borderRadius: BorderRadius.circular(5),
      ),
      child: Text(
        label,
        style: theme.textTheme.labelSmall?.copyWith(
          color: color,
          fontWeight: FontWeight.w700,
        ),
      ),
    );
  }
}
