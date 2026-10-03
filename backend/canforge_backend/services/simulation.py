# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Simulation orchestration: start/stop sessions, frame injection, statistics."""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable

from ..engine.base import EngineError, EngineInterface, Frame
from ..errors import ConflictError, SemanticError
from ..schemas.frames import FrameIn
from .diagnostics import DiagnosticsService
from .log_store import LogStore
from .preset_loader import PresetError, PresetService
from .stats import StatsCollector

LOGGER = logging.getLogger(__name__)

ENGINE_TICK_MS = 5  # engine ticker resolution (fallback loop granularity / native tick)


class SimulationService:
    """Owns the engine lifecycle for the REST/WS layers."""

    def __init__(
        self,
        engine: EngineInterface,
        engine_mode: str,
        presets: PresetService,
        logs: LogStore,
        stats: StatsCollector,
        diagnostics: DiagnosticsService,
    ) -> None:
        """Wire the service around one engine instance."""
        self._engine = engine
        self._engine_mode = engine_mode
        self._presets = presets
        self._logs = logs
        self._stats = stats
        self._diagnostics = diagnostics
        self._on_state_change: Callable[[], None] | None = None
        self._running = False
        self._session_id: str | None = None
        self._preset_name: str | None = None
        self._stop_hook: Callable[[], None] | None = None

    # -- callbacks ------------------------------------------------------------

    def set_on_state_change(self, hook: Callable[[], None]) -> None:
        """Register a hook invoked after start/stop (WS status broadcast)."""
        self._on_state_change = hook

    def set_stop_hook(self, hook: Callable[[], None]) -> None:
        """Register a hook invoked when a session stops (replay abort)."""
        self._stop_hook = hook

    def _notify_state_change(self) -> None:
        if self._on_state_change is not None:
            try:
                self._on_state_change()
            except Exception:  # noqa: BLE001 - notifications must not break simulation
                LOGGER.exception("state change hook failed")

    # -- state ------------------------------------------------------------------

    @property
    def running(self) -> bool:
        """True while a simulation session is active."""
        return self._running

    @property
    def session_id(self) -> str | None:
        """The active session id (None when stopped)."""
        return self._session_id

    @property
    def preset_name(self) -> str | None:
        """The active preset name (None when stopped)."""
        return self._preset_name

    @property
    def engine_mode(self) -> str:
        """Active engine mode label reported in start responses."""
        return self._engine_mode

    @property
    def engine(self) -> EngineInterface:
        """The engine instance (for topology queries and injection)."""
        return self._engine

    @property
    def logs(self) -> LogStore:
        """The log store owned by this service."""
        return self._logs

    # -- session control -----------------------------------------------------------

    def start(self, preset_name: str) -> dict[str, object]:
        """Start a simulation session from a preset.

        Choice documented in the worklog: a double start is rejected with a
        semantic error (mapped to HTTP 409 by the API layer).
        """
        if self._running:
            raise ConflictError(
                f"simulation already running (session {self._session_id}); stop it first"
            )
        try:
            preset = self._presets.load(preset_name)
        except PresetError as exc:
            raise SemanticError(str(exc)) from exc

        self._engine.reset()
        bitrates: dict[str, int] = {}
        try:
            for bus_name, bitrate in preset.buses:
                self._engine.add_bus(bus_name, bitrate)
                bitrates[bus_name] = bitrate
            for ecu_name, bus_name, base_can_id, periodic in preset.ecus:
                self._engine.add_ecu(bus_name, ecu_name, base_can_id)
                for message in periodic:
                    self._engine.add_periodic(
                        ecu_name, message.can_id, message.dlc, message.period_ms, message.pattern
                    )
        except EngineError as exc:
            self._engine.reset()
            raise SemanticError(f"failed to build preset {preset_name!r}: {exc}") from exc

        self._session_id = str(uuid.uuid4())
        self._preset_name = preset_name
        self._logs.begin_session(self._session_id)
        self._stats.begin()
        self._stats.set_bus_bitrates(bitrates)
        self._diagnostics.reset_dtcs()
        self._engine.start(ENGINE_TICK_MS)
        self._running = True
        self._notify_state_change()
        LOGGER.info("simulation started: session=%s preset=%s", self._session_id, preset_name)
        return {
            "started": True,
            "session_id": self._session_id,
            "preset": preset_name,
            "engine_mode": self._engine_mode,
        }

    def stop(self) -> dict[str, object]:
        """Stop the active session (graceful no-op when not running)."""
        if not self._running:
            return {"stopped": False, "summary": None}
        if self._stop_hook is not None:
            try:
                self._stop_hook()
            except Exception:  # noqa: BLE001
                LOGGER.exception("stop hook failed")
        self._engine.stop()
        self._stats.freeze()
        self._stats.record_history_sample()
        self._logs.end_session()
        self._running = False
        summary = self._stats.summary()
        LOGGER.info(
            "simulation stopped: session=%s total_frames=%s",
            self._session_id,
            summary["total_frames"],
        )
        self._session_id = None
        self._preset_name = None
        self._notify_state_change()
        return {"stopped": True, "summary": summary}

    # -- frame injection --------------------------------------------------------------

    def inject_frame(self, request: FrameIn) -> Frame:
        """Inject a validated frame into the running engine."""
        if not self._running:
            raise SemanticError("simulation not running (start it before injecting frames)")
        try:
            frame = self._engine.send_frame(
                bus_name=request.bus,
                can_id=request.can_id,
                dlc=request.dlc,
                data=request.data,
                extended=request.extended,
                direction=request.direction,
            )
        except EngineError as exc:
            raise SemanticError(str(exc)) from exc
        return frame

    # -- statistics helpers ---------------------------------------------------------------

    def statistics(self) -> dict[str, object]:
        """Statistics snapshot for the current/last session."""
        active_ecus = len(self._engine.ecus()) if self._running else 0
        return self._stats.snapshot(self._running, active_ecus)

    def bus_bitrates(self) -> dict[str, int]:
        """Map of bus name to bitrate for the registered topology."""
        return {bus.name: bus.bitrate for bus in self._engine.buses()}
