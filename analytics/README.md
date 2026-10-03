# CANForge Analytics

Offline analytics, signal decoding and anomaly detection for
[CANForge](https://github.com/ParsaFathii/CANForge) CAN bus session logs.

CANForge is an educational automotive CAN bus simulator, analyzer and
diagnostics laboratory. This package analyzes **synthetic simulation data
only** — it never interacts with a real vehicle.

- **License:** Apache-2.0
- **Copyright:** © 2026 Parsa Fathi
- **Python:** 3.12+ — **stdlib only**, no runtime dependencies

## What it does

`canforge-analytics` reads the session exports written by the CANForge backend
(`GET /api/v1/logs/export`) and produces deterministic reports:

| Capability | Details |
|---|---|
| **Loaders** | JSON (`{"frames": [...]}` document), JSONL (one FRAME per line), CSV (`timestamp,channel,direction,can_id,dlc,data_hex`) and TXT line formats — exactly as written by `backend/canforge_backend/services/log_store.py`. Malformed lines are skipped with collected warnings; an empty file is a valid empty session. |
| **Signal decoding** | DBC-like JSON databases with the exact backend semantics: `intel` (little-endian, start bit = LSB position) and `motorola` (standard DBC sawtooth, start bit = MSB), sign extension, `physical = raw * scale + offset`, `in_range` against optional min/max. |
| **Statistics** | Total frames, duration, frames/s, bytes/s, per-CAN-ID counts (top-N), payload byte statistics per ID and byte position, DLC distribution, tx/rx counts, error-frame count, and per-signal physical min/max/mean/last. |
| **Time series** | 1-second bucket aggregation (frames, bytes, distinct IDs — empty buckets included) and per-CAN-ID inter-arrival gaps. |
| **Anomalies** | Documented heuristics, each finding carries evidence, severity and a human explanation. Nothing is invented: a clean session yields an empty list. |
| **Reports** | Markdown (default), JSON summary and CSV per-ID table — all deterministic. |

### Anomaly heuristics

1. **periodic_gap** (warning) — for CAN IDs with an expected period (from an
   ECU preset such as `examples/ecus/demo_vehicle.json`): fires when the p95
   inter-arrival gap **or** the maximum gap exceeds 2.5× the expected period
   (p95 catches sustained jitter, the max gap catches a single transmitter
   outage; at least 3 gaps are required).
2. **error_frame** (critical) — the log contains frames with
   `flags.error == true` (bus fault events).
3. **id_disappearance** (warning) — a CAN ID active in the first half of the
   session that never appears in the second half (error frames excluded).
4. **burst** (warning) — a 1-second bucket whose frame count exceeds 3× the
   mean bucket rate across the whole session span.

> Note: the CSV and TXT exports carry no frame flags, so error frames cannot
> be recognized in those formats — a documented limitation of the backend
> export (JSON/JSONL keep `flags.error`).

## Installation

```bash
cd analytics
python3 -m pip install -e .          # or: --break-system-packages -e . (PEP 668 systems)
```

Development extras: `python3 -m pip install -e ".[dev]"` (pytest, ruff).

## CLI usage

Full analysis of a session log (Markdown to stdout by default):

```bash
canforge-analytics analyze --input tests/fixtures/demo_5s.jsonl \
    --dbc ../examples/dbc/canforge_demo_dbc.json \
    --preset ../examples/ecus/demo_vehicle.json
```

Options:

| Option | Description |
|---|---|
| `--input FILE` | Session log: `.jsonl`, `.json`, `.csv` (or `.txt`) |
| `--dbc FILE` | DBC-like signal database JSON (enables the Signals section) |
| `--preset FILE` | ECU preset JSON (expected periods for periodic-gap checks) |
| `--format` | `markdown` (default), `json` or `csv` (per-ID table) |
| `--output FILE` | Write the report to a file instead of stdout |

Per-CAN-ID table only:

```bash
canforge-analytics ids --input tests/fixtures/demo_5s.jsonl
```

```
can_id,can_id_hex,frames,share_pct,bytes,tx,rx,error,first_timestamp,last_timestamp
256,0x100,500,74.07,4000,500,0,0,1700000000.000,1700000004.990
512,0x200,100,14.81,800,100,0,0,1700000000.000,1700000004.950
768,0x300,25,3.70,200,25,0,0,1700000000.000,1700000004.800
1024,0x400,50,7.41,400,50,0,0,1700000000.000,1700000004.900
```

JSON summary (machine-readable, deterministic key order):

```bash
canforge-analytics analyze --input session.jsonl --format json
```

Exit codes: `0` success, `1` file-format error (missing file, bad log
format, invalid DBC/preset), `2` usage error.

You can also run the package as a module: `python3 -m canforge_analytics ...`.

## Python API

```python
from canforge_analytics import (
    SignalDatabase, analyze, detect_anomalies, load_preset, load_session, render,
)

session = load_session("session.jsonl")            # or .json / .csv / .txt
database = SignalDatabase.from_file("canforge_demo_dbc.json")
preset = load_preset("demo_vehicle.json")

analysis = analyze(session, database, preset.periods, preset.name)
print(render(analysis, "markdown"))                # or "json" / "csv"

for anomaly in detect_anomalies(session, preset.periods):
    print(anomaly.kind, anomaly.severity, anomaly.evidence)
```

Core modules: `loader` (sessions + presets), `decode` (DBC-like database),
`stats`, `timeseries`, `anomalies`, `report`, `cli`.

## Test fixtures

`tests/fixtures/make_fixtures.py` deterministically regenerates the synthetic
session files used by the test suite (no randomness):

- `demo_5s.jsonl` / `demo_5s.json` / `demo_5s.csv` — 5 seconds of demo-vehicle
  traffic: `0x100` rpm_sweep @ 10 ms, `0x200` counter @ 50 ms, `0x300` toggle
  @ 200 ms, `0x400` speed_profile @ 100 ms (675 frames).
- `demo_anomaly.jsonl` / `demo_anomaly.csv` — the same traffic with one error
  frame and a deliberate 1.5 s gap in the `0x400` periodic stream.

```bash
python3 tests/fixtures/make_fixtures.py
```

## Development

```bash
cd analytics
python3 -m pytest tests -q     # run the test suite
python3 -m ruff check .        # lint (line length 100, target py312)
```
