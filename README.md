<!-- CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory — Copyright © 2026 Parsa Fathi — SPDX-License-Identifier: Apache-2.0 -->

# CANForge

**CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory**

CANForge is a professional open-source platform for learning, simulating, analyzing and
testing Controller Area Network (CAN) communication in an educational and engineering
environment. It is a **simulation and laboratory tool**: it does not interface with,
control or manipulate real vehicles.

English | [فارسی](docs/fa/README_FA.md)

- License: [Apache-2.0](LICENSE) — Copyright © 2026 Parsa Fathi
- Repository: <https://github.com/ParsaFathii/CANForge>
- Reporting security issues: [SECURITY.md](SECURITY.md)

---

## 1. Project Overview

CANForge is an educational CAN bus laboratory built as a small polyglot system: a
portable C11 protocol layer, a C++20 simulation engine, a Python 3.12 REST/WebSocket
API, a React web dashboard, a Flutter client and a native Kotlin Android client — all
implementing one shared contract.

The platform simulates a synthetic demo vehicle: virtual buses and virtual ECUs
generate deterministic CAN traffic, a DBC-like signal database decodes frames into
physical values, sessions can be recorded, exported and replayed, and a UDS-style
diagnostics layer (identify, read data, read/clear DTCs) operates purely on the
virtual ECUs. Every value is synthetic — diagnostic trouble codes start with `CF` and
synthetic VINs start with `CFSIM`, so simulated output can never be confused with
real-vehicle data.

CANForge is intended for students, educators, hobbyists and engineers who want to
experiment with CAN concepts — framing, identifiers, bit-level signal encoding, bus
load, periodic traffic, diagnostics flows — without any hardware.

## 2. Why CANForge Exists

Learning CAN properly usually requires one of two things: expensive hardware
(interfaces, development boards, oscilloscopes) or fragmented tools that each cover
only a slice of the workflow. CANForge exists to remove both barriers:

- **A complete laboratory in one repository** — from the bit-level frame model (C),
  through a simulation engine and API, up to three ready-made clients (web, Flutter,
  Kotlin/Android). Every layer is inspectable and testable on its own.
- **Deterministic, reproducible experiments** — payload patterns are pure functions
  of simulation time, there is no random data anywhere, and the native C++ engine and
  the pure-Python fallback engine are verified to produce **byte-identical** frames
  against a committed vector file (`examples/fixtures/pattern_vectors.json`).
- **Educational safety by design** — the simulator is clearly scoped: it talks to
  virtual buses only, never to a real vehicle. Synthetic `CF*`/`CFSIM*` identifiers
  make the simulated nature of the data explicit in every client.
- **Real engineering practices** — cross-language contracts, unit tests per
  component, sanitizers for the native code, CI, and a documented REST/WebSocket API.

## 3. Features

- **Virtual CAN buses and ECUs** — a demo preset (`demo_vehicle`) with one 500
  kbit/s bus and four ECUs transmitting periodic traffic with deterministic payload
  patterns (`counter`, `rpm_sweep`, `toggle`, `speed_profile`).
- **Frame capture and inspection** — ring-buffer frame log (default 10,000 frames),
  live frame monitor with CAN-ID and direction filters, single-frame injection.
- **DBC-like signal decoding** — JSON signal definitions with intel/motorola byte
  order, signed/unsigned extraction, `physical = raw × scale + offset`, and range
  checking; decoding is available through the API, on the web dashboard and on-device
  in the Flutter client.
- **Live statistics** — frames/s, bytes/s, bus utilization, error frames, per-ID
  counts and a 1 Hz history (last 600 samples) streamed over WebSocket.
- **Logging and replay** — export sessions as JSON/CSV/TXT; replay recorded frames
  with 0.1×–10× speed control and pause/resume/stop.
- **Simulated diagnostics** — identify, read data by DID, read/clear DTCs against
  virtual ECUs (educational simulation only; all data synthetic).
- **Three clients, one API** — React web dashboard, Flutter client (Android +
  desktop), native Kotlin Android client (Jetpack Compose), all against the same
  documented REST + WebSocket contract.
- **Dual engine, one behavior** — a C++20 native engine exposed through a C ABI
  (`libcanforge_engine.so`) with an automatic pure-Python fallback; the active mode
  is reported by the health endpoint.
- **Cross-language determinism proof** — the `pattern_dump` tool emits reference
  vectors that the Python fallback must reproduce byte-for-byte.

## 4. Architecture

```
C / Embedded Protocol Layer
        |
        v
C++ Native CAN Engine
        |
        +----------------------+
        |                      |
        v                      v
   Python API          Local Simulation
        |
        +-------------+-------------+
        |                           |
        v                           v
  Web Dashboard               Mobile Clients
  TypeScript/React            Flutter / Kotlin
```

The **C11 protocol layer** (`protocol/`) defines the frame model (`cf_frame_t`), the
CFW v1 wire codec, hardware-style acceptance filters and a lock-free ring buffer.
The **C++20 engine** (`engine/`) builds on it: virtual buses, virtual ECUs, payload
patterns, statistics, recording/replay, and a stable C ABI shared library
(`libcanforge_engine.so`). The **Python backend** (`backend/`) loads the native
engine via ctypes when available and otherwise uses a pure-Python engine with
identical behavior, then serves the REST API and WebSocket at `/api/v1` and `/ws`.
The **web**, **Flutter** and **Kotlin** clients consume only that documented API.

Rendered architecture diagrams:

- [High-level architecture](docs/assets/architecture.svg)
- [Frame flow through the system](docs/assets/architecture-frame-flow.svg)
- [Communication model (REST + WebSocket)](docs/assets/architecture-communication.svg)

## 5. Technology Stack

| Technology | Role in CANForge |
|---|---|
| **C (C11)** | Portable, dependency-free protocol layer (`protocol/`): frame model and validation, CFW v1 binary codec, id/mask acceptance filters, SPSC lock-free ring buffer. Also the C ABI of the engine (`engine/include/canforge/engine_c.h`). |
| **C++ (C++20)** | Native simulation engine (`engine/`): virtual buses/ECUs, deterministic payload patterns, signal codec, statistics, recorder and replay engine; exported as `libcanforge_engine.so`. |
| **Python 3.12** | Backend (`backend/`) built with **FastAPI** + **Pydantic** (schemas) served by **Uvicorn**: REST API, WebSocket fan-out, session/replay orchestration, diagnostics service, plus the pure-Python fallback engine and a ctypes binding to the native engine. The `analytics/` package (stdlib-only runtime) provides offline analysis of exported logs. |
| **TypeScript / React / Vite** | Web dashboard (`web/`): React 19 + Vite + Tailwind CSS, Zustand stores, Recharts charts, React Router, oxlint + Vitest for quality. |
| **Flutter / Dart** | Cross-platform client (`mobile/flutter/`): Android + desktop, with on-device signal decoding and CustomPainter charts. |
| **Kotlin** | Native Android client (`mobile/android/`): Jetpack Compose UI, MVVM + StateFlow, Retrofit + OkHttp (REST + WebSocket). |

Build systems: CMake (≥ 3.16) for C/C++, pip/setuptools for Python, npm for the web
app, Gradle (8.9 wrapper) for Android, and the Flutter toolchain for the Flutter
client.

## 6. Supported Platforms

CANForge is developed and tested on Linux (Debian, x86_64, GCC 14 / CMake 4.x) and
is written to be portable:

| Component | Platforms |
|---|---|
| Protocol library & native engine (C/C++) | Any platform with a C11/C++20 compiler and CMake ≥ 3.16 — Linux, macOS, Windows (MSVC/MinGW untested in CI) |
| Backend (Python) | Any OS with Python ≥ 3.12 (Linux/macOS/Windows) |
| Web dashboard | Any modern browser (development server on Node.js ≥ 20.19) |
| Flutter client | Android, plus Flutter desktop targets (Linux/macOS/Windows) |
| Kotlin client | Android API 26+ (compileSdk 35) |

The Android clients expect the backend to be reachable on the LAN (default
`http://10.0.2.2:8000` from the Android emulator, i.e. the host loopback).

## 7. Repository Structure

```
CANForge/
├── LICENSE · NOTICE · README.md · CONTRIBUTING.md · SECURITY.md
├── CODE_OF_CONDUCT.md · THIRD_PARTY_NOTICES.md · .env.example
├── protocol/                 # C11 portable protocol library (standalone CMake)
│   ├── include/canforge/     #   public headers (frame, codec, filter, ringbuffer)
│   ├── src/                  #   implementation
│   └── tests/                #   test_protocol.c (120 assertions)
├── engine/                   # C++20 native CAN engine + C ABI + tests
│   ├── include/canforge/     #   engine headers + engine_c.h (C ABI, version 1)
│   ├── src/                  #   implementation
│   ├── tools/                #   pattern_dump — cross-language pattern vectors
│   └── tests/                #   engine / signals / replay suites
├── backend/                  # Python 3.12 FastAPI REST + WebSocket server
│   ├── canforge_backend/     #   api/ · ws/ · services/ · engine/ · schemas/ · data/
│   └── tests/                #   pytest suite (frames, signals, replay, diagnostics…)
├── analytics/                # stdlib-only Python analytics package + CLI
├── web/                      # React + Vite + TypeScript dashboard
│   └── src/                  #   pages/ · components/ · api/ · ws/ · store/ · demo/
├── mobile/flutter/           # Flutter client (Android + desktop)
│   ├── lib/                  #   models/ · services/ · state/ · screens/ · widgets/
│   └── test/                 #   unit + widget tests
├── mobile/android/           # Native Kotlin Android client (Jetpack Compose)
│   └── app/src/              #   main sources + pure-JVM unit tests
├── examples/                 # dbc/ · ecus/ · logs/ · fixtures/ · scripts/
├── docs/                     # assets/ (diagrams + screenshots) · fa/ (Persian docs)
├── scripts/                  # developer helper scripts
└── .github/                  # CI workflows · issue templates · PR template
```

## 8. Quick Start

The fastest path is the backend plus the web dashboard (two terminals, five
commands):

```bash
# Terminal 1 — backend (REST + WebSocket on http://127.0.0.1:8000)
cd backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/uvicorn canforge_backend.main:app --reload --port 8000

# Terminal 2 — web dashboard (http://localhost:5173)
cd web
npm install && npm run dev
```

Open <http://localhost:5173>, press **Start** on the dashboard (or
`curl -X POST http://localhost:8000/api/v1/simulation/start -d '{}'`) and watch
the demo vehicle's CAN traffic stream in.

The Vite dev server proxies `/api` and `/ws` to the backend on port 8000, so no
further configuration is needed. If the backend is not running, the dashboard
automatically switches to a clearly-labeled deterministic **demo mode** (amber
badge) instead of failing.

## 9. Installation

Check the prerequisites for the components you plan to use:

| Component | Prerequisite | Notes |
|---|---|---|
| Backend | Python ≥ 3.12 | Install into a virtual environment; dependencies come from `backend/pyproject.toml` (FastAPI, Uvicorn, Pydantic) |
| Web dashboard | Node.js ≥ 20.19 (or ≥ 22.12) + npm | Vite 8 requirement; the dev environment used Node 24 / npm 11 |
| Flutter client | Flutter SDK ≥ 3.5 (Dart ≥ 3.5) | Android and/or desktop toolchains enabled |
| Kotlin client | JDK 17+ and Android SDK (platform 35, build tools) | Gradle 8.9 wrapper is committed — no local Gradle install needed; device/emulator with API 26+ |
| C protocol / C++ engine | C11 + C++20 compiler (GCC 14 or Clang tested), CMake ≥ 3.16 | `ctest` ships with CMake |
| Network | Ports 8000 (backend) and 5173 (web dev server) free | The backend binds to `127.0.0.1` by default |

No other system dependencies are required: the C/C++ code uses only the standard
library, and the analytics package is Python-stdlib-only at runtime.

## 10. Running the Backend

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"          # runtime only: -e "."
.venv/bin/uvicorn canforge_backend.main:app --reload --port 8000
```

- API base: `http://127.0.0.1:8000` (interactive docs at `/docs` and `/redoc`).
- Health check: `curl http://localhost:8000/api/v1/health` — reports the active
  engine mode (`native` when `libcanforge_engine.so` was found, otherwise
  `fallback`).
- CORS is restricted to `localhost`/`127.0.0.1` origins; the server binds to
  `127.0.0.1` — it is designed for local, single-user use.

The backend reads configuration from environment variables (see
[.env.example](.env.example) for the documented set):

| Variable | Default | Meaning |
|---|---|---|
| `CANFORGE_HOST` / `CANFORGE_PORT` | `127.0.0.1` / `8000` | Bind address and port |
| `CANFORGE_ENGINE_MODE` | `auto` | `auto` (native if available, else fallback) · `native` (fail fast) · `fallback` (pure Python) |
| `CANFORGE_ENGINE_LIB` | *(searched)* | Explicit path to `libcanforge_engine.so` (by default `engine/build/` is probed) |
| `CANFORGE_PRESET` | bundled `demo_vehicle.json` | ECU/bus preset to load |
| `CANFORGE_DBC` | bundled `canforge_demo_dbc.json` | DBC-like signal database |
| `CANFORGE_FRAME_BUFFER` | `10000` | In-memory frame ring buffer size |
| `CANFORGE_WS_BATCH_MS` | `100` | WebSocket frame batching interval (ms) |
| `CANFORGE_SAMPLE_LOG` | `examples/logs/demo_session.json` | Log used by the `sample` replay source |

Run the backend test suite with `.venv/bin/pytest` (from `backend/`).

## 11. Running the Web App

```bash
cd web
npm install
npm run dev            # → http://localhost:5173
```

- The dev server proxies `/api` → `http://localhost:8000` and `/ws` →
  `ws://localhost:8000`, so simply start the backend first.
- **Live mode** is the default: every value shown comes from the backend (REST +
  WebSocket). **Demo mode** is a deterministic in-browser simulation engine used
  when the backend is unreachable or when you toggle *Demo mode* in Settings — an
  amber "demo" badge is always shown while it is active, and no random data is used.
- Other commands: `npm run lint` (oxlint), `npx vitest run` (unit tests),
  `npm run build` (type-check + production build).

The dashboard pages: Dashboard, CAN Monitor, Frame Explorer, Signal View, ECU
Monitor, Replay, Diagnostics, Statistics, Logs and Settings.

## 12. Running Flutter

```bash
cd mobile/flutter
flutter pub get
flutter run                      # choose a connected device / desktop target
```

- Start the backend first. On the Android emulator the default backend address is
  `http://10.0.2.2:8000` (host loopback); on desktop use `http://localhost:8000`.
  Change it any time in **Settings → Backend connection**.
- Quality gates: `flutter analyze` and `flutter test`.
- Screens: Dashboard, CAN Monitor, Frame Details, ECU List, Signal Monitor,
  Replay, Diagnostics, Statistics, Settings.

## 13. Running Android/Kotlin

```bash
cd mobile/android
./gradlew assembleDebug          # → app/build/outputs/apk/debug/app-debug.apk
./gradlew :app:testDebugUnitTest # pure-JVM unit tests (no device needed)
```

- Requirements: JDK 17+, Android SDK with platform 35; the committed Gradle wrapper
  (8.9) removes any local Gradle dependency.
- Default backend base URL: `http://10.0.2.2:8000` (emulator alias for the host),
  configurable in the app's Settings screen with a live health check. Cleartext
  HTTP is permitted only for `10.0.2.2`, `localhost` and `127.0.0.1`; everything
  else requires TLS.

## 14. Running C/C++

The two CMake projects build and test independently (CMake ≥ 3.16):

```bash
# C11 protocol library
cmake -S protocol -B protocol/build
cmake --build protocol/build
ctest --test-dir protocol/build --output-on-failure

# C++20 engine (links the protocol library automatically)
cmake -S engine -B engine/build
cmake --build engine/build
ctest --test-dir engine/build --output-on-failure
```

Artifacts produced by the engine build:

- `engine/build/libcanforge_engine.so` — the C ABI shared library. The backend's
  `auto` engine mode discovers it here, so building the engine upgrades the
  backend to `native` mode (verify via `GET /api/v1/health`).
- `engine/build/pattern_dump` — a small CLI that dumps reference payload vectors
  as JSON. Its committed output lives at
  `examples/fixtures/pattern_vectors.json` and the Python fallback engine is
  tested to reproduce those bytes exactly:

  ```bash
  cmake --build engine/build --target pattern_dump
  ./engine/build/pattern_dump          # JSON vectors on stdout
  ```

Sanitizer builds (recommended when touching native code):

```bash
cmake -S engine -B engine/build-asan \
  -DCMAKE_CXX_FLAGS="-fsanitize=address,undefined -g" \
  -DCMAKE_C_FLAGS="-fsanitize=address,undefined -g"
cmake --build engine/build-asan
ctest --test-dir engine/build-asan --output-on-failure
```

## 15. CAN Simulation

The bundled preset `demo_vehicle` (see
[examples/ecus/demo_vehicle.json](examples/ecus/demo_vehicle.json)) defines one
virtual bus and four virtual ECUs — the default target of
`POST /api/v1/simulation/start`:

| ECU | Base CAN ID | Pattern | Period | DLC |
|---|---|---|---|---|
| `EngineECU` | `0x100` (256) | `rpm_sweep` | 10 ms | 8 |
| `TransmissionECU` | `0x200` (512) | `counter` | 50 ms | 8 |
| `BodyECU` | `0x300` (768) | `toggle` | 200 ms | 8 |
| `InstrumentClusterECU` | `0x400` (1024) | `speed_profile` | 100 ms | 8 |

All ECUs share the bus `sim_bus_1` at **500 kbit/s**. With `t` = simulation uptime
in seconds, the deterministic payload patterns are:

| Pattern | Formula summary |
|---|---|
| `counter` | 16-bit little-endian sequence counter in bytes 0–1 (`seq & 0xFF`, `(seq >> 8) & 0xFF`), incremented per emission; remaining bytes `0x00`. |
| `rpm_sweep` | `EngineRPM` raw (u16 LE, bytes 0–1) = `(800 + 700·sin(2πt/10)) / 0.25`; coolant byte 2 = `90 + 5·sin(2πt/10)` (decoded as °C via the −40 offset); throttle byte 3 = `20 + 15·sin(2πt/3)`; rest `0x00`. |
| `toggle` | All eight bytes alternate between `0x00…00` and `0xFF…FF` on each emission. |
| `speed_profile` | `VehicleSpeed` raw (u16 LE, bytes 0–1) = `(50 + 50·sin(2πt/30)) / 0.01`; `OdometerKm` raw (u32 LE, bytes 2–5) = `(12345.6 + 0.05·t) / 0.1`; fuel byte 6 = `max(0, 75 − 0.01·t)`; byte 7 = `0`. |

The raw values map to physical values through the signal database in
[Section 16](#16-dbc-like-signal-definitions) (e.g. `EngineRPM` = raw × 0.25 rpm).
These formulas are identical in the native C++ engine and the Python fallback —
verified byte-for-byte against `examples/fixtures/pattern_vectors.json`.

You can also inject ad-hoc frames while a session runs:

```bash
curl -X POST http://localhost:8000/api/v1/frames \
  -H "Content-Type: application/json" \
  -d '{"bus":"sim_bus_1","can_id":256,"dlc":3,"data":[1,2,3],"extended":false,"direction":"tx"}'
```

Custom presets can be loaded by pointing `CANFORGE_PRESET` at your own JSON file
(buses + ECUs + periodic message descriptors, same schema as the demo preset).

## 16. DBC-like Signal Definitions

CANForge describes message layouts in a compact JSON format (see
[examples/dbc/canforge_demo_dbc.json](examples/dbc/canforge_demo_dbc.json), also
served by `GET /api/v1/signals`). The bundled database `CANForgeDemoVehicle`
defines four messages — `EngineStatus` (0x100), `TransmissionStatus` (0x200),
`BodyStatus` (0x300) and `InstrumentCluster` (0x400):

```json
{
  "can_id": 256,
  "name": "EngineStatus",
  "length": 8,
  "signals": [
    {
      "name": "EngineRPM",
      "start_bit": 0,
      "bit_length": 16,
      "byte_order": "intel",
      "is_signed": false,
      "scale": 0.25,
      "offset": 0.0,
      "minimum": 0.0,
      "maximum": 8000.0,
      "unit": "rpm"
    }
  ]
}
```

Decoding rules:

- **Value extraction** — `physical = raw × scale + offset`, where `raw` is the
  (optionally sign-extended) integer extracted from the payload bits.
- **Byte order** —
  - `intel`: little-endian; `start_bit` counts from the LSB of byte 0 upward,
    bits are contiguous.
  - `motorola`: big-endian byte order with the standard DBC bit numbering;
    `start_bit` is the MSB position and the signal descends within a byte
    (+15 across a byte boundary).
- **Range check** — when `minimum`/`maximum` are present, each decoded signal is
  flagged `in_range` (`minimum ≤ physical ≤ maximum`).

Validation rejects: `bit_length` of 0 or > 64, `start_bit + bit_length` beyond 64
(intel), unknown `byte_order`, non-numeric `scale`/`offset`, duplicate signal names
within a message, and message `length` of 0 or > 8. Decode a payload with
`POST /api/v1/signals/decode` (`{"can_id":256,"data":[16,39,0,0,0,0,0,0]}` →
message name plus per-signal raw/physical values, unit and range flag).

## 17. Logging and Replay

Every session's frames are captured into an in-memory ring buffer (default 10,000
frames — `CANFORGE_FRAME_BUFFER`), and finished sessions are kept in a session
registry.

- **Inspect** — `GET /api/v1/logs` returns the buffer occupancy and the session
  list (id, start time, duration, frame count).
- **Export** — `GET /api/v1/logs/export?format=json|csv|txt&session=current|<id>`
  returns the export as downloadable content with a suggested filename
  (`canforge_session_<id>.<ext>`); the web, Flutter and Android clients turn this
  into a file download.
- **Replay** — `POST /api/v1/simulation/replay` with
  `{"source":"sample"|"session","speed":1.0}` re-injects recorded frames with their
  original timing divided by the speed factor (0.1×–10×). The `sample` source uses
  `examples/logs/demo_session.json` when present and the current ring buffer
  otherwise; `session` targets a stored session (latest by default).
- **Control** — `POST /api/v1/simulation/replay/control` with
  `{"action":"pause"|"resume"|"stop"}` and an optional `speed` update; the response
  reports the resulting state (`running`/`paused`/`stopped`).

## 18. Diagnostics Simulation

> **Educational simulation only.** CANForge's diagnostics services are *simulated*
> UDS-style conversations with **virtual ECUs**. There is no connection to any real
> vehicle, no real diagnostic hardware, and none of this software can or should be
> used to interact with real vehicles. All identifiers are synthetic: DTC codes
> start with `CF` and VINs start with `CFSIM`.

`POST /api/v1/diagnostics/read` accepts `{"ecu":"EngineECU","service":...}` with
three services, and `POST /api/v1/diagnostics/clear` clears a virtual ECU's stored
DTCs:

| Service | Behavior |
|---|---|
| `identify` | Returns the ECU's simulated identity: name, part number (`CFG-ENG-01`), serial (`CF-SIM-0001`) and synthetic VIN (`CFSIM2026ENG0001`). |
| `read_data` | Reads a DID (required). Static DIDs `0xF190` (synthetic VIN), `0xF195` (part number) and `0xF197` (serial number) are supported by every demo ECU; dynamic DIDs return live decoded values — `0x2101` = `EngineRPM` on `EngineECU`, `0x2102` = `VehicleSpeed` on `InstrumentClusterECU`. Unknown DIDs are rejected. |
| `read_dtc` | Returns the ECU's simulated trouble codes with status and description, e.g. `CF101` *active* — "Simulated: coolant temperature above threshold" (EngineECU: CF101/CF102; TransmissionECU: CF201; BodyECU: CF301/CF302; InstrumentClusterECU: CF401). |
| `clear` (separate endpoint) | Clears all stored DTCs of the ECU and reports `cleared`/`remaining` counts. |

The diagnostics screens in all three clients surface these responses together with
a permanent "synthetic data only" notice.

## 19. API Documentation

Base URL: `http://localhost:8000`. All responses are JSON; FastAPI's default error
format (`{"detail": ...}`) applies — 422 for validation errors, 400 for semantic
errors (unknown bus/ECU/DID, …), 409 for conflicting state (e.g. starting a second
session).

### REST endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/health` | Liveness probe: version, active engine mode (`native`/`fallback`), uptime. |
| `GET` | `/api/v1/config` | Version, engine mode setting, defaults and limits. |
| `GET` | `/api/v1/buses` | Virtual buses: bitrate, ECU/frame counters, status. |
| `GET` | `/api/v1/ecus` | Virtual ECUs: bus, base CAN ID, TX/RX counters, periodic message descriptors. |
| `GET` | `/api/v1/frames` | Recent frames (newest first). Query: `limit` (1–1000, default 200), `can_id`, `direction` (`tx`/`rx`). |
| `POST` | `/api/v1/frames` | Inject a single frame (validated: ID/DLC/data ranges, `data` length = `dlc`); returns `202` with the accepted frame. |
| `GET` | `/api/v1/signals` | The loaded DBC-like signal database. |
| `POST` | `/api/v1/signals/decode` | Decode a raw payload for a known CAN ID into physical values. |
| `GET` | `/api/v1/statistics` | Totals, frames/s, bytes/s, bus utilization %, error frames, active ECUs, per-ID counts, 1 Hz history. |
| `POST` | `/api/v1/simulation/start` | Start a session from a preset (default `demo_vehicle`). |
| `POST` | `/api/v1/simulation/stop` | Stop the session; returns duration/frames/avg-fps summary. |
| `POST` | `/api/v1/simulation/replay` | Start a replay (`source`: `sample`/`session`, `speed` 0.1–10). |
| `POST` | `/api/v1/simulation/replay/control` | `pause` / `resume` / `stop` the replay (optional `speed` update). |
| `GET` | `/api/v1/logs` | Ring-buffer occupancy + session registry. |
| `GET` | `/api/v1/logs/export` | Export the current buffer or a session (`format`=`json`/`csv`/`txt`). |
| `POST` | `/api/v1/diagnostics/read` | `identify` / `read_data` (with `did`) / `read_dtc` on a virtual ECU. |
| `POST` | `/api/v1/diagnostics/clear` | Clear the stored DTCs of a virtual ECU. |

### WebSocket

`ws://localhost:8000/ws` — clients send
`{"type":"subscribe","channels":["frames","statistics","ecu_status"]}`,
`{"type":"unsubscribe","channels":[...]}` or `{"type":"ping"}`. The server pushes:

- `frames` — batched frame arrays (~100 ms, max 100 frames per batch; oldest frames
  are dropped per client if it cannot keep up),
- `statistics` — a statistics snapshot every second,
- `ecu_status` — ECU status/counters every second,
- `status` — connection/engine/simulation status on connect and on changes,
- `pong` replies to `ping` (plus `subscribed`/`unsubscribed`/`error` acknowledgements).

### Interactive docs

FastAPI's auto-generated documentation is available at
[`/docs`](http://localhost:8000/docs) (Swagger UI) and
[`/redoc`](http://localhost:8000/redoc) (ReDoc) whenever the backend is running.

## 20. Screenshots

### Dashboard

![CANForge web dashboard](docs/assets/dashboard.png)
*Dashboard — live KPIs (frames/s, total frames, active ECUs, bus utilization) with simulation start/stop control.*

### CAN Monitor

![Live CAN frame monitor](docs/assets/can-monitor.png)
*CAN Monitor — live frame stream with hex/decimal IDs, direction badges, DLC and payload, with CAN-ID and TX/RX filters.*

### Frame Explorer

![Frame explorer](docs/assets/frame-explorer.png)
*Frame Explorer — frame history with filters and raw hex payload details.*

### Signal View

![Signal decoding view](docs/assets/signal-view.png)
*Signal View — raw payloads decoded into physical values with units and in-range/out-of-range checks.*

### ECU Monitor

![ECU monitor](docs/assets/ecu-monitor.png)
*ECU Monitor — per-ECU online status, TX/RX counters and periodic message definitions.*

### Replay

![Session replay](docs/assets/replay.png)
*Replay — recorded sessions re-injected with 0.1×–10× speed and pause/resume/stop control.*

### Diagnostics

![Simulated diagnostics](docs/assets/diagnostics.png)
*Diagnostics — simulated identify / read-data / read-DTC flows against virtual ECUs (synthetic `CF*`/`CFSIM*` data only).*

### Statistics

![Bus statistics](docs/assets/statistics.png)
*Statistics — frames/s and bytes/s history, bus utilization and per-CAN-ID frame counts.*

### Logs

![Log export](docs/assets/logs.png)
*Logs — ring-buffer occupancy, session registry and JSON/CSV/TXT export.*

### Architecture diagrams

![High-level architecture diagram](docs/assets/architecture.svg)
*High-level architecture — from the C protocol layer up to the API and the three clients.*

![Frame flow diagram](docs/assets/architecture-frame-flow.svg)
*Frame flow — how a frame travels from a virtual ECU through the engine, backend and WebSocket into the clients.*

![Communication model diagram](docs/assets/architecture-communication.svg)
*Communication model — REST endpoints and WebSocket channels between backend and clients.*

## 21. Security

See [SECURITY.md](SECURITY.md) for the full policy. In short:

- CANForge is an **educational simulator** — it does not interface with physical
  vehicles and must not be used to bypass safety controls or manipulate real
  vehicles. Virtual ECUs and diagnostic services are simulations only.
- The backend is designed for local use: it binds to `127.0.0.1`, exposes no
  authentication surface, and allows CORS only for `localhost`/`127.0.0.1` origins.
- No credentials are needed to run CANForge; never commit secrets or tokens — the
  repository documents configuration through the [.env.example](.env.example)
  pattern.
- Report vulnerabilities privately via GitHub security advisories (see
  [SECURITY.md](SECURITY.md)).

## 22. Copyright

CANForge is original software created by Parsa Fathi and released under the Apache License 2.0.

Copyright © 2026 Parsa Fathi. All original source code, documentation, diagrams,
sample data, screenshots and branding in this repository are the original work of
the project's author. Third-party dependencies remain the property of their
respective authors and are used under their own licenses (see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)); third-party trademarks belong to
their respective owners and are referenced for description and compatibility only.

## 23. Third-Party Notices

CANForge builds on a number of open-source libraries (FastAPI, Pydantic, Uvicorn,
React, Vite, Recharts, Zustand, Flutter packages, AndroidX/Jetpack Compose, Kotlin
libraries and more). Their licenses, upstream sources and roles are enumerated in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## 24. License

Licensed under the [Apache License, Version 2.0](LICENSE).

```
Copyright 2026 Parsa Fathi

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0
```

## 25. Roadmap

Realistic directions for future releases (no promises, no timeline):

- **Hardware CAN interface adapters** — optional SocketCAN/USB adapter support
  behind the same engine abstraction, keeping the educational simulation the
  default and the hardware path explicitly opt-in.
- **CAN FD support** — 64-byte payloads, BRS/ESI flags and the corresponding
  engine/codec/clients updates.
- **J1939-style transport demo** — a multi-frame transport protocol demonstration
  (long-payload segmentation) with PGN/SPN-style addressing for teaching purposes.
- **DBC file import/export** — converting between CANForge's JSON signal database
  and the classic Vector `.dbc` format.
- **Session sharing** — exporting/sharing complete simulation sessions (preset +
  log + signal database) so classrooms can distribute reproducible exercises.

## 26. Contributing

Contributions are welcome! Read [CONTRIBUTING.md](CONTRIBUTING.md) for the
development setup per component, coding standards, testing requirements, commit
conventions and the pull-request checklist, and
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for our community standards.

## 27. Known Limitations

Honest, verified limits of the current release:

- **Simulation only** — there is no support for physical CAN hardware of any kind;
  all buses, ECUs and frames exist purely in software.
- **Educational diagnostics** — the diagnostics services are simulations of virtual
  ECUs with synthetic data (`CF*` DTC codes, `CFSIM*` VINs). This is not a UDS
  implementation against real hardware and cannot interact with real vehicles.
- **Mobile clients are not emulator-tested in the primary development
  environment** — the Flutter and Kotlin clients are validated through static
  analysis, unit tests and CI rather than on running emulators/devices.
- **Native engine binding requires the shared library** — the C++ engine is used
  only after `cmake` builds `libcanforge_engine.so`; otherwise the backend
  transparently falls back to the pure-Python engine (reported by
  `GET /api/v1/health`). `CANFORGE_ENGINE_MODE=native` makes the missing library a
  hard failure instead.
- **Single simulation session** — only one session can run at a time; a second
  `simulation/start` returns `409 Conflict`.
- **In-memory logging only** — frames are kept in a ring buffer (default 10,000)
  and exported on demand; there is no persistent database.
- **Single-user, local design** — no authentication and no TLS; the backend binds
  to `127.0.0.1` and permits CORS only for local origins. Do not expose it to
  untrusted networks.
- **Signal layouts** — contiguous bit layouts in intel or motorola numbering are
  supported; non-contiguous or multiplexed signals (occasionally found in real DBC
  databases) are not, and classic `.dbc` files are not imported (see the roadmap).
- **Classic CAN only** — frames carry 0–8 byte payloads (CAN 2.0A/B); CAN FD is
  not supported yet.
