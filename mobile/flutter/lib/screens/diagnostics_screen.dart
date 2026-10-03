// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/diagnostics.dart';
import '../services/api_client.dart';
import '../state/app_controller.dart';
import '../theme.dart';
import '../widgets/status_chip.dart';

/// Simulated UDS-style diagnostics: ECU picker, service tabs (Identify /
/// Read Data / Read DTCs), DID input with quick-select chips, results and a
/// clear-DTCs action. Clearly labeled as simulation-only.
class DiagnosticsScreen extends StatefulWidget {
  /// Creates the diagnostics screen.
  const DiagnosticsScreen({super.key});

  @override
  State<DiagnosticsScreen> createState() => _DiagnosticsScreenState();
}

class _DiagnosticsScreenState extends State<DiagnosticsScreen> {
  static const List<String> _quickDids = <String>[
    '0xF190',
    '0xF195',
    '0xF197',
    '0x2101',
    '0x2102',
  ];

  String? _ecuName;
  int _service = 0; // 0 = identify, 1 = read data, 2 = read dtc
  final TextEditingController _didController = TextEditingController(
    text: '0xF190',
  );
  bool _busy = false;
  IdentifyResult? _identify;
  DidValue? _didValue;
  List<Dtc> _dtcs = const <Dtc>[];
  ClearDtcResult? _clearResult;
  String? _error;

  @override
  void dispose() {
    _didController.dispose();
    super.dispose();
  }

  String _normalizeDid(String raw) {
    var did = raw.trim().toUpperCase();
    if (did.isEmpty) {
      return '';
    }
    if (!did.startsWith('0X')) {
      did = '0x$did';
    }
    return did;
  }

  bool _didLooksValid(String did) =>
      did.length > 2 && RegExp(r'^0X[0-9A-F]{1,4}$').hasMatch(did);

  Future<void> _run(
    BuildContext context,
    AppController controller,
    String service, {
    String? did,
  }) async {
    final ecu = _ecuName;
    if (ecu == null) {
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final result = await controller.diagnosticsRead(
        ecu: ecu,
        service: service,
        did: did,
      );
      if (!mounted) {
        return;
      }
      setState(() {
        switch (service) {
          case 'identify':
            _identify = result.identify;
            _didValue = null;
            _dtcs = const <Dtc>[];
          case 'read_data':
            _didValue = result.didValue;
            _identify = null;
            _dtcs = const <Dtc>[];
          case 'read_dtc':
            _dtcs = result.dtcs;
            _identify = null;
            _didValue = null;
            _clearResult = null;
        }
      });
    } on ApiException catch (error) {
      if (mounted) {
        setState(() => _error = error.message);
      }
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  Future<void> _clearDtcs(
    BuildContext context,
    AppController controller,
  ) async {
    final ecu = _ecuName;
    if (ecu == null) {
      return;
    }
    final messenger = ScaffoldMessenger.of(context);
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final result = await controller.diagnosticsClear(ecu: ecu);
      if (!mounted) {
        return;
      }
      setState(() {
        _clearResult = result;
        _dtcs = <Dtc>[
          for (var i = result.remaining; i < _dtcs.length; i++) _dtcs[i],
        ];
      });
      messenger.showSnackBar(
        SnackBar(
          content: Text(
            'Cleared ${result.cleared} DTC(s) on ${result.ecu} — '
            '${result.remaining} remaining.',
          ),
        ),
      );
    } on ApiException catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(error.message)));
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<AppController>();
    final theme = Theme.of(context);
    final ecus = controller.ecus;

    return Scaffold(
      appBar: AppBar(title: const Text('Diagnostics')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: <Widget>[
          // Simulation-only notice.
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: CanForgeTheme.soften(CanForgeColors.amber, 0.1),
              borderRadius: BorderRadius.circular(12),
              border: Border.all(
                color: CanForgeTheme.soften(CanForgeColors.amber, 0.4),
              ),
            ),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                const Icon(Icons.school_outlined,
                    size: 18, color: CanForgeColors.amber),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    'Educational simulator — diagnostics responses are '
                    'synthetic. DTC codes start with CF, VINs with CFSIM. No '
                    'real vehicle is involved.',
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: theme.textTheme.bodySmall?.color,
                    ),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          // ECU picker.
          Container(
            padding: const EdgeInsets.all(16),
            decoration: CanForgeTheme.panel(context),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(
                  'Target ECU',
                  style: theme.textTheme.titleSmall
                      ?.copyWith(fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 10),
                DropdownButtonFormField<String>(
                  initialValue:
                      _ecuName != null && ecus.any((e) => e.name == _ecuName)
                          ? _ecuName
                          : null,
                  isExpanded: true,
                  hint: const Text('Select an ECU'),
                  decoration: const InputDecoration(
                    prefixIcon: Icon(Icons.memory, size: 18),
                  ),
                  items: <DropdownMenuItem<String>>[
                    for (final ecu in ecus)
                      DropdownMenuItem<String>(
                        value: ecu.name,
                        child: Text('${ecu.name} (${ecu.baseCanId})'),
                      ),
                  ],
                  onChanged: (value) {
                    setState(() {
                      _ecuName = value;
                      _identify = null;
                      _didValue = null;
                      _dtcs = const <Dtc>[];
                      _clearResult = null;
                      _error = null;
                    });
                  },
                ),
                if (ecus.isEmpty)
                  Padding(
                    padding: const EdgeInsets.only(top: 8),
                    child: Row(
                      children: <Widget>[
                        Expanded(
                          child: Text(
                            'No ECUs loaded yet — start the simulation or '
                            'retry.',
                            style: theme.textTheme.bodySmall
                                ?.copyWith(color: theme.hintColor),
                          ),
                        ),
                        TextButton(
                          onPressed: controller.refreshAll,
                          child: const Text('Retry'),
                        ),
                      ],
                    ),
                  ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          // Service selector.
          SegmentedButton<int>(
            segments: const <ButtonSegment<int>>[
              ButtonSegment<int>(
                value: 0,
                label: Text('Identify'),
                icon: Icon(Icons.badge_outlined),
              ),
              ButtonSegment<int>(
                value: 1,
                label: Text('Read data'),
                icon: Icon(Icons.storage_outlined),
              ),
              ButtonSegment<int>(
                value: 2,
                label: Text('Read DTCs'),
                icon: Icon(Icons.warning_amber_outlined),
              ),
            ],
            selected: <int>{_service},
            onSelectionChanged: (selection) =>
                setState(() => _service = selection.first),
          ),
          const SizedBox(height: 12),
          if (_service == 0) _identifySection(context, controller),
          if (_service == 1) _readDataSection(context, controller),
          if (_service == 2) _dtcSection(context, controller),
          if (_error != null) ...<Widget>[
            const SizedBox(height: 12),
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: CanForgeTheme.soften(CanForgeColors.red, 0.1),
                borderRadius: BorderRadius.circular(12),
                border: Border.all(
                    color: CanForgeTheme.soften(CanForgeColors.red, 0.4)),
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  const Icon(Icons.error_outline,
                      size: 18, color: CanForgeColors.red),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      _error!,
                      style: theme.textTheme.bodySmall,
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

  Widget _busyIndicator() {
    if (!_busy) {
      return const SizedBox.shrink();
    }
    return const Padding(
      padding: EdgeInsets.only(top: 10),
      child: LinearProgressIndicator(minHeight: 3),
    );
  }

  Widget _identifySection(BuildContext context, AppController controller) {
    final theme = Theme.of(context);
    final result = _identify;
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: CanForgeTheme.panel(context),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Text(
            'Identify ECU',
            style: theme.textTheme.titleSmall
                ?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 4),
          Text(
            'Reads the simulated identity: part number, serial and synthetic '
            'VIN (CFSIM…).',
            style: theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
          ),
          const SizedBox(height: 12),
          FilledButton.icon(
            onPressed: _busy || _ecuName == null
                ? null
                : () => _run(context, controller, 'identify'),
            icon: const Icon(Icons.badge_outlined),
            label: const Text('Run identify'),
          ),
          _busyIndicator(),
          if (result != null) ...<Widget>[
            const Divider(height: 24),
            _field(context, 'ECU', result.ecuName),
            _field(context, 'Part number', result.partNumber),
            _field(context, 'Serial number', result.serialNumber),
            _field(context, 'Synthetic VIN', result.syntheticVin),
          ],
        ],
      ),
    );
  }

  Widget _readDataSection(BuildContext context, AppController controller) {
    final theme = Theme.of(context);
    final result = _didValue;
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: CanForgeTheme.panel(context),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Text(
            'Read data by DID',
            style: theme.textTheme.titleSmall
                ?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 4),
          Text(
            'Supported DIDs: 0xF190 VIN · 0xF195 part number · 0xF197 serial · '
            '0x2101 EngineRPM (EngineECU) · 0x2102 VehicleSpeed '
            '(InstrumentClusterECU).',
            style: theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _didController,
            decoration: const InputDecoration(
              labelText: 'DID (hex)',
              hintText: '0xF190',
              prefixIcon: Icon(Icons.tag_outlined, size: 18),
            ),
            style: CanForgeTheme.mono(
              fontSize: 14,
              color: theme.colorScheme.onSurface,
            ),
          ),
          const SizedBox(height: 10),
          Wrap(
            spacing: 8,
            runSpacing: 6,
            children: <Widget>[
              for (final did in _quickDids)
                ActionChip(
                  label: Text(
                    did,
                    style: CanForgeTheme.mono(
                        fontSize: 11, color: theme.colorScheme.onSurface),
                  ),
                  onPressed: () {
                    _didController.text = did;
                  },
                ),
            ],
          ),
          const SizedBox(height: 12),
          FilledButton.icon(
            onPressed: _busy || _ecuName == null
                ? null
                : () {
                    final did = _normalizeDid(_didController.text);
                    if (!_didLooksValid(did)) {
                      setState(() =>
                          _error = 'Enter a valid hex DID such as 0xF190.');
                      return;
                    }
                    _run(context, controller, 'read_data', did: did);
                  },
            icon: const Icon(Icons.storage_outlined),
            label: const Text('Read DID'),
          ),
          _busyIndicator(),
          if (result != null) ...<Widget>[
            const Divider(height: 24),
            _field(context, 'DID', result.did),
            _field(context, 'Value', result.value),
            if (result.unit.isNotEmpty) _field(context, 'Unit', result.unit),
          ],
        ],
      ),
    );
  }

  Widget _dtcSection(BuildContext context, AppController controller) {
    final theme = Theme.of(context);
    final dtcs = _dtcs;
    final clear = _clearResult;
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
                  'Diagnostic trouble codes',
                  style: theme.textTheme.titleSmall
                      ?.copyWith(fontWeight: FontWeight.w700),
                ),
              ),
              if (dtcs.isNotEmpty)
                StatusChip(
                  label: '${dtcs.length} DTC',
                  tone: StatusTone.warning,
                  dense: true,
                ),
            ],
          ),
          const SizedBox(height: 4),
          Text(
            'All codes are synthetic (CF…) and clearly simulated.',
            style: theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
          ),
          const SizedBox(height: 12),
          Row(
            children: <Widget>[
              Expanded(
                child: FilledButton.tonal(
                  onPressed: _busy || _ecuName == null
                      ? null
                      : () => _run(context, controller, 'read_dtc'),
                  child: const Text('Read DTCs'),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: OutlinedButton.icon(
                  onPressed: _busy || _ecuName == null
                      ? null
                      : () => _clearDtcs(context, controller),
                  icon: const Icon(Icons.cleaning_services_outlined),
                  label: const Text('Clear DTCs'),
                ),
              ),
            ],
          ),
          _busyIndicator(),
          if (dtcs.isEmpty && clear == null && !_busy)
            Padding(
              padding: const EdgeInsets.only(top: 12),
              child: Text(
                'No DTCs read yet.',
                style:
                    theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
              ),
            )
          else
            for (final dtc in dtcs)
              Padding(
                padding: const EdgeInsets.only(top: 10),
                child: Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: theme.colorScheme.surface,
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(color: theme.dividerColor),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: <Widget>[
                      Row(
                        children: <Widget>[
                          Text(
                            dtc.code,
                            style: CanForgeTheme.mono(
                              fontSize: 14,
                              color: theme.colorScheme.onSurface,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                          const SizedBox(width: 8),
                          StatusChip(
                            label: dtc.status.toUpperCase(),
                            tone: dtc.isActive
                                ? StatusTone.negative
                                : StatusTone.neutral,
                            dense: true,
                          ),
                        ],
                      ),
                      const SizedBox(height: 4),
                      Text(
                        dtc.description,
                        style: theme.textTheme.bodySmall
                            ?.copyWith(color: theme.hintColor),
                      ),
                    ],
                  ),
                ),
              ),
          if (clear != null)
            Padding(
              padding: const EdgeInsets.only(top: 12),
              child: Text(
                'Clear result: ${clear.cleared} cleared, ${clear.remaining} '
                'remaining on ${clear.ecu}.',
                style:
                    theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
              ),
            ),
        ],
      ),
    );
  }

  Widget _field(BuildContext context, String label, String value) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 3),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          SizedBox(
            width: 128,
            child: Text(
              label,
              style:
                  theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: CanForgeTheme.mono(
                fontSize: 13,
                color: theme.colorScheme.onSurface,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
