<!-- CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory — Copyright © 2026 Parsa Fathi — SPDX-License-Identifier: Apache-2.0 -->

# CANForge Backend

FastAPI + Pydantic v2 backend that drives the CANForge simulation: REST API,
WebSocket live streams, session management, signal decoding, replay and the
simulated diagnostics services. When the native C++ engine shared library is
available it is loaded through a `ctypes` bridge (`engine/native.py`,
mode `native`); otherwise a byte-compatible pure-Python engine is used
(mode `fallback`). See the repository [README](../README.md) for the full
architecture.

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e "backend[dev]"
uvicorn canforge_backend.main:app --reload --port 8000
```

Interactive API docs: <http://127.0.0.1:8000/docs> (OpenAPI).

## Tests

```bash
python3 -m pytest tests -q
python3 -m ruff check .
```

The native binding tests exercise the real C++ engine — build it first:

```bash
cmake -S engine -B engine/build && cmake --build engine/build -j
```

## Environment variables

See [.env.example](../.env.example) — `CANFORGE_ENGINE_MODE`,
`CANFORGE_ENGINE_LIB`, `CANFORGE_PRESET`, `CANFORGE_DBC`,
`CANFORGE_FRAME_BUFFER`, `CANFORGE_WS_BATCH_MS`, `CANFORGE_SAMPLE_LOG`.

CANForge is an **educational simulator**: all diagnostic responses are
synthetic (DTC codes start with `CF`, VINs with `CFSIM`) and the system never
connects to a physical vehicle.
