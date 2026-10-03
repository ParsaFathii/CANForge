# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Deterministic payload pattern generators.

These pure functions implement the EXACT formulas from the shared worklog
contract. They must stay byte-identical to the C++ engine implementation
(verified against examples/fixtures/pattern_vectors.json).

- ``t``   = engine/simulation uptime in seconds (float, double precision)
- ``seq`` = per-message emission counter (starts at 0)

Rounding is half-away-from-zero (C ``round()`` semantics); for non-negative
values this equals ``floor(x + 0.5)``.
"""

from __future__ import annotations

import math

PATTERNS = ("counter", "rpm_sweep", "toggle", "speed_profile")
MAX_DLC_BYTES = 8


def round_half_away(x: float) -> int:
    """Round to the nearest integer, halves away from zero (C round())."""
    if x >= 0.0:
        return math.floor(x + 0.5)
    return -math.floor(-x + 0.5)


def counter_pattern(seq: int) -> bytes:
    """counter: data[0]=seq&0xFF, data[1]=(seq>>8)&0xFF, rest 0x00."""
    data = bytearray(MAX_DLC_BYTES)
    data[0] = seq & 0xFF
    data[1] = (seq >> 8) & 0xFF
    return bytes(data)


def toggle_pattern(seq: int) -> bytes:
    """toggle: all bytes 0x00, then all 0xFF, alternating each emission."""
    value = 0x00 if seq % 2 == 0 else 0xFF
    return bytes([value] * MAX_DLC_BYTES)


def rpm_sweep_pattern(t: float) -> bytes:
    """rpm_sweep (EngineStatus 0x100 layout).

    - bytes 0-1 (u16, intel): raw RPM = round((800 + 700*sin(2*pi*t/10)) / 0.25)
    - byte 2 (s8): coolant    = 90 + round(5*sin(2*pi*t/10))
    - byte 3 (u8): throttle   = 20 + round(15*sin(2*pi*t/3))
    - bytes 4-7: 0x00
    """
    data = bytearray(MAX_DLC_BYTES)
    rpm_raw = round_half_away((800.0 + 700.0 * math.sin(2.0 * math.pi * t / 10.0)) / 0.25)
    data[0] = rpm_raw & 0xFF
    data[1] = (rpm_raw >> 8) & 0xFF
    coolant = 90 + round_half_away(5.0 * math.sin(2.0 * math.pi * t / 10.0))
    data[2] = coolant & 0xFF
    throttle = 20 + round_half_away(15.0 * math.sin(2.0 * math.pi * t / 3.0))
    data[3] = throttle & 0xFF
    return bytes(data)


def speed_profile_pattern(t: float) -> bytes:
    """speed_profile (InstrumentCluster 0x400 layout).

    - bytes 0-1 (u16, intel): speed raw = round((50 + 50*sin(2*pi*t/30)) / 0.01)
    - bytes 2-5 (u32, intel): odometer raw = round((12345.6 + t*0.05) / 0.1)
    - byte 6 (u8): fuel = round(max(0, 75 - t*0.01))
    - byte 7: 0x00
    """
    data = bytearray(MAX_DLC_BYTES)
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
    return bytes(data)


def generate(pattern: str, t: float, seq: int) -> bytes:
    """Dispatch to the pattern generator; unknown patterns raise ValueError."""
    if pattern == "counter":
        return counter_pattern(seq)
    if pattern == "toggle":
        return toggle_pattern(seq)
    if pattern == "rpm_sweep":
        return rpm_sweep_pattern(t)
    if pattern == "speed_profile":
        return speed_profile_pattern(t)
    raise ValueError(f"unknown pattern: {pattern!r} (expected one of {PATTERNS})")
