// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:provider/provider.dart';

import '../models/frame.dart';
import '../models/signal.dart';
import '../services/api_client.dart';
import '../state/app_controller.dart';
import '../theme.dart';
import '../widgets/empty_state.dart';
import '../widgets/hex_view.dart';
import '../widgets/status_chip.dart';

/// Full view of a single frame: raw payload hex dump, flags and the decoded
/// signal list resolved via `POST /api/v1/signals/decode`.
class FrameDetailsScreen extends StatefulWidget {
  /// Creates the frame details screen. The frame is passed as route
  /// arguments.
  const FrameDetailsScreen({super.key});

  @override
  State<FrameDetailsScreen> createState() => _FrameDetailsScreenState();
}

class _FrameDetailsScreenState extends State<FrameDetailsScreen> {
  CanFrame? _frame;
  Future<DecodeResult>? _decodeFuture;
  bool _initialized = false;
  bool _sending = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_initialized) {
      return;
    }
    _initialized = true;
    final arguments = ModalRoute.of(context)?.settings.arguments;
    if (arguments is CanFrame) {
      _frame = arguments;
      _decodeFuture = context.read<AppController>().decodeFrame(arguments);
    }
  }

  Future<void> _resend(AppController controller) async {
    final frame = _frame;
    if (frame == null || _sending) {
      return;
    }
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _sending = true);
    try {
      await controller.sendFrame(
        bus: controller.primaryBusName,
        canId: frame.canId,
        dlc: frame.dlc,
        data: List<int>.of(frame.data),
        extended: frame.extended,
        direction: 'tx',
      );
      messenger.showSnackBar(
        const SnackBar(content: Text('Frame accepted by the backend (202).')),
      );
    } on ApiException catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(error.message)));
    } finally {
      if (mounted) {
        setState(() => _sending = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final frame = _frame;
    return Scaffold(
      appBar: AppBar(
        title:
            Text(frame == null ? 'Frame details' : 'Frame ${frame.canIdHex}'),
        actions: <Widget>[
          if (frame != null)
            IconButton(
              tooltip: 'Send this frame again (POST /api/v1/frames)',
              onPressed: _sending
                  ? null
                  : () => _resend(context.read<AppController>()),
              icon: _sending
                  ? const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.send_outlined),
            ),
        ],
      ),
      body: frame == null
          ? const EmptyState(
              icon: Icons.search_off,
              title: 'No frame',
              message: 'Open this screen from the CAN monitor by tapping a '
                  'frame.',
            )
          : ListView(
              padding: const EdgeInsets.all(16),
              children: <Widget>[
                _summaryPanel(context, frame),
                const SizedBox(height: 12),
                HexView(
                  data: frame.data,
                  label: 'Payload (${frame.dlc} bytes)',
                ),
                const SizedBox(height: 12),
                _decodePanel(context, frame),
              ],
            ),
    );
  }

  Widget _summaryPanel(BuildContext context, CanFrame frame) {
    final theme = Theme.of(context);
    final time = DateTime.fromMillisecondsSinceEpoch(
      (frame.timestamp * 1000).round(),
    );
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: CanForgeTheme.panel(context),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Text(
                frame.canIdHex,
                style: CanForgeTheme.mono(
                  fontSize: 26,
                  color: theme.colorScheme.onSurface,
                  fontWeight: FontWeight.w700,
                ),
              ),
              const SizedBox(width: 8),
              StatusChip(
                label: frame.isTx ? 'TX' : 'RX',
                tone: frame.isTx ? StatusTone.positive : StatusTone.warning,
              ),
              const Spacer(),
              if (frame.extended)
                const StatusChip(label: '29-BIT EXT', tone: StatusTone.info),
            ],
          ),
          const SizedBox(height: 12),
          _row(
            context,
            'DLC',
            '${frame.dlc} bytes',
          ),
          _row(context, 'Channel', 'CH ${frame.channel}'),
          _row(
            context,
            'Timestamp',
            '${NumberFormat('0.000').format(frame.timestamp)} s '
                '(${DateFormat('HH:mm:ss.SSS').format(time)})',
          ),
          _row(context, 'Flags', 'rtr: ${frame.rtr} · error: ${frame.error}'),
          if (frame.rtr)
            const Padding(
              padding: EdgeInsets.only(top: 8),
              child: StatusChip(
                  label: 'REMOTE TRANSMISSION REQUEST',
                  tone: StatusTone.warning),
            ),
          if (frame.error)
            const Padding(
              padding: EdgeInsets.only(top: 8),
              child:
                  StatusChip(label: 'ERROR FRAME', tone: StatusTone.negative),
            ),
        ],
      ),
    );
  }

  Widget _row(BuildContext context, String label, String value) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 3),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          SizedBox(
            width: 92,
            child: Text(
              label,
              style:
                  theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: theme.textTheme.bodyMedium?.copyWith(
                fontFeatures: const <FontFeature>[FontFeature.tabularFigures()],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _decodePanel(BuildContext context, CanFrame frame) {
    final theme = Theme.of(context);
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: CanForgeTheme.panel(context),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Text(
            'Decoded signals',
            style: theme.textTheme.titleSmall
                ?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 4),
          Text(
            'Resolved by the backend via POST /api/v1/signals/decode.',
            style: theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
          ),
          const SizedBox(height: 10),
          FutureBuilder<DecodeResult>(
            future: _decodeFuture,
            builder: (context, snapshot) {
              if (snapshot.connectionState != ConnectionState.done) {
                return const Padding(
                  padding: EdgeInsets.all(12),
                  child: Center(
                    child: SizedBox(
                      width: 22,
                      height: 22,
                      child: CircularProgressIndicator(strokeWidth: 2.4),
                    ),
                  ),
                );
              }
              if (snapshot.hasError) {
                final error = snapshot.error;
                final detail =
                    error is ApiException ? error.message : 'Unknown error';
                return _notice(
                  context,
                  Icons.question_mark_outlined,
                  'No signal definition',
                  'The backend could not decode CAN id ${frame.canIdHex}: '
                      '$detail',
                );
              }
              final result = snapshot.data!;
              if (result.signals.isEmpty) {
                return _notice(
                  context,
                  Icons.list_alt_outlined,
                  'No signals',
                  'Message ${result.message} defines no signals.',
                );
              }
              return Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Padding(
                    padding: const EdgeInsets.only(bottom: 6),
                    child: Text(
                      'Message: ${result.message}',
                      style: theme.textTheme.labelLarge
                          ?.copyWith(fontWeight: FontWeight.w700),
                    ),
                  ),
                  for (final signal in result.signals)
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 6),
                      child: Row(
                        children: <Widget>[
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: <Widget>[
                                Text(
                                  signal.name,
                                  style: theme.textTheme.bodyMedium
                                      ?.copyWith(fontWeight: FontWeight.w600),
                                ),
                                Text(
                                  'raw ${signal.rawValue} → physical',
                                  style: theme.textTheme.bodySmall
                                      ?.copyWith(color: theme.hintColor),
                                ),
                              ],
                            ),
                          ),
                          Text(
                            '${formatPhysicalValue(signal.physicalValue)}'
                            '${signal.unit.isEmpty ? '' : ' ${signal.unit}'}',
                            style: CanForgeTheme.mono(
                              fontSize: 14,
                              color: theme.colorScheme.primary,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                          const SizedBox(width: 8),
                          StatusChip(
                            label: signal.inRange ? 'OK' : 'RANGE',
                            tone: signal.inRange
                                ? StatusTone.positive
                                : StatusTone.negative,
                            dense: true,
                          ),
                        ],
                      ),
                    ),
                ],
              );
            },
          ),
        ],
      ),
    );
  }

  Widget _notice(
    BuildContext context,
    IconData icon,
    String title,
    String message,
  ) {
    final theme = Theme.of(context);
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: theme.colorScheme.surface,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: theme.dividerColor),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Icon(icon, size: 18, color: theme.hintColor),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(
                  title,
                  style: theme.textTheme.labelLarge
                      ?.copyWith(fontWeight: FontWeight.w600),
                ),
                const SizedBox(height: 4),
                Text(
                  message,
                  style: theme.textTheme.bodySmall
                      ?.copyWith(color: theme.hintColor),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
