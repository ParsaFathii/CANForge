// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../services/api_client.dart';
import '../state/app_controller.dart';
import '../theme.dart';
import '../widgets/status_chip.dart';

/// Application version shown in the About card (matches pubspec.yaml).
const String canforgeAppVersion = '1.0.0';

/// Settings: backend base URL (with Android emulator hints), appearance and
/// the about / educational-notice section.
class SettingsScreen extends StatefulWidget {
  /// Creates the settings screen.
  const SettingsScreen({super.key});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  late final TextEditingController _urlController;

  @override
  void initState() {
    super.initState();
    _urlController = TextEditingController(
      text: context.read<AppController>().baseUrl,
    );
  }

  @override
  void dispose() {
    _urlController.dispose();
    super.dispose();
  }

  Future<void> _apply(BuildContext context) async {
    final controller = context.read<AppController>();
    final messenger = ScaffoldMessenger.of(context);
    final url = _urlController.text;
    if (url.trim().isEmpty) {
      messenger.showSnackBar(
        const SnackBar(content: Text('Enter a backend URL first.')),
      );
      return;
    }
    await controller.setBaseUrl(url);
    messenger.showSnackBar(
      SnackBar(
        content: Text('Backend set to ${controller.baseUrl} — reconnecting.'),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<AppController>();
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(title: const Text('Settings')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: <Widget>[
          // -- Backend connection ------------------------------------------
          Container(
            padding: const EdgeInsets.all(16),
            decoration: CanForgeTheme.panel(context),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(
                  'Backend connection',
                  style: theme.textTheme.titleSmall
                      ?.copyWith(fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: _urlController,
                  keyboardType: TextInputType.url,
                  autocorrect: false,
                  enableSuggestions: false,
                  decoration: const InputDecoration(
                    labelText: 'Base URL',
                    hintText: 'http://10.0.2.2:8000',
                    prefixIcon: Icon(Icons.dns_outlined, size: 18),
                  ),
                ),
                const SizedBox(height: 10),
                Wrap(
                  spacing: 8,
                  runSpacing: 6,
                  children: <Widget>[
                    StatusChip(
                      label: controller.serverReachable
                          ? 'BACKEND ONLINE'
                          : 'BACKEND OFFLINE',
                      tone: controller.serverReachable
                          ? StatusTone.positive
                          : StatusTone.negative,
                      dense: true,
                    ),
                    if (controller.health != null)
                      StatusChip(
                        label: 'server v${controller.health!.version}',
                        tone: StatusTone.neutral,
                        dense: true,
                      ),
                    StatusChip(
                      label: 'engine ${controller.health?.engine.mode ?? '—'}',
                      tone: StatusTone.info,
                      dense: true,
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                Row(
                  children: <Widget>[
                    Expanded(
                      child: FilledButton.icon(
                        onPressed: () => _apply(context),
                        icon: const Icon(Icons.check),
                        label: const Text('Apply & reconnect'),
                      ),
                    ),
                    const SizedBox(width: 10),
                    OutlinedButton(
                      onPressed: () {
                        _urlController.text = ApiClient.defaultBaseUrl;
                      },
                      child: const Text('Default'),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                Text(
                  'Android emulator: use http://10.0.2.2:8000 (loopback to the '
                  'host). Desktop: use http://localhost:8000. The change '
                  'applies immediately for this app session and is not '
                  'persisted between restarts.',
                  style: theme.textTheme.bodySmall
                      ?.copyWith(color: theme.hintColor),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          // -- Appearance ----------------------------------------------------
          Container(
            padding: const EdgeInsets.all(16),
            decoration: CanForgeTheme.panel(context),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(
                  'Appearance',
                  style: theme.textTheme.titleSmall
                      ?.copyWith(fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 10),
                SegmentedButton<ThemeMode>(
                  segments: const <ButtonSegment<ThemeMode>>[
                    ButtonSegment<ThemeMode>(
                      value: ThemeMode.system,
                      label: Text('System'),
                      icon: Icon(Icons.brightness_auto_outlined),
                    ),
                    ButtonSegment<ThemeMode>(
                      value: ThemeMode.light,
                      label: Text('Light'),
                      icon: Icon(Icons.light_mode_outlined),
                    ),
                    ButtonSegment<ThemeMode>(
                      value: ThemeMode.dark,
                      label: Text('Dark'),
                      icon: Icon(Icons.dark_mode_outlined),
                    ),
                  ],
                  selected: <ThemeMode>{controller.themeMode},
                  onSelectionChanged: (selection) =>
                      controller.setThemeMode(selection.first),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          // -- About ----------------------------------------------------------
          Container(
            padding: const EdgeInsets.all(16),
            decoration: CanForgeTheme.panel(context),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Row(
                  children: <Widget>[
                    Container(
                      width: 34,
                      height: 34,
                      decoration: BoxDecoration(
                        color: CanForgeColors.emeraldSoft,
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: const Icon(
                        Icons.hub_outlined,
                        size: 20,
                        color: CanForgeColors.emerald,
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        'CANForge',
                        style: theme.textTheme.titleLarge?.copyWith(
                          fontWeight: FontWeight.w800,
                          letterSpacing: 0.2,
                        ),
                      ),
                    ),
                    StatusChip(
                      label: 'v$canforgeAppVersion',
                      tone: StatusTone.neutral,
                      dense: true,
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                Text(
                  'Automotive CAN Bus Simulator, Analyzer & Diagnostics '
                  'Laboratory — mobile client.',
                  style: theme.textTheme.bodyMedium,
                ),
                const SizedBox(height: 10),
                _aboutRow(context, 'Version', canforgeAppVersion),
                _aboutRow(context, 'License', 'Apache-2.0'),
                _aboutRow(context, 'Copyright', '© 2026 Parsa Fathi'),
                _aboutRow(
                  context,
                  'Project',
                  'github.com/ParsaFathii/CANForge',
                ),
                const SizedBox(height: 10),
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: CanForgeTheme.soften(CanForgeColors.amber, 0.08),
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(
                      color: CanForgeTheme.soften(CanForgeColors.amber, 0.35),
                    ),
                  ),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: <Widget>[
                      const Icon(
                        Icons.school_outlined,
                        size: 16,
                        color: CanForgeColors.amber,
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          'Educational software: CANForge simulates a virtual '
                          'CAN bus with synthetic data only. It does not '
                          'connect to real vehicles and is not a diagnostics '
                          'tool for road use.',
                          style: theme.textTheme.bodySmall,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _aboutRow(BuildContext context, String label, String value) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 3),
      child: Row(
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
              style: theme.textTheme.bodyMedium,
            ),
          ),
        ],
      ),
    );
  }
}
