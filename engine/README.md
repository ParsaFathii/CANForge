# CANForge Native Engine

C++20 engine of the CANForge **educational** CAN bus simulator. The engine
models virtual buses, virtual ECUs, payload patterns, statistics, recording
and replay entirely in software. **All ECUs and buses are simulation
components — nothing in this library talks to real vehicle hardware.**

The engine is built on top of the portable C11 protocol layer
(`../protocol`, `canforge_protocol`): frame representation/validation
(`cf_frame_t`), CFW v1 serialization and id/mask acceptance filters all come
from there.

## Components

| Header | Component | Purpose |
|---|---|---|
| `canforge/can_frame.hpp` | `CanFrame` | Thin value type around `cf_frame_t` + `hex_id()` / `hex_data()` / CFW encode/decode / wire bits |
| `canforge/can_bus.hpp` | `CanBus` | Simulated bus: routes each transmitted frame to other ECUs, channels and the frame hook; responder cascade with a safety cap |
| `canforge/can_channel.hpp` | `CanChannel` | Named observation tap with thread-safe subscriber list and optional filter |
| `canforge/can_filter.hpp` | `CanFilter` | Fluent wrapper around `cf_filter_set_t` (id/mask, ALL/ANY mode) |
| `canforge/virtual_ecu.hpp` | `VirtualECU` | Simulated ECU: periodic pattern transmissions + responder rules, tx/rx counters |
| `canforge/patterns.hpp` | `cf_pattern_generate` | Deterministic payload patterns: `counter`, `rpm_sweep`, `toggle`, `speed_profile` |
| `canforge/signal_codec.hpp` | `SignalDecoder` / `SignalEncoder` | DBC-style intel/motorola signal decode & encode (physical = raw × scale + offset) |
| `canforge/can_recorder.hpp` | `CanRecorder` | Bounded frame buffer (default 10000) with JSON / CSV / TXT export |
| `canforge/can_replay_engine.hpp` | `CanReplayEngine` | Replays recorded frames at a speed multiplier; deterministic `step()` and real-time modes; pause/resume/stop |
| `canforge/statistics_engine.hpp` | `StatisticsEngine` | Total/error frames, sliding 1 s fps + bytes/s, bus utilization, per-id counts, 1 Hz history (last 600) |
| `canforge/engine.hpp` | `Engine` | Facade owning buses/ECUs/recorder/statistics; deterministic `step()`, `std::jthread` background ticking, global frame callback |
| `canforge/engine_c.h` | C ABI | `extern "C"` surface of `libcanforge_engine.so` (ABI version 1) for Python ctypes and other bindings |

### Deterministic behavior

* Periodic frames get `timestamp_ns = now_ms * 1'000'000` in step mode —
  identical on every run. No random data is used anywhere.
* Payload patterns are pure functions of `(t, seq)`; the `pattern_dump`
  tool dumps reference vectors to
  `examples/fixtures/pattern_vectors.json` so the Python fallback engine can
  be verified byte-for-byte against the native engine.

## Build & test

```bash
export PATH="/home/z/sdks/pipvenv/bin:$PATH"   # cmake/ctest location in this environment
cmake -S engine -B engine/build
cmake --build engine/build -j2
ctest --test-dir engine/build --output-on-failure

# sanitizers
cmake -S engine -B engine/build-asan \
  -DCMAKE_CXX_FLAGS="-fsanitize=address,undefined -g" \
  -DCMAKE_C_FLAGS="-fsanitize=address,undefined -g"
cmake --build engine/build-asan -j2
ctest --test-dir engine/build-asan --output-on-failure

# cross-language pattern vectors
./engine/build/pattern_dump > examples/fixtures/pattern_vectors.json
```

Artifacts: `engine/build/libcanforge_engine.so` (C ABI shared library),
`engine/build/pattern_dump` (vector dump CLI). CMake options:
`CANFORGE_BUILD_TESTS` (default ON), `CANFORGE_BUILD_SHARED` (default ON).

## C ABI in one breath

```c
#include "canforge/engine_c.h"

cf_engine *e = cf_engine_create();
cf_engine_add_bus(e, "sim_bus_1", 500000);
cf_engine_add_ecu(e, "sim_bus_1", "EngineECU", 0x100);
cf_engine_ecu_add_periodic(e, "EngineECU", 0x100, 8, 10, "rpm_sweep");
cf_engine_set_callback(e, my_callback, user_data); /* cf_frame_t* + bus name */
cf_engine_step(e, 100);          /* deterministic tick, returns emitted count */
cf_engine_stats_snapshot(e, &stats);
cf_engine_destroy(e);
```

All functions return `0` on success or a negative `cf_status_t` code on
error. See `include/canforge/engine_c.h` for the full contract.

## Simulation notice

CANForge is a laboratory for learning CAN concepts (framing, arbitration
load, signal encoding, diagnostics flows). ECUs named `EngineECU`,
`TransmissionECU`, … are **fictional actors of a synthetic demo vehicle**,
and all DTC/VIN-like data is synthetic (`CF*` codes, `CFSIM*` VINs).
