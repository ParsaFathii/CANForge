# CANForge Protocol Layer (C11)

> CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
> Copyright © 2026 Parsa Fathi — Apache-2.0

Portable, dependency-free C11 library that defines the CANForge CAN frame model,
wire serialization, acceptance filters and a lock-free frame ring buffer.
It compiles independently of every other CANForge component and is the shared
foundation of the C++ engine.

## Modules

| Header | Responsibility |
|---|---|
| `canforge/frame.h` | `cf_frame_t` model, validation, wire-bit estimation |
| `canforge/codec.h` | CFW v1 binary encode/decode (24-byte records with XOR checksum) |
| `canforge/filter.h` | hardware-style acceptance filters (id/mask) and filter sets |
| `canforge/ringbuffer.h` | single-producer/single-consumer lock-free frame buffer |
| `canforge/canforge.h` | umbrella header |

## Build & test

```bash
cmake -S protocol -B protocol/build
cmake --build protocol/build
ctest --test-dir protocol/build --output-on-failure
```

Requirements: any C11 compiler and CMake ≥ 3.16 (GCC/Clang tested).

## Example

```c
#include "canforge/canforge.h"

cf_frame_t frame;
uint8_t payload[3] = {0x01, 0x02, 0x03};
cf_frame_init(&frame, 0x100, 3, payload, 0, 0, CF_DIR_TX, 0);

if (cf_frame_validate(&frame) == CF_OK) {
    uint8_t wire[CANFORGE_WIRE_SIZE];
    cf_encode_frame(&frame, wire, sizeof(wire), NULL);
}
```

Sanitizer run (development):

```bash
cmake -S protocol -B protocol/build-asan -DCMAKE_C_FLAGS="-fsanitize=address,undefined -g"
cmake --build protocol/build-asan
ctest --test-dir protocol/build-asan --output-on-failure
```
