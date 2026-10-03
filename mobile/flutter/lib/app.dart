// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'screens/can_monitor_screen.dart';
import 'screens/dashboard_screen.dart';
import 'screens/diagnostics_screen.dart';
import 'screens/ecu_list_screen.dart';
import 'screens/frame_details_screen.dart';
import 'screens/replay_screen.dart';
import 'screens/settings_screen.dart';
import 'screens/signal_monitor_screen.dart';
import 'screens/statistics_screen.dart';
import 'state/app_controller.dart';
import 'theme.dart';
import 'widgets/status_chip.dart';

/// Root widget: wires the [AppController] into the widget tree and provides
/// the themed [MaterialApp] with named routes.
class CanForgeApp extends StatelessWidget {
  /// Creates the app root.
  const CanForgeApp({super.key});

  @override
  Widget build(BuildContext context) {
    return ChangeNotifierProvider<AppController>(
      create: (context) => AppController()..initialize(),
      child: const _CanForgeMaterialApp(),
    );
  }
}

class _CanForgeMaterialApp extends StatelessWidget {
  const _CanForgeMaterialApp();

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<AppController>();
    return MaterialApp(
      title: 'CANForge',
      debugShowCheckedModeBanner: false,
      theme: CanForgeTheme.light(),
      darkTheme: CanForgeTheme.dark(),
      themeMode: controller.themeMode,
      routes: <String, WidgetBuilder>{
        '/frame-details': (context) => const FrameDetailsScreen(),
        '/replay': (context) => const ReplayScreen(),
        '/diagnostics': (context) => const DiagnosticsScreen(),
        '/settings': (context) => const SettingsScreen(),
      },
      home: const HomeShell(),
    );
  }
}

/// Bottom-navigation shell hosting the five primary tabs. Secondary screens
/// (frame details, replay, diagnostics, settings) are pushed as routes so
/// their state is preserved by the controller.
class HomeShell extends StatefulWidget {
  /// Creates the navigation shell.
  const HomeShell({super.key});

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  int _index = 0;

  static const List<Widget> _tabs = <Widget>[
    DashboardScreen(),
    CanMonitorScreen(),
    EcuListScreen(),
    SignalMonitorScreen(),
    StatisticsScreen(),
  ];

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: <Widget>[
            Container(
              width: 26,
              height: 26,
              decoration: BoxDecoration(
                color: CanForgeColors.emeraldSoft,
                borderRadius: BorderRadius.circular(8),
              ),
              child: const Icon(
                Icons.hub_outlined,
                size: 16,
                color: CanForgeColors.emerald,
              ),
            ),
            const SizedBox(width: 10),
            const Text('CANForge'),
          ],
        ),
        actions: <Widget>[
          IconButton(
            tooltip: 'Replay control',
            onPressed: () => Navigator.of(context).pushNamed('/replay'),
            icon: const Icon(Icons.replay),
          ),
          IconButton(
            tooltip: 'Diagnostics',
            onPressed: () => Navigator.of(context).pushNamed('/diagnostics'),
            icon: const Icon(Icons.build_circle_outlined),
          ),
          IconButton(
            tooltip: 'Settings',
            onPressed: () => Navigator.of(context).pushNamed('/settings'),
            icon: const Icon(Icons.settings_outlined),
          ),
          const Padding(
            padding: EdgeInsets.only(left: 6, right: 10),
            child: Center(child: ConnectionChip()),
          ),
        ],
      ),
      body: IndexedStack(index: _index, children: _tabs),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: (index) => setState(() => _index = index),
        destinations: const <NavigationDestination>[
          NavigationDestination(
            icon: Icon(Icons.dashboard_outlined),
            selectedIcon: Icon(Icons.dashboard),
            label: 'Dashboard',
          ),
          NavigationDestination(
            icon: Icon(Icons.receipt_long_outlined),
            selectedIcon: Icon(Icons.receipt_long),
            label: 'Monitor',
          ),
          NavigationDestination(
            icon: Icon(Icons.memory),
            label: 'ECUs',
          ),
          NavigationDestination(
            icon: Icon(Icons.insights_outlined),
            selectedIcon: Icon(Icons.insights),
            label: 'Signals',
          ),
          NavigationDestination(
            icon: Icon(Icons.bar_chart_outlined),
            selectedIcon: Icon(Icons.bar_chart),
            label: 'Stats',
          ),
        ],
      ),
    );
  }
}
