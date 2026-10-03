# CANForge — Flutter Mobile Client

CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
Copyright © 2026 Parsa Fathi — SPDX-License-Identifier: Apache-2.0

A Flutter client (Android and desktop) for the CANForge backend. It shows live
CAN frames over WebSocket, decodes signals on-device, runs simulated
UDS-style diagnostics, controls replay and displays bus statistics. This is
**educational software**: it talks to the CANForge simulator only, never to a
real vehicle.

## Screens

| Screen | Purpose |
| --- | --- |
| **Dashboard** | Backend health and engine mode, start/stop simulation, KPI cards (fps, total frames, active ECUs, bus utilization), fps sparkline (CustomPainter), recent frames. |
| **CAN Monitor** | Live frame list (pausable), hex CAN-ID filter, TX/RX direction filter, pull-to-refresh fallback while the WebSocket is down. |
| **Frame Details** | Full frame view: raw hex dump (offset/hex/ASCII), flags, channel, timestamp, decoded signals via `POST /api/v1/signals/decode`; "send again" posts to `POST /api/v1/frames`. |
| **ECU List** | ECU cards with online status, TX/RX counters and periodic message definitions, live-updated from the `ecu_status` WebSocket channel. |
| **Signal Monitor** | Message picker with live decoded signal tiles (value, unit, range check, per-signal sparkline). Decoding runs on-device from the frame stream. |
| **Replay** | Source picker (sample or latest session), speed slider 0.1× to 10×, start/pause/resume/stop, state chip, preview of the replayed frames. |
| **Diagnostics** | ECU picker, service tabs (Identify / Read Data / Read DTCs), DID quick-select chips, clear-DTCs action, simulation-only notice. |
| **Statistics** | fps and bytes-per-second history chart (CustomPainter with axes), KPI cards, per-CAN-ID counts, session log export (JSON/CSV/TXT). |
| **Settings** | Backend base URL (apply and reconnect), dark/light/system theme, about and educational notice. |

## Running

Start the backend first (default port 8000), then:

```bash
cd mobile/flutter
flutter pub get
flutter run
```

### Backend addresses

| Platform | Base URL |
| --- | --- |
| Android emulator | `http://10.0.2.2:8000` (default; emulator loopback to the host) |
| Desktop / any device on the LAN | `http://localhost:8000` or `http://<host>:8000` |

Change the address any time in **Settings → Backend connection**. It applies
immediately and is not persisted between app restarts.

### Tests

```bash
cd mobile/flutter
flutter test
flutter analyze
```

## Architecture

```
lib/
├── main.dart               entry point
├── app.dart                 ChangeNotifierProvider + MaterialApp + routes + navigation shell
├── theme.dart               dark/light themes (emerald/teal accent, #0B1220 scaffold family)
├── models/                  contract JSON ↔ typed models (frame, ecu, signal, stats, diagnostics, replay, bus_info)
├── services/
│   ├── api_client.dart      typed REST client for every contract endpoint, error mapping (400/422/network)
│   └── ws_service.dart      WebSocket /ws client: subscribe/ping protocol, typed channel parsing,
│                            exponential-backoff auto-reconnect (0.5 s → 15 s), injectable transport for tests
├── state/
│   └── app_controller.dart  ChangeNotifier: 300-frame ring buffer, statistics, ECU list, simulation/replay/
│                            diagnostics operations, base-URL switching, theme mode
├── screens/                 9 screens (see table above)
└── widgets/                 StatCard, FrameTile, HexView, Sparkline, StatusChip/ConnectionChip, EmptyState
```

Design notes:

- No random data, no demo mode. Every value comes from the backend. The
  connection state is shown explicitly (LIVE / STALE / CONNECTING / OFFLINE);
  data older than 5 s is flagged as stale.
- Live path: WebSocket (`frames`, `statistics`, `ecu_status` subscriptions).
  Fallback: REST pull-to-refresh. All charts are `CustomPainter`-based; there
  are no chart dependencies.
- Error mapping: backend `detail` strings are surfaced verbatim for 400s,
  FastAPI 422 lists are summarized ("field: message"), network failures get a
  hint naming the configured base URL.
- Signal decoding is duplicated on-device (same intel/motorola and
  scale/offset rules as the backend), so the signal monitor can decode every
  frame without per-frame REST calls.

## License

Apache-2.0. See the repository root [LICENSE](../../LICENSE).
