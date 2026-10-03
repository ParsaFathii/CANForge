# CANForge — Flutter Mobile Client

CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
Copyright © 2026 Parsa Fathi — SPDX-License-Identifier: Apache-2.0

A Flutter client (Android + desktop) for the CANForge backend: live CAN frame
monitoring over WebSocket, on-device signal decoding, simulated UDS-style
diagnostics, replay control and bus statistics. This is **educational
software**: it talks to the CANForge simulator only and never to a real
vehicle.

## Screens

| Screen | Purpose |
| --- | --- |
| **Dashboard** | Backend health + engine mode, start/stop simulation, KPI cards (fps, total frames, active ECUs, bus utilization), fps sparkline (CustomPainter), recent frames. |
| **CAN Monitor** | Live frame list (pausable), hex CAN-ID filter, TX/RX direction filter, pull-to-refresh fallback while the WebSocket is down. |
| **Frame Details** | Full frame view: raw hex dump (offset/hex/ASCII), flags, channel, timestamp and decoded signals resolved via `POST /api/v1/signals/decode`; “send again” exercises `POST /api/v1/frames`. |
| **ECU List** | ECU cards with online status, TX/RX counters and periodic message definitions, live-updated from the `ecu_status` WebSocket channel. |
| **Signal Monitor** | Message picker → live decoded signal tiles (value, unit, range check, per-signal sparkline). Decoding runs on-device from the frame stream. |
| **Replay** | Source picker (sample / latest session), speed slider 0.1×–10×, start/pause/resume/stop, state chip and a preview of the replayed frames. |
| **Diagnostics** | ECU picker, service tabs (Identify / Read Data / Read DTCs), DID quick-select chips, clear-DTCs action, “simulation only” notice. |
| **Statistics** | fps / bytes-per-second history chart (CustomPainter with axes), KPI cards, per-CAN-ID counts and a session log export (JSON/CSV/TXT). |
| **Settings** | Backend base URL (apply & reconnect), dark/light/system theme, about + educational notice. |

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
| Android emulator | `http://10.0.2.2:8000` (default — emulator loopback to the host) |
| Desktop / any device on the LAN | `http://localhost:8000` or `http://<host>:8000` |

Change the address any time in **Settings → Backend connection** (applies
immediately; not persisted between app restarts).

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
│   ├── api_client.dart      typed REST client for every contract endpoint, friendly error mapping (400/422/network)
│   └── ws_service.dart      WebSocket /ws client: subscribe/ping protocol, typed channel parsing,
│                            exponential-backoff auto-reconnect (0.5 s → 15 s), injectable transport for tests
├── state/
│   └── app_controller.dart  ChangeNotifier: 300-frame ring buffer, statistics, ECU list, simulation/replay/
│                            diagnostics operations, base-URL switching, theme mode
├── screens/                 9 screens (see table above)
└── widgets/                 StatCard, FrameTile, HexView, Sparkline, StatusChip/ConnectionChip, EmptyState
```

Design notes:

- **No random data, no demo mode.** Every value comes from the backend; the
  connection state is shown explicitly (LIVE / STALE / CONNECTING / OFFLINE)
  and data older than 5 s is flagged as stale.
- **Live path** = WebSocket (`frames`, `statistics`, `ecu_status`
  subscriptions); **fallback** = REST pull-to-refresh. All charts are
  `CustomPainter`-based — no chart dependencies.
- **Error mapping**: backend `detail` strings are surfaced verbatim for 400s,
  FastAPI 422 lists are summarized (“field: message”), network failures get a
  connection hint naming the configured base URL.
- Signal decoding is duplicated on-device (same intel/motorola + scale/offset
  rules as the backend) so the signal monitor can decode every frame without
  per-frame REST calls.

## License

Apache-2.0 — see the repository root [LICENSE](../../LICENSE).
