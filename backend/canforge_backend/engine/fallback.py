# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Pure-Python fallback engine implementing EngineInterface.

Runs a background thread that emits periodic frames deterministically
(payload patterns are pure functions of uptime ``t`` and emission counter
``seq`` — no randomness). Frames are delivered through the registered
callback from the engine thread; timestamps are wall-clock unix seconds.
"""

from __future__ import annotations

import threading
import time
from collections import deque

from .base import (
    BusInfo,
    EcuInfo,
    EngineError,
    EngineStats,
    Frame,
    FrameCallback,
    PeriodicMessage,
)
from .patterns import generate

_TICK_MAX_SLEEP_S = 0.05  # upper bound of a single loop sleep (keeps stop responsive)
_TICK_MIN_SLEEP_S = 0.0005


class _RunningPeriodic:
    """Mutable state of one registered periodic message."""

    __slots__ = ("spec", "seq", "next_due_s", "ecu_name")

    def __init__(self, spec: PeriodicMessage, ecu_name: str) -> None:
        self.spec = spec
        self.ecu_name = ecu_name
        self.seq = 0
        self.next_due_s = 0.0


class _RunningBus:
    __slots__ = ("name", "bitrate", "channel", "frame_count")

    def __init__(self, name: str, bitrate: int, channel: int) -> None:
        self.name = name
        self.bitrate = bitrate
        self.channel = channel
        self.frame_count = 0


class _RunningEcu:
    __slots__ = ("name", "bus", "base_can_id", "tx_count", "periodic")

    def __init__(self, name: str, bus: str, base_can_id: int) -> None:
        self.name = name
        self.bus = bus
        self.base_can_id = base_can_id
        self.tx_count = 0
        self.periodic: list[_RunningPeriodic] = []


class FallbackEngine:
    """Deterministic pure-Python CAN engine (thread-based ticker)."""

    def __init__(self) -> None:
        self._buses: dict[str, _RunningBus] = {}
        self._ecus: dict[str, _RunningEcu] = {}
        self._periodics: list[_RunningPeriodic] = []
        self._callback: FrameCallback | None = None
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._running = False
        self._t0_monotonic = 0.0
        self._stopped_at_monotonic = 0.0
        self._total_frames = 0
        self._error_frames = 0
        self._window: deque[tuple[float, int, int, int]] = deque()  # (ts, dlc, wire_bits, bitrate)

    # -- identity ---------------------------------------------------------

    def version(self) -> str:
        """Fallback engine version (mirrors the backend version)."""
        return "1.0.0"

    # -- topology ---------------------------------------------------------

    def add_bus(self, name: str, bitrate: int) -> None:
        """Register a virtual bus."""
        with self._lock:
            if name in self._buses:
                raise EngineError(f"duplicate bus name: {name!r}")
            if not 1 <= bitrate <= 8_000_000:
                raise EngineError(f"invalid bitrate for bus {name!r}: {bitrate}")
            self._buses[name] = _RunningBus(name, bitrate, channel=len(self._buses))

    def add_ecu(self, bus_name: str, ecu_name: str, base_can_id: int) -> None:
        """Register an ECU on a bus."""
        with self._lock:
            if ecu_name in self._ecus:
                raise EngineError(f"duplicate ECU name: {ecu_name!r}")
            bus = self._buses.get(bus_name)
            if bus is None:
                raise EngineError(f"unknown bus: {bus_name!r}")
            if not 0 <= base_can_id <= 0x1FFFFFFF:
                raise EngineError(f"invalid base_can_id: {base_can_id}")
            self._ecus[ecu_name] = _RunningEcu(ecu_name, bus_name, base_can_id)

    def add_periodic(
        self, ecu_name: str, can_id: int, dlc: int, period_ms: int, pattern: str
    ) -> None:
        """Add a periodic message to an ECU."""
        generate(pattern, 0.0, 0)  # validate the pattern name early
        with self._lock:
            ecu = self._ecus.get(ecu_name)
            if ecu is None:
                raise EngineError(f"unknown ECU: {ecu_name!r}")
            if not 0 <= can_id <= 0x1FFFFFFF:
                raise EngineError(f"invalid can_id: {can_id}")
            if not 0 <= dlc <= 8:
                raise EngineError(f"invalid dlc: {dlc}")
            if period_ms < 1:
                raise EngineError(f"invalid period_ms: {period_ms}")
            spec = PeriodicMessage(can_id=can_id, dlc=dlc, period_ms=period_ms, pattern=pattern)
            entry = _RunningPeriodic(spec, ecu_name)
            ecu.periodic.append(entry)
            self._periodics.append(entry)

    def add_responder(
        self,
        ecu_name: str,
        request_id: int,
        response_id: int,
        response_dlc: int,
        response_data: bytes,
    ) -> None:
        """Add a request/response responder (kept for interface parity).

        The demo preset defines no responders; the callback path stays ready
        for future presets. Validation mirrors add_periodic.
        """
        with self._lock:
            ecu = self._ecus.get(ecu_name)
            if ecu is None:
                raise EngineError(f"unknown ECU: {ecu_name!r}")
            if not 0 <= response_dlc <= 8:
                raise EngineError(f"invalid response_dlc: {response_dlc}")
            if len(response_data) > 8:
                raise EngineError("response_data must be at most 8 bytes")

    # -- callback ---------------------------------------------------------

    def set_callback(self, callback: FrameCallback | None) -> None:
        """Set (or clear) the frame delivery callback."""
        self._callback = callback

    # -- run control ------------------------------------------------------

    def start(self, tick_ms: int) -> None:
        """Start the ticker thread (tick_ms bounds the sleep granularity)."""
        if self._running:
            raise EngineError("engine already running")
        if not self._buses:
            raise EngineError("cannot start the engine without at least one bus")
        self._stop_event.clear()
        self._t0_monotonic = time.monotonic()
        with self._lock:
            for entry in self._periodics:
                entry.seq = 0
                entry.next_due_s = 0.0
        self._running = True
        self._thread = threading.Thread(
            target=self._run, name="canforge-fallback-engine", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        """Stop the ticker thread (topology stays registered for inspection)."""
        if not self._running:
            return
        self._stop_event.set()
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2.0)
        self._thread = None
        self._running = False

    def is_running(self) -> bool:
        """True while the ticker thread is active."""
        return self._running

    def uptime_s(self) -> float:
        """Engine uptime in seconds (0 when never started)."""
        if self._t0_monotonic == 0.0:
            return 0.0
        end = time.monotonic() if self._running else self._stopped_at_monotonic
        return max(0.0, end - self._t0_monotonic)

    # -- frame injection ----------------------------------------------------

    def send_frame(
        self,
        bus_name: str,
        can_id: int,
        dlc: int,
        data: bytes | list[int] | tuple[int, ...],
        extended: bool = False,
        direction: str = "tx",
    ) -> Frame:
        """Inject one frame on a bus (synchronous, callback fires immediately)."""
        if direction not in ("tx", "rx"):
            raise EngineError(f"invalid direction: {direction!r}")
        if not 0 <= dlc <= 8:
            raise EngineError(f"invalid dlc: {dlc}")
        limit = 0x1FFFFFFF if extended else 0x7FF
        if not 0 <= can_id <= limit:
            raise EngineError(f"invalid can_id {can_id} for extended={extended}")
        payload = tuple(int(b) & 0xFF for b in data[:dlc])
        frame = Frame(
            can_id=can_id,
            dlc=dlc,
            data=payload + (0,) * (8 - len(payload)),
            timestamp=time.time(),
            channel=self._bus_channel(bus_name),
            direction=direction,
            extended=extended,
        )
        self._deliver(frame, bus_name)
        return frame

    # -- stats / topology views ---------------------------------------------

    def stats(self) -> EngineStats:
        """Snapshot of engine counters (parity with the C ABI stats)."""
        with self._lock:
            self._prune_window()
            fps = float(len(self._window))
            bps = float(sum(dlc for _, dlc, _, _ in self._window))
            utilization = 0.0
            for _, _, bits, bitrate in self._window:
                if bitrate:
                    utilization += bits / bitrate * 100.0
            return EngineStats(
                total_frames=self._total_frames,
                error_frames=self._error_frames,
                active_ecus=len(self._ecus) if self._running else 0,
                frames_per_second=fps,
                bytes_per_second=bps,
                bus_utilization_pct=utilization,
                uptime_ms=int(self.uptime_s() * 1000),
            )

    def reset(self) -> None:
        """Stop the engine and clear all topology and counters."""
        self.stop()
        with self._lock:
            self._buses.clear()
            self._ecus.clear()
            self._periodics.clear()
            self._total_frames = 0
            self._error_frames = 0
            self._window.clear()
            self._t0_monotonic = 0.0

    def buses(self) -> list[BusInfo]:
        """List registered buses."""
        with self._lock:
            return [
                BusInfo(
                    name=b.name,
                    bitrate=b.bitrate,
                    channel=b.channel,
                    ecu_count=sum(1 for e in self._ecus.values() if e.bus == b.name),
                    frame_count=b.frame_count,
                    running=self._running,
                )
                for b in self._buses.values()
            ]

    def ecus(self) -> list[EcuInfo]:
        """List registered ECUs (rx_count = bus frames heard from others)."""
        with self._lock:
            bus_frames = {b.name: b.frame_count for b in self._buses.values()}
            return [
                EcuInfo(
                    name=e.name,
                    bus=e.bus,
                    base_can_id=e.base_can_id,
                    tx_count=e.tx_count,
                    rx_count=max(0, bus_frames.get(e.bus, 0) - e.tx_count),
                    online=self._running,
                    periodic=tuple(p.spec for p in e.periodic),
                )
                for e in self._ecus.values()
            ]

    # -- internals -----------------------------------------------------------

    def _bus_channel(self, bus_name: str) -> int:
        bus = self._buses.get(bus_name)
        if bus is None:
            raise EngineError(f"unknown bus: {bus_name!r}")
        return bus.channel

    def _deliver(self, frame: Frame, bus_name: str) -> None:
        """Account for a frame and invoke the callback (any thread)."""
        with self._lock:
            bus = self._buses.get(bus_name)
            if bus is not None:
                bus.frame_count += 1
            self._total_frames += 1
            if frame.error:
                self._error_frames += 1
            bitrate = bus.bitrate if bus is not None else 0
            self._window.append((frame.timestamp, frame.dlc, frame.wire_bits, bitrate))
        callback = self._callback
        if callback is not None:
            try:
                callback(frame, bus_name)
            except Exception:  # noqa: BLE001 - engine must never die on consumer errors
                import logging

                logging.getLogger(__name__).exception("frame callback raised")

    def _prune_window(self) -> None:
        """Drop window entries older than 1 s before the newest entry."""
        if not self._window:
            return
        end = self._window[-1][0]
        while self._window and self._window[0][0] < end - 1.0:
            self._window.popleft()

    def _uptime(self) -> float:
        return max(0.0, time.monotonic() - self._t0_monotonic)

    def _run(self) -> None:
        """Ticker thread loop: emit due periodic messages, then sleep."""
        try:
            while not self._stop_event.is_set():
                now = self._uptime()
                next_due: float | None = None
                for entry in list(self._periodics):
                    if now + 1e-6 >= entry.next_due_s:
                        self._emit_periodic(entry, now)
                        period_s = entry.spec.period_ms / 1000.0
                        entry.next_due_s = max(entry.next_due_s + period_s, now + period_s)
                    if next_due is None or entry.next_due_s < next_due:
                        next_due = entry.next_due_s
                if next_due is None:
                    sleep_s = _TICK_MAX_SLEEP_S
                else:
                    sleep_s = next_due - self._uptime()
                    sleep_s = min(max(sleep_s, _TICK_MIN_SLEEP_S), _TICK_MAX_SLEEP_S)
                self._stop_event.wait(sleep_s)
        finally:
            self._stopped_at_monotonic = time.monotonic()

    def _emit_periodic(self, entry: _RunningPeriodic, t: float) -> None:
        """Build and deliver one periodic frame (deterministic payload)."""
        spec = entry.spec
        payload = generate(spec.pattern, t, entry.seq)
        entry.seq += 1
        ecu = self._ecus.get(entry.ecu_name)
        bus_name = ecu.bus if ecu is not None else ""
        frame = Frame(
            can_id=spec.can_id,
            dlc=spec.dlc,
            data=tuple(payload) + (0,) * (8 - len(payload)),
            timestamp=time.time(),
            channel=self._bus_channel(bus_name) if bus_name else 0,
            direction="tx",
            extended=False,
        )
        with self._lock:
            if ecu is not None:
                ecu.tx_count += 1
        self._deliver(frame, bus_name)
