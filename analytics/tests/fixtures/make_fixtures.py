# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Deterministic fixture generator for the analytics test suite.

Generates 5 seconds of synthetic demo-vehicle traffic using the EXACT payload
pattern formulas from the shared worklog contract (mirroring the backend
fallback engine and the C++ engine):

- 0x100 EngineStatus        rpm_sweep     every 10 ms  (500 frames)
- 0x200 TransmissionStatus  counter       every 50 ms  (100 frames)
- 0x300 BodyStatus          toggle        every 200 ms (25 frames)
- 0x400 InstrumentCluster   speed_profile every 100 ms (50 frames)

Output files (written next to this script):

- ``demo_5s.jsonl``      clean session, one FRAME JSON object per line
- ``demo_5s.json``       clean session, backend JSON export document
- ``demo_5s.csv``        clean session, backend CSV export
- ``demo_anomaly.jsonl`` anomaly variant: one error frame + a deliberate
                         1.5 s gap in the 0x400 periodic traffic
- ``demo_anomaly.csv``   the same anomaly variant as CSV (note: the CSV export
                         format cannot carry the error flag)

Everything is deterministic: fixed epoch base, fixed schedule, no random
module, rounding is half-away-from-zero like C ``round()``.

Run: ``python3 tests/fixtures/make_fixtures.py``
"""

from __future__ import annotations

import csv
import io
import json
import math
from pathlib import Path

BASE_TIME = 1700000000.0
SESSION_SECONDS = 5.0
MAX_DLC = 8

# (can_id, period in seconds, pattern) — periods from examples/ecus/demo_vehicle.json
SCHEDULE: tuple[tuple[int, float, str], ...] = (
    (0x100, 0.010, "rpm_sweep"),
    (0x200, 0.050, "counter"),
    (0x300, 0.200, "toggle"),
    (0x400, 0.100, "speed_profile"),
)

# Anomaly variant: 0x400 emissions inside [GAP_START, GAP_END) are dropped,
# producing an exact 1.5 s hole (last kept emission at 1.9 s, next at 3.4 s).
GAP_CAN_ID = 0x400
GAP_START = 2.0
GAP_END = 3.4


def round_half_away(x: float) -> int:
    """Round to the nearest integer, halves away from zero (C round())."""
    if x >= 0.0:
        return math.floor(x + 0.5)
    return -math.floor(-x + 0.5)


def counter_pattern(seq: int) -> list[int]:
    """counter: data[0]=seq&0xFF, data[1]=(seq>>8)&0xFF, rest 0x00."""
    data = [0] * MAX_DLC
    data[0] = seq & 0xFF
    data[1] = (seq >> 8) & 0xFF
    return data


def toggle_pattern(seq: int) -> list[int]:
    """toggle: all bytes 0x00, then all 0xFF, alternating each emission."""
    value = 0x00 if seq % 2 == 0 else 0xFF
    return [value] * MAX_DLC


def rpm_sweep_pattern(t: float) -> list[int]:
    """rpm_sweep: u16 RPM bytes 0-1, s8 coolant byte 2, u8 throttle byte 3."""
    data = [0] * MAX_DLC
    rpm_raw = round_half_away((800.0 + 700.0 * math.sin(2.0 * math.pi * t / 10.0)) / 0.25)
    data[0] = rpm_raw & 0xFF
    data[1] = (rpm_raw >> 8) & 0xFF
    coolant = 90 + round_half_away(5.0 * math.sin(2.0 * math.pi * t / 10.0))
    data[2] = coolant & 0xFF
    throttle = 20 + round_half_away(15.0 * math.sin(2.0 * math.pi * t / 3.0))
    data[3] = throttle & 0xFF
    return data


def speed_profile_pattern(t: float) -> list[int]:
    """speed_profile: u16 speed bytes 0-1, u32 odometer bytes 2-5, fuel byte 6."""
    data = [0] * MAX_DLC
    speed_kmh = 50.0 + 50.0 * math.sin(2.0 * math.pi * t / 30.0)
    speed_raw = round_half_away(speed_kmh / 0.01)
    data[0] = speed_raw & 0xFF
    data[1] = (speed_raw >> 8) & 0xFF
    odo_km = 12345.6 + t * 0.05
    odo_raw = round_half_away(odo_km / 0.1)
    data[2] = odo_raw & 0xFF
    data[3] = (odo_raw >> 8) & 0xFF
    data[4] = (odo_raw >> 16) & 0xFF
    data[5] = (odo_raw >> 24) & 0xFF
    fuel = round_half_away(max(0.0, 75.0 - t * 0.01))
    data[6] = fuel & 0xFF
    data[7] = 0x00
    return data


PATTERN_FUNCTIONS = {
    "counter": lambda t, seq: counter_pattern(seq),
    "toggle": lambda t, seq: toggle_pattern(seq),
    "rpm_sweep": lambda t, seq: rpm_sweep_pattern(t),
    "speed_profile": lambda t, seq: speed_profile_pattern(t),
}


def frame_dict(
    timestamp: float,
    can_id: int,
    dlc: int,
    data: list[int],
    direction: str = "tx",
    channel: int = 0,
    extended: bool = False,
    rtr: bool = False,
    error: bool = False,
) -> dict[str, object]:
    """Build a FRAME dict in the exact contract key order (FrameOut shape)."""
    return {
        "can_id": can_id,
        "can_id_hex": f"0x{can_id:x}",
        "extended": extended,
        "dlc": dlc,
        "data": data,
        "data_hex": " ".join(f"{byte:02X}" for byte in data),
        "timestamp": round(timestamp, 3),
        "channel": channel,
        "direction": direction,
        "flags": {"rtr": rtr, "error": error},
    }


def build_frames(
    gap: tuple[int, float, float] | None = None,
    error_frame: bool = False,
) -> list[dict[str, object]]:
    """Build the session frames sorted by (timestamp, can_id).

    ``gap`` = (can_id, start_s, end_s): emissions of that CAN ID with
    ``start_s <= t < end_s`` are dropped (a transmitter outage).  ``seq``
    counts kept emissions only, exactly like a stalled periodic transmitter.
    """
    frames: list[dict[str, object]] = []
    for can_id, period_s, pattern in SCHEDULE:
        seq = 0
        t = 0.0
        while t < SESSION_SECONDS:
            if gap is not None and gap[0] == can_id and gap[1] <= t < gap[2]:
                t = round(t + period_s, 6)
                continue
            data = PATTERN_FUNCTIONS[pattern](t, seq)
            frames.append(frame_dict(round(BASE_TIME + t, 3), can_id, MAX_DLC, data))
            seq += 1
            t = round(t + period_s, 6)
    if error_frame:
        # One bus-fault event: error flag set, empty payload, rx direction.
        frames.append(
            frame_dict(
                round(BASE_TIME + 1.25, 3),
                0x000,
                0,
                [],
                direction="rx",
                error=True,
            )
        )
    frames.sort(key=lambda frame: (frame["timestamp"], frame["can_id"]))
    return frames


def render_jsonl(frames: list[dict[str, object]]) -> str:
    """One FRAME object per line (line-delimited backend JSON shape)."""
    return "".join(json.dumps(frame) + "\n" for frame in frames)


def render_json(frames: list[dict[str, object]]) -> str:
    """Backend JSON export document: {"frames": [...]} with indent 2."""
    return json.dumps({"frames": frames}, indent=2) + "\n"


def render_csv(frames: list[dict[str, object]]) -> str:
    """Backend CSV export: header + one row per frame."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["timestamp", "channel", "direction", "can_id", "dlc", "data_hex"])
    for frame in frames:
        data = frame["data"]
        assert isinstance(data, list)
        writer.writerow(
            [
                f"{frame['timestamp']:.3f}",
                frame["channel"],
                frame["direction"],
                frame["can_id"],
                frame["dlc"],
                " ".join(f"{byte:02X}" for byte in data[: frame["dlc"]]),
            ]
        )
    return buffer.getvalue()


def main() -> None:
    """Write all fixture files next to this script."""
    out_dir = Path(__file__).resolve().parent
    clean = build_frames()
    anomaly = build_frames(gap=(GAP_CAN_ID, GAP_START, GAP_END), error_frame=True)

    (out_dir / "demo_5s.jsonl").write_text(render_jsonl(clean), encoding="utf-8")
    (out_dir / "demo_5s.json").write_text(render_json(clean), encoding="utf-8")
    (out_dir / "demo_5s.csv").write_text(render_csv(clean), encoding="utf-8")
    (out_dir / "demo_anomaly.jsonl").write_text(render_jsonl(anomaly), encoding="utf-8")
    (out_dir / "demo_anomaly.csv").write_text(render_csv(anomaly), encoding="utf-8")

    counts: dict[int, int] = {}
    for frame in clean:
        can_id = frame["can_id"]
        assert isinstance(can_id, int)
        counts[can_id] = counts.get(can_id, 0) + 1
    anomaly_counts: dict[int, int] = {}
    for frame in anomaly:
        can_id = frame["can_id"]
        assert isinstance(can_id, int)
        anomaly_counts[can_id] = anomaly_counts.get(can_id, 0) + 1
    print(f"demo_5s:      {len(clean)} frames, per-ID {counts}")
    print(f"demo_anomaly: {len(anomaly)} frames, per-ID {anomaly_counts}")


if __name__ == "__main__":
    main()
