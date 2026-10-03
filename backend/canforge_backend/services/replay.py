# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Session replay: re-inject recorded frames with their original timing.

Sources:
- ``sample`` : ``examples/logs/demo_session.json`` when present, otherwise the
               current ring buffer
- ``session``: a stored session by id (defaults to the most recent one)

The replay runs as an asyncio task honoring ``timing * speed``: the gap between
two frames is ``(ts[i] - ts[i-1]) / speed`` seconds. Pause/resume/stop control
the task; a speed update applies to the gaps that follow it.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from ..engine.base import EngineError, Frame
from ..errors import SemanticError
from ..schemas.simulation import ReplayControlRequest, ReplayRequest
from .log_store import LogEntry, LogStore
from .simulation import SimulationService

LOGGER = logging.getLogger(__name__)

_POLL_S = 0.02  # control responsiveness while waiting for the next frame
_MIN_BURST_GAP_S = 0.01
"""Minimum spacing between replayed frames that share a timestamp.

Native-engine frames are stamped with millisecond resolution, so a burst
emitted within one engine tick carries identical timestamps. Replaying such
a burst with zero delay would finish before the caller can pause/stop it,
so simultaneous frames are always separated by at least 10 ms. Gaps that
are genuinely positive keep their exact ``gap / speed`` timing."""


@dataclass(frozen=True, slots=True)
class ReplayItem:
    """One frame to re-inject, with its original pacing timestamp."""

    timestamp: float
    can_id: int
    dlc: int
    data: tuple[int, ...]
    direction: str
    extended: bool
    bus: str | None


class ReplayService:
    """Single-active-replay controller."""

    def __init__(self, simulation: SimulationService, sample_path: str) -> None:
        """Bind to the simulation service and the sample log path."""
        self._simulation = simulation
        self._sample_path = Path(sample_path)
        self._task: asyncio.Task | None = None
        self._state = "stopped"
        self._pause_event: asyncio.Event | None = None
        self._run_token = 0  # bumped on abort: invalidates the running task
        self._speed = 1.0

    # -- queries ------------------------------------------------------------

    @property
    def state(self) -> str:
        """Current replay state: 'running' | 'paused' | 'stopped'."""
        return self._state

    @property
    def active(self) -> bool:
        """True while a replay task exists and is running or paused."""
        return (
            self._task is not None
            and not self._task.done()
            and self._state in ("running", "paused")
        )

    # -- control ----------------------------------------------------------------

    async def start(self, request: ReplayRequest) -> dict[str, object]:
        """Start a replay from the requested source."""
        if self.active:
            raise SemanticError("a replay is already active (stop it first)")
        if not self._simulation.running:
            raise SemanticError("simulation not running (replay injects frames on a live bus)")

        items = self._collect_items(request)
        if not items:
            raise SemanticError("no frames available for replay")

        self._pause_event = asyncio.Event()
        self._pause_event.set()
        self._run_token += 1
        token = self._run_token
        self._speed = request.speed
        self._state = "running"
        replay_id = str(uuid.uuid4())
        self._task = asyncio.create_task(
            self._run(items, token), name=f"canforge-replay-{replay_id[:8]}"
        )
        return {
            "started": True,
            "replay_id": replay_id,
            "frame_count": len(items),
            "speed": self._speed,
        }

    async def control(self, request: ReplayControlRequest) -> dict[str, object]:
        """Pause/resume/stop the active replay (speed updates are optional)."""
        if not self.active:
            raise SemanticError("no replay active")
        if request.speed is not None:
            self._speed = request.speed
        if request.action == "pause":
            if self._pause_event is not None:
                self._pause_event.clear()
            self._state = "paused"
        elif request.action == "resume":
            if self._pause_event is not None:
                self._pause_event.set()
            self._state = "running"
        else:  # stop
            self.abort()
        return {"ok": True, "state": self._state}

    def abort(self) -> None:
        """Request immediate stop and wake a possibly paused task."""
        self._run_token += 1  # invalidates the current run (task exits on next check)
        self._state = "stopped"
        if self._pause_event is not None:
            self._pause_event.set()

    # -- internals -----------------------------------------------------------------

    def _collect_items(self, request: ReplayRequest) -> list[ReplayItem]:
        """Resolve the request source into replay items (chronological order)."""
        if request.source == "sample":
            if self._sample_path.is_file():
                return self._load_sample_file(self._sample_path)
            return self._entries_to_items(self._simulation_current_entries())
        # source == "session"
        session_id = request.session_id or self._latest_session_id()
        if session_id is None:
            raise SemanticError("no session available for replay")
        try:
            entries = self._simulation_logs().resolve_session_frames(session_id)
        except KeyError as exc:
            raise SemanticError(f"unknown session: {session_id}") from exc
        return self._entries_to_items(entries)

    # Late-bound accessor keeps the replay service decoupled from app assembly.

    def _simulation_logs(self) -> LogStore:
        return self._simulation.logs

    def _simulation_current_entries(self) -> list[LogEntry]:
        return self._simulation_logs().resolve_session_frames("current")

    def _latest_session_id(self) -> str | None:
        return self._simulation_logs().latest_session_id()

    @staticmethod
    def _entries_to_items(entries: list[LogEntry]) -> list[ReplayItem]:
        return [
            ReplayItem(
                timestamp=entry.frame.timestamp,
                can_id=entry.frame.can_id,
                dlc=entry.frame.dlc,
                data=tuple(entry.frame.data[: entry.frame.dlc]),
                direction=entry.frame.direction,
                extended=entry.frame.extended,
                bus=entry.bus,
            )
            for entry in entries
        ]

    def _load_sample_file(self, path: Path) -> list[ReplayItem]:
        """Load a demo session JSON file ({'frames': [FRAME...]} or a bare list)."""
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            raise SemanticError(f"cannot read sample log {path}: {exc}") from exc
        frames = raw.get("frames") if isinstance(raw, dict) else raw
        if not isinstance(frames, list):
            raise SemanticError(f"sample log {path} has no 'frames' list")
        items: list[ReplayItem] = []
        for i, entry in enumerate(frames):
            if not isinstance(entry, dict) or "can_id" not in entry or "timestamp" not in entry:
                raise SemanticError(f"sample log {path}: frame #{i} is malformed")
            data = [int(b) for b in entry.get("data", [])][: 8]
            items.append(
                ReplayItem(
                    timestamp=float(entry["timestamp"]),
                    can_id=int(entry["can_id"]),
                    dlc=int(entry.get("dlc", len(data))),
                    data=tuple(data),
                    direction=str(entry.get("direction", "tx")),
                    extended=bool(entry.get("extended", False)),
                    bus=entry.get("bus"),
                )
            )
        return items

    async def _run(self, items: list[ReplayItem], token: int) -> None:
        """Replay task: inject frames honoring the original gaps / speed."""
        default_bus = self._first_bus_name()
        previous_ts: float | None = None
        try:
            for item in items:
                if self._run_token != token:
                    break
                if previous_ts is not None:
                    gap = item.timestamp - previous_ts
                    if gap > 0:
                        delay = gap / max(self._speed, 0.001)
                    else:
                        # Simultaneous frames (same millisecond): keep a small
                        # spacing so the replay stays controllable.
                        delay = _MIN_BURST_GAP_S
                    if not await self._delay(delay, token):
                        break
                if self._run_token != token:
                    break
                bus = item.bus if item.bus else default_bus
                if bus is None:
                    break
                try:
                    self._simulation.engine.send_frame(
                        bus_name=bus,
                        can_id=item.can_id,
                        dlc=item.dlc,
                        data=item.data,
                        extended=item.extended,
                        direction=item.direction,
                    )
                except EngineError as exc:
                    LOGGER.warning("replay aborted: %s", exc)
                    break
                previous_ts = item.timestamp
        finally:
            self._state = "stopped"
            self._task = None

    def _first_bus_name(self) -> str | None:
        buses = self._simulation.engine.buses()
        return buses[0].name if buses else None

    async def _delay(self, seconds: float, token: int) -> bool:
        """Wait for ``seconds`` honoring pause/stop; False when the run is over."""
        assert self._pause_event is not None
        deadline = time.monotonic() + seconds
        while self._run_token == token:
            await self._pause_event.wait()
            if self._run_token != token:
                return False
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return True
            await asyncio.sleep(min(remaining, _POLL_S))
        return False


def replay_item_from_frame(frame: Frame, bus: str) -> ReplayItem:
    """Helper for tests/tools: build a ReplayItem from an engine Frame."""
    return ReplayItem(
        timestamp=frame.timestamp,
        can_id=frame.can_id,
        dlc=frame.dlc,
        data=tuple(frame.data[: frame.dlc]),
        direction=frame.direction,
        extended=frame.extended,
        bus=bus,
    )
