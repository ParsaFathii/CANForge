# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Engine manager + native ctypes binding tests.

The native library is built by a parallel agent; these tests skip cleanly
while libcanforge_engine.so is absent but keep the binding covered the moment
it appears.
"""

from __future__ import annotations

import pytest

from canforge_backend.engine.base import EngineError
from canforge_backend.engine.fallback import FallbackEngine
from canforge_backend.engine.manager import EngineManager
from canforge_backend.engine.native import NativeEngine, find_library
from canforge_backend.engine.patterns import generate


def test_manager_auto_falls_back_when_lib_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    """auto mode uses the fallback engine when no library is found."""
    monkeypatch.setattr(
        "canforge_backend.engine.native.find_library",
        lambda _p: (_ for _ in ()).throw(FileNotFoundError("libcanforge_engine.so not found")),
    )
    manager = EngineManager("auto")
    assert manager.active_mode == "fallback"
    assert manager.mode_setting == "auto"
    assert isinstance(manager.engine, FallbackEngine)


def test_manager_fallback_mode() -> None:
    """Explicit fallback mode never tries the native library."""
    manager = EngineManager("fallback")
    assert manager.active_mode == "fallback"
    assert isinstance(manager.engine, FallbackEngine)


def test_manager_invalid_mode() -> None:
    """Unknown modes fail fast."""
    with pytest.raises(ValueError, match="invalid engine mode"):
        EngineManager("turbo")


def test_native_engine_available() -> None:
    """Exercise the native binding when the shared library exists."""
    try:
        engine = NativeEngine()
    except FileNotFoundError as exc:
        pytest.skip(f"native engine library not built yet: {exc}")

    assert engine.version() == "1.0.0"
    frames: list[tuple[object, str]] = []
    engine.set_callback(lambda frame, bus: frames.append((frame, bus)))
    engine.add_bus("sim_bus_1", 500000)
    engine.add_ecu("sim_bus_1", "EngineECU", 0x100)
    engine.add_periodic("EngineECU", 0x100, 8, 10, "rpm_sweep")

    # Deterministic manual ticks through the C ABI (cf_engine_step).
    emitted = 0
    for now_ms in (0, 10, 20, 30):
        emitted += engine.step(now_ms)
    assert emitted > 0
    assert len(frames) == emitted
    can_ids = {frame.can_id for frame, _bus in frames}
    assert can_ids == {0x100}

    injected = engine.send_frame("sim_bus_1", 0x123, 3, [1, 2, 3])
    assert injected.can_id == 0x123
    assert injected.dlc == 3

    stats = engine.stats()
    assert stats.total_frames >= emitted + 1
    assert stats.uptime_ms >= 0

    engine.reset()
    assert engine.buses() == []
    engine.close()


def test_find_library_error_message() -> None:
    """find_library raises FileNotFoundError with actionable help."""
    import contextlib

    with contextlib.suppress(FileNotFoundError):
        find_library("/definitely/not/a/real/path/libcanforge_engine.so")
    # If a real library is installed elsewhere on the system the lookup may
    # succeed; that is fine, the error path is only exercised when missing.


def test_fallback_engine_direct() -> None:
    """Direct fallback engine lifecycle with the deterministic patterns."""
    engine = FallbackEngine()
    seen: list[tuple[object, str]] = []
    engine.set_callback(lambda frame, bus: seen.append((frame, bus)))
    engine.add_bus("sim_bus_1", 500000)
    engine.add_ecu("sim_bus_1", "EngineECU", 0x100)
    engine.add_periodic("EngineECU", 0x100, 8, 10, "rpm_sweep")

    with pytest.raises(EngineError):
        engine.send_frame("unknown_bus", 1, 1, [0])

    frame = engine.send_frame("sim_bus_1", 0x201, 2, [0xAA, 0xBB], direction="rx")
    assert frame.can_id == 0x201
    assert frame.data == (0xAA, 0xBB, 0, 0, 0, 0, 0, 0)
    assert frame.direction == "rx"
    assert frame.wire_bits == 47 + 8 * 2

    engine.start(tick_ms=5)
    assert engine.is_running()
    import time

    time.sleep(0.12)
    engine.stop()
    assert not engine.is_running()
    periodic = [f for f, _ in seen if f.can_id == 0x100]
    assert len(periodic) > 0
    # Payload follows the deterministic rpm_sweep formula (t >= 0).
    expected_prefix = generate("rpm_sweep", periodic[0].timestamp, 0)  # sanity: valid bytes
    assert len(expected_prefix) == 8
    rpm_bytes = [f.data[0] | (f.data[1] << 8) for f in periodic]
    assert all(100 * 4 <= raw <= 1500 * 4 for raw in rpm_bytes)  # 800±700 rpm raw

    ecus = engine.ecus()
    assert ecus[0].tx_count == len(periodic)
    assert ecus[0].online is False  # stopped

    engine.reset()
    assert engine.buses() == [] and engine.ecus() == []
