// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'dart:async';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../services/ws_service.dart';
import '../state/app_controller.dart';
import '../theme.dart';

/// Visual tone of a [StatusChip].
enum StatusTone { positive, warning, negative, info, neutral }

/// Small pill with a colored dot, used for states like LIVE, RUNNING, ONLINE.
class StatusChip extends StatelessWidget {
  /// Creates a status chip.
  const StatusChip({
    super.key,
    required this.label,
    this.tone = StatusTone.neutral,
    this.tooltip,
    this.dense = false,
  });

  /// Chip text (short, often uppercase).
  final String label;

  /// Color tone.
  final StatusTone tone;

  /// Optional tooltip explaining the state.
  final String? tooltip;

  /// Smaller variant for inline use.
  final bool dense;

  Color get _foreground {
    switch (tone) {
      case StatusTone.positive:
        return CanForgeColors.emerald;
      case StatusTone.warning:
        return CanForgeColors.amber;
      case StatusTone.negative:
        return CanForgeColors.red;
      case StatusTone.info:
        return CanForgeColors.teal;
      case StatusTone.neutral:
        return CanForgeColors.slate;
    }
  }

  @override
  Widget build(BuildContext context) {
    final foreground = _foreground;
    final chip = Container(
      padding: EdgeInsets.symmetric(
        horizontal: dense ? 6 : 9,
        vertical: 3,
      ),
      decoration: BoxDecoration(
        color: CanForgeTheme.soften(foreground, 0.14),
        borderRadius: BorderRadius.circular(999),
        border: Border.all(color: CanForgeTheme.soften(foreground, 0.35)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: <Widget>[
          Container(
            width: 6,
            height: 6,
            decoration:
                BoxDecoration(color: foreground, shape: BoxShape.circle),
          ),
          const SizedBox(width: 6),
          Text(
            label,
            style: TextStyle(
              color: foreground,
              fontSize: dense ? 10 : 11,
              fontWeight: FontWeight.w700,
              letterSpacing: 0.4,
            ),
          ),
        ],
      ),
    );
    if (tooltip == null) {
      return chip;
    }
    return Tooltip(message: tooltip!, child: chip);
  }
}

/// Live connection indicator combining the WebSocket transport state with
/// data freshness: shows LIVE while messages keep arriving (age < 5 s),
/// STALE when the last message is older, plus CONNECTING / OFFLINE states.
class ConnectionChip extends StatefulWidget {
  /// Creates the connection chip.
  const ConnectionChip({super.key});

  @override
  State<ConnectionChip> createState() => _ConnectionChipState();
}

class _ConnectionChipState extends State<ConnectionChip> {
  Timer? _ticker;

  @override
  void initState() {
    super.initState();
    _ticker = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted) {
        setState(() {});
      }
    });
  }

  @override
  void dispose() {
    _ticker?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<AppController>();
    var label = '';
    var tooltip = '';
    var tone = StatusTone.neutral;
    switch (controller.wsState) {
      case WsConnectionState.live:
        final last = controller.lastWsMessageAt;
        final stale =
            last == null || DateTime.now().difference(last).inSeconds >= 5;
        if (last == null) {
          label = 'NO DATA';
          tooltip =
              'WebSocket connected, but no data has been received yet. Start '
              'the simulation to generate traffic.';
          tone = StatusTone.warning;
        } else if (stale) {
          label = 'STALE';
          tooltip = 'WebSocket connected, but no data received for over '
              '5 seconds — the bus may be idle.';
          tone = StatusTone.warning;
        } else {
          label = 'LIVE';
          tooltip = 'Streaming live data from the CANForge backend.';
          tone = StatusTone.positive;
        }
      case WsConnectionState.connecting:
        label = 'CONNECTING';
        tooltip = 'Connecting to the CANForge backend…';
        tone = StatusTone.info;
      case WsConnectionState.disconnected:
        label = 'OFFLINE';
        tooltip = 'WebSocket disconnected — retrying automatically with '
            'exponential backoff.';
        tone = StatusTone.negative;
    }
    return StatusChip(label: label, tone: tone, tooltip: tooltip);
  }
}
