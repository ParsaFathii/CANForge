# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Engine abstraction shared by the native (ctypes) and fallback (pure Python) engines."""

from __future__ import annotations

import abc
from collections.abc import Callable
from dataclasses import dataclass, field

MAX_DLC = 8

# Wire bit estimates from the C protocol library (cf_frame_wire_bits):
# standard frame: 47 + 8*dlc bits; extended frame: 67 + 8*dlc bits.
WIRE_BITS_BASE_STANDARD = 47
WIRE_BITS_BASE_EXTENDED = 67


class EngineError(RuntimeError):
    """Raised for engine-level failures (unknown bus/ECU, invalid arguments, ...)."""


@dataclass(frozen=True, slots=True)
class Frame:
    """Immutable CAN frame (engine-internal representation, zero-padded payload)."""

    can_id: int
    dlc: int
    data: tuple[int, ...]  # always MAX_DLC bytes, zero padded
    timestamp: float  # unix epoch seconds (float, ms precision)
    channel: int
    direction: str  # "tx" | "rx"
    extended: bool = False
    rtr: bool = False
    error: bool = False

    @property
    def wire_bits(self) -> int:
        """Approximate bits occupied on the wire (mirrors cf_frame_wire_bits)."""
        base = WIRE_BITS_BASE_EXTENDED if self.extended else WIRE_BITS_BASE_STANDARD
        return base + 8 * self.dlc


@dataclass(frozen=True, slots=True)
class EngineStats:
    """Snapshot of engine counters (mirrors the C struct cf_engine_stats)."""

    total_frames: int = 0
    error_frames: int = 0
    active_ecus: int = 0
    frames_per_second: float = 0.0
    bytes_per_second: float = 0.0
    bus_utilization_pct: float = 0.0
    uptime_ms: int = 0


@dataclass(frozen=True, slots=True)
class PeriodicMessage:
    """A periodic transmission registered on an ECU."""

    can_id: int
    dlc: int
    period_ms: int
    pattern: str


@dataclass(frozen=True, slots=True)
class EcuInfo:
    """Public description of a virtual ECU."""

    name: str
    bus: str
    base_can_id: int
    tx_count: int
    rx_count: int
    online: bool
    periodic: tuple[PeriodicMessage, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class BusInfo:
    """Public description of a virtual bus."""

    name: str
    bitrate: int
    channel: int
    ecu_count: int
    frame_count: int
    running: bool


FrameCallback = Callable[[Frame, str], None]
"""Callback invoked for every frame emitted on any bus.

Arguments: the frame and the bus name. May be invoked from a non-main thread;
implementations must be thread-safe (the backend bridges into the asyncio loop).
"""


class EngineInterface(abc.ABC):
    """Common interface implemented by NativeEngine (ctypes) and FallbackEngine."""

    @abc.abstractmethod
    def version(self) -> str:
        """Engine version string."""

    @abc.abstractmethod
    def add_bus(self, name: str, bitrate: int) -> None:
        """Register a virtual bus (duplicate names raise EngineError)."""

    @abc.abstractmethod
    def add_ecu(self, bus_name: str, ecu_name: str, base_can_id: int) -> None:
        """Register an ECU on a bus (unknown bus / duplicate names raise EngineError)."""

    @abc.abstractmethod
    def add_periodic(
        self, ecu_name: str, can_id: int, dlc: int, period_ms: int, pattern: str
    ) -> None:
        """Add a periodic message to an ECU (pattern: counter|rpm_sweep|toggle|speed_profile)."""

    @abc.abstractmethod
    def add_responder(
        self,
        ecu_name: str,
        request_id: int,
        response_id: int,
        response_dlc: int,
        response_data: bytes,
    ) -> None:
        """Add a request/response responder to an ECU."""

    @abc.abstractmethod
    def set_callback(self, callback: FrameCallback | None) -> None:
        """Set (or clear with None) the frame callback."""

    @abc.abstractmethod
    def start(self, tick_ms: int) -> None:
        """Start the engine background thread/ticker."""

    @abc.abstractmethod
    def stop(self) -> None:
        """Stop the engine (buses/ECUs stay registered for inspection)."""

    @abc.abstractmethod
    def send_frame(
        self,
        bus_name: str,
        can_id: int,
        dlc: int,
        data: bytes | list[int] | tuple[int, ...],
        extended: bool = False,
        direction: str = "tx",
    ) -> Frame:
        """Inject a single frame on a bus; returns the emitted frame.

        The frame is also delivered through the registered callback.
        """

    @abc.abstractmethod
    def stats(self) -> EngineStats:
        """Return an EngineStats snapshot (interface parity with the C ABI)."""

    @abc.abstractmethod
    def reset(self) -> None:
        """Stop the engine if running and clear all buses/ECUs/counters."""

    @abc.abstractmethod
    def is_running(self) -> bool:
        """True while the engine ticker is active."""

    @abc.abstractmethod
    def buses(self) -> list[BusInfo]:
        """List registered buses."""

    @abc.abstractmethod
    def ecus(self) -> list[EcuInfo]:
        """List registered ECUs."""
