<!--
  CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
  Copyright © 2026 Parsa Fathi
  SPDX-License-Identifier: Apache-2.0
-->

# CANForge — Android Client (native Kotlin)

A **genuinely native** Android client for CANForge, the educational CAN bus
simulator, analyzer and diagnostics laboratory. It is written in Kotlin with
Jetpack Compose and talks to the shared CANForge backend over the documented
REST and WebSocket contracts — it is **not** a WebView wrapper and it is a
**separate implementation from the Flutter client** in `mobile/flutter`
(they share only the backend contract).

## Features

- **Dashboard** — KPI cards (frames/s, total frames, active ECUs, bus
  utilization), simulation start/stop, recent live frames.
- **Live monitor** — pausable live frame list fed by the `frames` WebSocket
  channel, CAN-ID filter (decimal or `0x`-hex) and TX/RX direction filter,
  300-frame ring buffer, tap-through to frame details.
- **Frame detail** — raw frame values plus decoded signals via
  `POST /api/v1/signals/decode`, including in-range/out-of-range chips.
- **ECU monitor** — per-ECU status, TX/RX counters and periodic message
  definitions, merged with live `ecu_status` pushes.
- **Diagnostics** — identify / read-data / read-DTC / clear-DTC against the
  simulated backend, with a permanent "synthetic data only" notice
  (DTC codes start with `CF`, VINs with `CFSIM`).
- **Settings** — configurable backend base URL (default
  `http://10.0.2.2:8000`, the Android emulator alias for the host loopback),
  persisted in `SharedPreferences`, with a live health check.

Error states are explicit everywhere: REST failures surface as banners, and a
dropped WebSocket reconnects automatically with exponential backoff
(1 s → 30 s). No demo mode and no random data — the UI shows exactly what the
backend reported.

## Requirements

- **Android Studio** Koala (2024.1.1) or newer, **or** a plain terminal with:
  - JDK 17+ (the build runs fine on JDK 21)
  - Android SDK with platform 35 and build-tools
- An Android device/emulator with **API 26+**.
- The CANForge backend running and reachable (default
  `http://10.0.2.2:8000` from the emulator).

## Build & test

```bash
cd mobile/android

# Debug APK
./gradlew assembleDebug

# Run the pure-JVM unit tests (no device needed)
./gradlew :app:testDebugUnitTest

# Release APK
./gradlew assembleRelease
```

The Gradle wrapper (8.9) is committed, so no local Gradle installation is
required. CI (GitHub Actions) performs the same commands; see the repository
workflows.

## Architecture

```
CanForgeApp/MainActivity          Application + single-activity Compose host
data/Models.kt                    @Serializable DTOs for the REST/WS contract
data/api/ApiService.kt            Retrofit interface — every REST endpoint
data/api/Dto.kt                    request bodies (@SerialName wire mapping)
data/api/CanSocket.kt             OkHttp WebSocket, backoff reconnect, CanEvent flow
data/CanRepository.kt             repository interface + live implementation
ui/theme, ui/components           Material 3 dark-first theme, shared components
ui/screens                        dashboard / monitor / frame detail / ECU /
                                  diagnostics / settings (stateless composables)
vm/*                              MVVM ViewModels, StateFlow<UiState> only
app/src/test                      pure-JVM JUnit tests (parsing, sockets, VMs)
```

- **Pattern:** MVVM + Repository + `StateFlow` + Compose, with stateless
  screen composables driven by immutable `UiState` classes.
- **Networking:** Retrofit with the kotlinx-serialization converter for REST;
  one OkHttp client shared by Retrofit and the WebSocket. Base-URL changes
  rebuild the (Retrofit, WebSocket) pair while the repository's flows stay
  stable, so already-created ViewModels transparently follow the new server.
- **JSON discipline:** `@SerialName` maps snake_case wire keys (`can_id` →
  `canId`); the shared `CanForgeJson` tolerates unknown fields and nulls.
- **Theme:** Material 3, dark-first slate surfaces with an emerald/teal
  accent. The adaptive launcher icon is original vector artwork
  (CAN-bus topology motif).

## Network security

Cleartext HTTP is allowed **only** for `10.0.2.2`, `localhost` and
`127.0.0.1` via `res/xml/network_security_config.xml`; every other
destination requires TLS.

## License

Apache-2.0 — Copyright © 2026 Parsa Fathi. See the repository `LICENSE`.
