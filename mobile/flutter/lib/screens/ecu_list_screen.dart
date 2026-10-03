// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:provider/provider.dart';

import '../models/ecu.dart';
import '../state/app_controller.dart';
import '../theme.dart';
import '../widgets/empty_state.dart';
import '../widgets/status_chip.dart';

/// ECU roster: cards with status, TX/RX counters and periodic message
/// definitions, live-updated from the `ecu_status` WebSocket channel.
class EcuListScreen extends StatelessWidget {
  /// Creates the ECU list screen.
  const EcuListScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<AppController>();
    final ecus = controller.ecus;
    return RefreshIndicator(
      onRefresh: controller.refreshEcus,
      child: ecus.isEmpty
          ? ListView(
              children: const <Widget>[
                EmptyState(
                  icon: Icons.memory,
                  title: 'No ECUs',
                  message: 'Start the simulation to bring the demo ECUs '
                      'online, or check the backend connection.',
                ),
              ],
            )
          : ListView.separated(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 20),
              itemCount: ecus.length,
              separatorBuilder: (_, __) => const SizedBox(height: 12),
              itemBuilder: (context, index) => _EcuCard(ecu: ecus[index]),
            ),
    );
  }
}

class _EcuCard extends StatelessWidget {
  const _EcuCard({required this.ecu});

  final Ecu ecu;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final primary = theme.colorScheme.primary;
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: CanForgeTheme.panel(context),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Container(
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(
                  color: CanForgeTheme.soften(primary, 0.14),
                  borderRadius: BorderRadius.circular(9),
                ),
                child: Icon(Icons.memory, size: 18, color: primary),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Text(
                      ecu.name,
                      style: theme.textTheme.titleMedium
                          ?.copyWith(fontWeight: FontWeight.w700),
                    ),
                    Text(
                      '${ecu.bus} · base ${ecu.baseCanId}',
                      style: theme.textTheme.bodySmall
                          ?.copyWith(color: theme.hintColor),
                    ),
                  ],
                ),
              ),
              StatusChip(
                label: ecu.isOnline ? 'ONLINE' : ecu.status.toUpperCase(),
                tone: ecu.isOnline ? StatusTone.positive : StatusTone.negative,
                dense: true,
              ),
            ],
          ),
          const SizedBox(height: 12),
          Row(
            children: <Widget>[
              _counter(theme, Icons.north_east, 'TX', ecu.txCount),
              const SizedBox(width: 18),
              _counter(theme, Icons.south_west, 'RX', ecu.rxCount),
              const Spacer(),
              Text(
                '${ecu.periodicMessages.length} periodic message'
                '${ecu.periodicMessages.length == 1 ? '' : 's'}',
                style:
                    theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
              ),
            ],
          ),
          if (ecu.periodicMessages.isNotEmpty) ...<Widget>[
            const Divider(height: 22),
            for (final message in ecu.periodicMessages)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 3),
                child: Row(
                  children: <Widget>[
                    Text(
                      message.canIdHex,
                      style: CanForgeTheme.mono(
                        fontSize: 13,
                        color: theme.colorScheme.onSurface,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        'DLC ${message.dlc} · every ${message.periodMs} ms · '
                        '${message.pattern}',
                        style: theme.textTheme.bodySmall
                            ?.copyWith(color: theme.hintColor),
                      ),
                    ),
                  ],
                ),
              ),
          ],
        ],
      ),
    );
  }

  Widget _counter(ThemeData theme, IconData icon, String label, int value) {
    return Row(
      children: <Widget>[
        Icon(icon, size: 14, color: theme.hintColor),
        const SizedBox(width: 4),
        Text(
          '$label ${NumberFormat('#,##0').format(value)}',
          style: theme.textTheme.bodySmall?.copyWith(
            fontFeatures: const <FontFeature>[FontFeature.tabularFigures()],
          ),
        ),
      ],
    );
  }
}
