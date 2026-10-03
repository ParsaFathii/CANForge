# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Pattern generator tests.

When the cross-language fixture examples/fixtures/pattern_vectors.json exists
(written by the C++ engine's pattern_dump tool), every vector is asserted
byte-identical against the pure-Python implementation. The file is produced by
a parallel agent, so the test skips cleanly while it is absent.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from canforge_backend.engine.patterns import (
    counter_pattern,
    generate,
    rpm_sweep_pattern,
    speed_profile_pattern,
    toggle_pattern,
)

VECTORS_PATH = (
    Path(__file__).resolve().parents[2] / "examples" / "fixtures" / "pattern_vectors.json"
)


def test_counter_pattern_formula() -> None:
    """counter: data[0]=seq&0xFF, data[1]=(seq>>8)&0xFF, rest zero."""
    assert list(counter_pattern(0)) == [0, 0, 0, 0, 0, 0, 0, 0]
    assert list(counter_pattern(1)) == [1, 0, 0, 0, 0, 0, 0, 0]
    assert list(counter_pattern(255)) == [255, 0, 0, 0, 0, 0, 0, 0]
    assert list(counter_pattern(256)) == [0, 1, 0, 0, 0, 0, 0, 0]
    assert list(counter_pattern(0x1AB)) == [0xAB, 0x01, 0, 0, 0, 0, 0, 0]
    assert list(counter_pattern(0x12345)) == [0x45, 0x23, 0, 0, 0, 0, 0, 0]


def test_toggle_pattern_formula() -> None:
    """toggle: all 0x00, then all 0xFF, alternating each emission."""
    assert list(toggle_pattern(0)) == [0] * 8
    assert list(toggle_pattern(1)) == [0xFF] * 8
    assert list(toggle_pattern(2)) == [0] * 8
    assert list(toggle_pattern(3)) == [0xFF] * 8
    assert list(toggle_pattern(41)) == [0xFF] * 8
    assert list(toggle_pattern(42)) == [0] * 8


def test_rpm_sweep_known_values() -> None:
    """rpm_sweep at t=0: raw 3200 (800 rpm), coolant 90, throttle 20."""
    assert list(rpm_sweep_pattern(0.0)) == [0x80, 0x0C, 90, 20, 0, 0, 0, 0]


def test_speed_profile_known_values() -> None:
    """speed_profile at t=0: 50 km/h raw 5000, odo raw 123456, fuel 75."""
    assert list(speed_profile_pattern(0.0)) == [0x88, 0x13, 0x40, 0xE2, 0x01, 0x00, 75, 0]


def test_generate_dispatch_and_unknown() -> None:
    """generate dispatches by name; unknown patterns raise ValueError."""
    assert generate("counter", 0.0, 5) == counter_pattern(5)
    assert generate("toggle", 9.9, 4) == toggle_pattern(4)
    assert generate("rpm_sweep", 1.5, 7) == rpm_sweep_pattern(1.5)
    assert generate("speed_profile", 2.0, 7) == speed_profile_pattern(2.0)
    with pytest.raises(ValueError, match="unknown pattern"):
        generate("warp_drive", 0.0, 0)


def test_rounding_is_half_away_from_zero() -> None:
    """Rounding follows C round() semantics (halves away from zero)."""
    from canforge_backend.engine.patterns import round_half_away

    assert round_half_away(0.5) == 1
    assert round_half_away(1.5) == 2
    assert round_half_away(2.5) == 3
    assert round_half_away(-0.5) == -1
    assert round_half_away(-2.5) == -3
    assert round_half_away(2.4) == 2
    assert round_half_away(-2.4) == -2


def test_cross_language_pattern_vectors() -> None:
    """Byte-exact comparison with the C++ engine pattern_dump vectors."""
    if not VECTORS_PATH.is_file():
        pytest.skip("pattern vectors not generated yet (examples/fixtures/pattern_vectors.json)")

    document = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = document.get("vectors", document if isinstance(document, list) else [])
    assert vectors, "pattern vector file contains no vectors"

    checked = 0
    for vector in vectors:
        pattern = vector["pattern"]
        for sample in vector["samples"]:
            t = float(sample["t"])
            seq = int(sample.get("seq", 0))
            expected = list(sample["data"])
            assert len(expected) == 8, f"{pattern} t={t} seq={seq}: expected 8 bytes"
            if pattern == "counter":
                actual = list(counter_pattern(seq))
            elif pattern == "toggle":
                actual = list(toggle_pattern(seq))
            elif pattern == "rpm_sweep":
                actual = list(rpm_sweep_pattern(t))
            elif pattern == "speed_profile":
                actual = list(speed_profile_pattern(t))
            else:  # pragma: no cover - fixture contract violation
                raise AssertionError(f"unknown pattern in fixture: {pattern!r}")
            assert actual == expected, (
                f"{pattern} mismatch at t={t} seq={seq}: python={actual} fixture={expected}"
            )
            checked += 1
    assert checked >= 40  # 4 patterns x 10 samples
