# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""ctypes binding to the native CANForge engine (libcanforge_engine.so).

Implements EngineInterface on top of the C ABI declared in
``engine/include/canforge/engine_c.h``:

    #define CF_ENGINE_ABI_VERSION 1
    typedef void (*cf_engine_frame_cb)(void *user_data, const void *frame_ptr,
                                       const char *bus_name);
    typedef struct cf_engine_stats {
        uint64_t total_frames; uint64_t error_frames; uint32_t active_ecus;
        double frames_per_second; double bytes_per_second; double bus_utilization_pct;
        uint64_t uptime_ms;
    } cf_engine_stats;

Frames arrive from the C++ engine thread; the callback converts them to
engine-internal :class:`~canforge_backend.engine.base.Frame` values and
forwards them to the registered Python callback.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import logging
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from .base import (
    BusInfo,
    EcuInfo,
    EngineError,
    EngineStats,
    Frame,
    FrameCallback,
    PeriodicMessage,
)

LOGGER = logging.getLogger(__name__)

CF_ENGINE_ABI_VERSION = 1

# cf_frame_t flags (protocol/include/canforge/frame.h)
CF_FLAG_RTR = 0x01
CF_FLAG_EXT = 0x02
CF_FLAG_ERR = 0x04

# cf_status_t negative error codes
CF_STATUS_NAMES = {
    -1: "CF_ERR_INVALID_ID",
    -2: "CF_ERR_INVALID_DLC",
    -3: "CF_ERR_INVALID_ARG",
    -4: "CF_ERR_OVERFLOW",
    -5: "CF_ERR_FORMAT",
    -6: "CF_ERR_UNSUPPORTED",
    -7: "CF_ERR_NOMEM",
}

LIB_NAME = "libcanforge_engine.so"


class _CfFrame(ctypes.Structure):
    """Mirror of cf_frame_t (portable C11 layout)."""

    _fields_ = [
        ("id", ctypes.c_uint32),
        ("dlc", ctypes.c_uint8),
        ("data", ctypes.c_uint8 * 8),
        ("timestamp_ns", ctypes.c_uint64),
        ("channel", ctypes.c_uint16),
        ("direction", ctypes.c_uint8),
        ("flags", ctypes.c_uint8),
    ]


class _CfEngineStats(ctypes.Structure):
    """Mirror of cf_engine_stats."""

    _fields_ = [
        ("total_frames", ctypes.c_uint64),
        ("error_frames", ctypes.c_uint64),
        ("active_ecus", ctypes.c_uint32),
        ("frames_per_second", ctypes.c_double),
        ("bytes_per_second", ctypes.c_double),
        ("bus_utilization_pct", ctypes.c_double),
        ("uptime_ms", ctypes.c_uint64),
    ]


@dataclass(frozen=True, slots=True)
class _InjectionOverride:
    """Requested (direction, extended) for a frame injected via send_frame.

    The C ABI carries only (bus, can_id, dlc, data); the native engine always
    emits CF_DIR_TX. The override is applied to the matching callback frame so
    the pipeline (logs/statistics/WS) stores the requested attributes.
    """

    bus: str
    can_id: int
    dlc: int
    data: tuple[int, ...]
    direction: str
    extended: bool

    def matches(self, bus: str, can_id: int, dlc: int, data: tuple[int, ...]) -> bool:
        """True when a callback frame is the one injected by send_frame."""
        return (
            bus == self.bus
            and can_id == self.can_id
            and dlc == self.dlc
            and data[:dlc] == self.data[:dlc]
        )


_FRAME_CB = ctypes.CFUNCTYPE(
    None,  # return void
    ctypes.c_void_p,  # user_data
    ctypes.c_void_p,  # const cf_frame_t *frame_ptr
    ctypes.c_char_p,  # const char *bus_name
)


def find_library(explicit_path: str | None = None) -> str:
    """Locate libcanforge_engine.so; raise FileNotFoundError with help when missing."""
    candidates: list[str] = []
    if explicit_path:
        candidates.append(explicit_path)
    here = Path(__file__).resolve().parent
    repo_root = here.parent.parent.parent
    candidates.extend(
        [
            str(repo_root / "engine" / "build" / LIB_NAME),
            str(here.parent / LIB_NAME),
            str(Path.cwd() / LIB_NAME),
        ]
    )
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return candidate
    found = ctypes.util.find_library("canforge_engine")
    if found:
        return found
    raise FileNotFoundError(
        f"{LIB_NAME} not found (searched: {', '.join(c for c in candidates if c)}). "
        "Build the native engine with: "
        "cmake -S engine -B engine/build && cmake --build engine/build "
        "--target canforge_engine, or set CANFORGE_ENGINE_LIB to the library path. "
        "The pure-Python fallback engine is used automatically in 'auto' mode."
    )


class NativeEngine:
    """EngineInterface implementation backed by the native C++ engine via ctypes."""

    def __init__(self, library_path: str | None = None) -> None:
        """Load the shared library and create the engine handle."""
        self._lib_path = library_path or find_library(None)
        try:
            self._lib = ctypes.CDLL(self._lib_path)
        except OSError as exc:  # pragma: no cover - environment dependent
            raise FileNotFoundError(f"cannot load {self._lib_path}: {exc}") from exc
        self._bind_signatures()
        abi = int(self._lib.cf_engine_abi_version())
        if abi != CF_ENGINE_ABI_VERSION:
            raise EngineError(
                f"engine ABI version {abi} is not supported (expected {CF_ENGINE_ABI_VERSION})"
            )
        self._handle = self._lib.cf_engine_create()
        if not self._handle:
            raise EngineError("cf_engine_create() returned NULL")
        self._callback: FrameCallback | None = None
        # Keep a reference to the trampoline so it is never garbage collected.
        self._cb_trampoline = _FRAME_CB(self._on_native_frame)
        self._lib.cf_engine_set_callback(self._handle, self._cb_trampoline, None)
        self._running = False
        self._start_monotonic = 0.0
        self._stopped_monotonic = 0.0
        # Wall-clock time at the moment the native uptime clock read zero;
        # maps native uptime timestamps onto unix epoch seconds.
        self._epoch_base: float | None = None
        # Serializes send_frame injections (override window must stay exclusive).
        self._inject_lock = threading.Lock()
        self._injection: _InjectionOverride | None = None
        # Topology mirrors (for buses()/ecus() accounting in Python).
        self._topo_lock = threading.Lock()
        self._buses: dict[str, dict[str, int]] = {}  # name -> {bitrate, channel}
        self._ecus: dict[str, dict[str, object]] = {}
        self._frame_counts: dict[str, int] = {}
        self._tx_counts: dict[str, int] = {}
        self._can_id_to_ecu: dict[int, str] = {}  # periodic can_id -> emitting ECU

    # -- ctypes signature binding -------------------------------------------

    def _bind_signatures(self) -> None:
        """Declare argument/return types for every C ABI entry point."""
        lib = self._lib
        lib.cf_engine_version.restype = ctypes.c_char_p
        lib.cf_engine_version.argtypes = []
        lib.cf_engine_abi_version.restype = ctypes.c_int32
        lib.cf_engine_abi_version.argtypes = []
        lib.cf_engine_create.restype = ctypes.c_void_p
        lib.cf_engine_create.argtypes = []
        lib.cf_engine_destroy.restype = None
        lib.cf_engine_destroy.argtypes = [ctypes.c_void_p]
        lib.cf_engine_add_bus.restype = ctypes.c_int32
        lib.cf_engine_add_bus.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
        lib.cf_engine_add_ecu.restype = ctypes.c_int32
        lib.cf_engine_add_ecu.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_uint32,
        ]
        lib.cf_engine_ecu_add_periodic.restype = ctypes.c_int32
        lib.cf_engine_ecu_add_periodic.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_uint32,
            ctypes.c_uint8,
            ctypes.c_uint32,
            ctypes.c_char_p,
        ]
        lib.cf_engine_ecu_add_responder.restype = ctypes.c_int32
        lib.cf_engine_ecu_add_responder.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_uint32,
            ctypes.c_uint32,
            ctypes.c_uint8,
            ctypes.POINTER(ctypes.c_uint8),
        ]
        lib.cf_engine_send_frame.restype = ctypes.c_int32
        lib.cf_engine_send_frame.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_uint32,
            ctypes.c_uint8,
            ctypes.POINTER(ctypes.c_uint8),
        ]
        lib.cf_engine_set_callback.restype = ctypes.c_int32
        lib.cf_engine_set_callback.argtypes = [ctypes.c_void_p, _FRAME_CB, ctypes.c_void_p]
        lib.cf_engine_start.restype = ctypes.c_int32
        lib.cf_engine_start.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        lib.cf_engine_stop.restype = ctypes.c_int32
        lib.cf_engine_stop.argtypes = [ctypes.c_void_p]
        lib.cf_engine_step.restype = ctypes.c_int32
        lib.cf_engine_step.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
        lib.cf_engine_stats_snapshot.restype = ctypes.c_int32
        lib.cf_engine_stats_snapshot.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(_CfEngineStats),
        ]
        lib.cf_engine_reset.restype = ctypes.c_int32
        lib.cf_engine_reset.argtypes = [ctypes.c_void_p]

    def _check(self, status: int, action: str) -> None:
        """Translate a negative cf_status_t into an EngineError."""
        if status < 0:
            name = CF_STATUS_NAMES.get(status, f"status {status}")
            raise EngineError(f"{action} failed: {name} ({status})")

    # -- identity ---------------------------------------------------------

    def version(self) -> str:
        """Native engine version string."""
        raw = self._lib.cf_engine_version()
        return raw.decode("utf-8", errors="replace") if raw else "unknown"

    # -- topology ---------------------------------------------------------

    def add_bus(self, name: str, bitrate: int) -> None:
        """Register a virtual bus in the native engine."""
        self._check(
            int(self._lib.cf_engine_add_bus(self._handle, name.encode(), bitrate)),
            f"add_bus({name})",
        )
        with self._topo_lock:
            self._buses[name] = {"bitrate": bitrate, "channel": len(self._buses)}
            self._frame_counts[name] = 0

    def add_ecu(self, bus_name: str, ecu_name: str, base_can_id: int) -> None:
        """Register an ECU on a bus in the native engine."""
        self._check(
            int(
                self._lib.cf_engine_add_ecu(
                    self._handle, bus_name.encode(), ecu_name.encode(), base_can_id
                )
            ),
            f"add_ecu({ecu_name})",
        )
        with self._topo_lock:
            self._ecus[ecu_name] = {"bus": bus_name, "base_can_id": base_can_id, "periodic": []}
            self._tx_counts[ecu_name] = 0

    def add_periodic(
        self, ecu_name: str, can_id: int, dlc: int, period_ms: int, pattern: str
    ) -> None:
        """Add a periodic message to an ECU in the native engine."""
        self._check(
            int(
                self._lib.cf_engine_ecu_add_periodic(
                    self._handle,
                    ecu_name.encode(),
                    can_id,
                    dlc,
                    period_ms,
                    pattern.encode(),
                )
            ),
            f"ecu_add_periodic({ecu_name}, {pattern})",
        )
        with self._topo_lock:
            ecu = self._ecus.get(ecu_name)
            if ecu is not None:
                ecu["periodic"].append(  # type: ignore[union-attr]
                    PeriodicMessage(can_id=can_id, dlc=dlc, period_ms=period_ms, pattern=pattern)
                )
            self._can_id_to_ecu[can_id] = ecu_name

    def add_responder(
        self,
        ecu_name: str,
        request_id: int,
        response_id: int,
        response_dlc: int,
        response_data: bytes,
    ) -> None:
        """Add a request/response responder to an ECU in the native engine."""
        buf = (ctypes.c_uint8 * 8).from_buffer_copy(bytes(response_data).ljust(8, b"\x00"))
        self._check(
            int(
                self._lib.cf_engine_ecu_add_responder(
                    self._handle,
                    ecu_name.encode(),
                    request_id,
                    response_id,
                    response_dlc,
                    buf,
                )
            ),
            f"ecu_add_responder({ecu_name})",
        )

    # -- callback -----------------------------------------------------------

    def set_callback(self, callback: FrameCallback | None) -> None:
        """Set (or clear) the Python frame callback."""
        self._callback = callback

    def _on_native_frame(self, _user_data, frame_ptr, bus_name_ptr) -> None:
        """CFUNCTYPE trampoline: convert cf_frame_t and forward (C++ thread!).

        Exceptions must never escape into C: ctypes prints and swallows them,
        so we guard explicitly and log instead.
        """
        try:
            if not frame_ptr or self._callback is None:
                return
            c_frame = ctypes.cast(frame_ptr, ctypes.POINTER(_CfFrame)).contents
            can_id = int(c_frame.id)
            dlc = int(c_frame.dlc)
            data = tuple(int(b) for b in c_frame.data)
            bus = bus_name_ptr.decode("utf-8", errors="replace") if bus_name_ptr else ""
            direction = "tx" if int(c_frame.direction) == 1 else "rx"
            extended = bool(int(c_frame.flags) & CF_FLAG_EXT)
            # The C ABI cannot carry direction/extended for injected frames; the
            # override (guarded by the native engine mutex, which serializes all
            # callbacks) restores the requested values for our own injection.
            injection = self._injection
            if injection is not None and injection.matches(bus, can_id, dlc, data):
                direction = injection.direction
                extended = injection.extended
            # The native engine stamps frames with its uptime in nanoseconds;
            # map that onto unix epoch seconds (contract: float epoch seconds).
            if self._epoch_base is not None:
                timestamp = self._epoch_base + int(c_frame.timestamp_ns) / 1e9
            else:  # engine never started: fall back to the wall clock
                timestamp = time.time()
            frame = Frame(
                can_id=can_id,
                dlc=dlc,
                data=data,
                timestamp=timestamp,
                channel=int(c_frame.channel),
                direction=direction,
                extended=extended,
                rtr=bool(int(c_frame.flags) & CF_FLAG_RTR),
                error=bool(int(c_frame.flags) & CF_FLAG_ERR),
            )
            with self._topo_lock:
                if bus in self._frame_counts:
                    self._frame_counts[bus] += 1
                emitter = self._can_id_to_ecu.get(frame.can_id)
                if emitter is not None:
                    self._tx_counts[emitter] = self._tx_counts.get(emitter, 0) + 1
            self._callback(frame, bus)
        except Exception:  # noqa: BLE001 - never propagate into native code
            LOGGER.exception("native frame callback raised")

    # -- run control --------------------------------------------------------

    def start(self, tick_ms: int) -> None:
        """Start the native engine background thread."""
        if self._running:
            raise EngineError("engine already running")
        if not self._buses:
            raise EngineError("cannot start the engine without at least one bus")
        self._check(int(self._lib.cf_engine_start(self._handle, tick_ms)), "engine_start")
        self._running = True
        self._start_monotonic = time.monotonic()
        self._sync_epoch_base()

    def _sync_epoch_base(self) -> None:
        """Anchor the native uptime clock to the unix epoch.

        cf_frame_t timestamps are native uptime nanoseconds (uptime_ms * 1e6).
        Sampling both clocks once right after start gives an offset that maps
        every subsequent frame timestamp onto unix epoch seconds (the REST/WS
        FRAME contract) while preserving the native engine's exact pacing.
        """
        uptime_ms = self.stats().uptime_ms
        self._epoch_base = time.time() - uptime_ms / 1000.0

    def stop(self) -> None:
        """Stop the native engine (topology stays registered)."""
        if not self._running:
            return
        self._check(int(self._lib.cf_engine_stop(self._handle)), "engine_stop")
        self._running = False
        self._stopped_monotonic = time.monotonic()

    def is_running(self) -> bool:
        """True while the native engine ticker is active."""
        return self._running

    def step(self, now_ms: int) -> int:
        """Deterministic manual tick (cf_engine_step) — returns emitted frame count."""
        return int(self._lib.cf_engine_step(self._handle, now_ms))

    def uptime_s(self) -> float:
        """Wall-clock uptime of the current engine run (Python side)."""
        if self._start_monotonic == 0.0:
            return 0.0
        end = time.monotonic() if self._running else self._stopped_monotonic
        return max(0.0, end - self._start_monotonic)

    # -- frame injection ------------------------------------------------------

    def send_frame(
        self,
        bus_name: str,
        can_id: int,
        dlc: int,
        data: bytes | list[int] | tuple[int, ...],
        extended: bool = False,
        direction: str = "tx",
    ) -> Frame:
        """Inject one frame through cf_engine_send_frame.

        The C ABI carries (bus, can_id, dlc, data) only; ``extended`` and
        ``direction`` cannot cross the ABI, so they are restored on the
        callback frame (see ``_InjectionOverride``) and honoured on the Frame
        returned to the caller. The callback fires synchronously while the
        native engine mutex is held, which serializes it against all other
        emissions — the override window is therefore race-free.
        """
        if direction not in ("tx", "rx"):
            raise EngineError(f"invalid direction: {direction!r}")
        if not 0 <= dlc <= 8:
            raise EngineError(f"invalid dlc: {dlc}")
        limit = 0x1FFFFFFF if extended else 0x7FF
        if not 0 <= can_id <= limit:
            raise EngineError(f"invalid can_id {can_id} for extended={extended}")
        payload = bytes(bytearray(int(b) & 0xFF for b in data[:dlc])).ljust(8, b"\x00")
        buf = (ctypes.c_uint8 * 8).from_buffer_copy(payload)
        with self._inject_lock:
            self._injection = _InjectionOverride(
                bus=bus_name,
                can_id=can_id,
                dlc=dlc,
                data=tuple(payload[:dlc]),
                direction=direction,
                extended=extended,
            )
            try:
                self._check(
                    int(
                        self._lib.cf_engine_send_frame(
                            self._handle, bus_name.encode(), can_id, dlc, buf
                        )
                    ),
                    f"send_frame(bus={bus_name})",
                )
            finally:
                self._injection = None
        with self._topo_lock:
            channel = self._buses.get(bus_name, {}).get("channel", 0)
            if bus_name in self._frame_counts:
                self._frame_counts[bus_name] += 1
        return Frame(
            can_id=can_id,
            dlc=dlc,
            data=tuple(payload[:dlc]) + (0,) * (8 - dlc),
            timestamp=time.time(),
            channel=channel,
            direction=direction,
            extended=extended,
        )

    # -- stats / topology views -----------------------------------------------

    def stats(self) -> EngineStats:
        """Snapshot of the native engine counters."""
        c_stats = _CfEngineStats()
        self._check(
            int(self._lib.cf_engine_stats_snapshot(self._handle, ctypes.byref(c_stats))),
            "stats_snapshot",
        )
        return EngineStats(
            total_frames=int(c_stats.total_frames),
            error_frames=int(c_stats.error_frames),
            active_ecus=int(c_stats.active_ecus),
            frames_per_second=float(c_stats.frames_per_second),
            bytes_per_second=float(c_stats.bytes_per_second),
            bus_utilization_pct=float(c_stats.bus_utilization_pct),
            uptime_ms=int(c_stats.uptime_ms),
        )

    def reset(self) -> None:
        """Stop the engine and recreate the native instance for a clean session.

        ``cf_engine_reset()`` intentionally keeps the registered topology (C
        ABI contract), so re-adding the same buses for the next session would
        fail with CF_ERR_INVALID_ARG (duplicate names). Destroying and
        recreating the native engine — and re-registering the callback
        trampoline — guarantees every simulation session starts from a clean
        slate while the Python-side ``set_callback`` state survives.
        """
        self.stop()
        with self._inject_lock:
            self._injection = None
        if self._handle:
            self._lib.cf_engine_destroy(self._handle)
            self._handle = None
        handle = self._lib.cf_engine_create()
        if not handle:
            raise EngineError("cf_engine_create() returned NULL during reset")
        self._handle = handle
        self._lib.cf_engine_set_callback(self._handle, self._cb_trampoline, None)
        with self._topo_lock:
            self._buses.clear()
            self._ecus.clear()
            self._frame_counts.clear()
            self._tx_counts.clear()
            self._can_id_to_ecu.clear()
        self._start_monotonic = 0.0
        self._epoch_base = None

    def buses(self) -> list[BusInfo]:
        """List registered buses (Python-side mirror for response building)."""
        with self._topo_lock:
            return [
                BusInfo(
                    name=name,
                    bitrate=int(info["bitrate"]),
                    channel=int(info["channel"]),
                    ecu_count=sum(1 for e in self._ecus.values() if e["bus"] == name),
                    frame_count=self._frame_counts.get(name, 0),
                    running=self._running,
                )
                for name, info in self._buses.items()
            ]

    def ecus(self) -> list[EcuInfo]:
        """List registered ECUs (Python-side mirror for response building)."""
        with self._topo_lock:
            result: list[EcuInfo] = []
            for name, info in self._ecus.items():
                bus = str(info["bus"])
                tx = self._tx_counts.get(name, 0)
                rx = max(0, self._frame_counts.get(bus, 0) - tx)
                result.append(
                    EcuInfo(
                        name=name,
                        bus=bus,
                        base_can_id=int(info["base_can_id"]),  # type: ignore[arg-type]
                        tx_count=tx,
                        rx_count=rx,
                        online=self._running,
                        periodic=tuple(info["periodic"]),  # type: ignore[arg-type]
                    )
                )
            return result

    def close(self) -> None:
        """Destroy the native engine handle."""
        if getattr(self, "_handle", None):
            self._lib.cf_engine_destroy(self._handle)
            self._handle = None  # type: ignore[assignment]

    def __del__(self) -> None:  # pragma: no cover - best-effort cleanup
        try:
            self.close()
        except Exception:
            pass
