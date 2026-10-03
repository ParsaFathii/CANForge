# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""In-memory frame log: ring buffer, session registry and export (JSON/CSV/TXT).

Export formats (consumed by the analytics package and the /logs/export API):

- JSON: ``{"frames": [FRAME, ...]}`` with the contract FRAME objects
- CSV : header ``timestamp,channel,direction,can_id,dlc,data_hex`` and one row
        per frame (data_hex = space-separated uppercase hex, can_id decimal)
- TXT : one line per frame:
        ``<timestamp> <channel> <direction> <can_id_hex> <dlc> <data bytes...>``
        e.g. ``1700000000.123 0 tx 0x100 8 10 27 00 00 00 00 00 00``
"""

from __future__ import annotations

import csv
import io
import json
import time
from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass

from ..engine.base import Frame
from ..schemas.frames import FrameOut

EXPORT_FORMATS = ("json", "csv", "txt")
CSV_HEADER = ["timestamp", "channel", "direction", "can_id", "dlc", "data_hex"]


@dataclass(frozen=True, slots=True)
class LogEntry:
    """One stored frame plus the bus it was observed on."""

    frame: Frame
    bus: str


@dataclass(slots=True)
class SessionRecord:
    """Bookkeeping for one simulation session."""

    session_id: str
    started_at: float
    duration_s: float = 0.0
    total_frames: int = 0
    frames: list[LogEntry] | None = None  # snapshot taken on stop (ring-sized)

    def as_dict(self) -> dict[str, object]:
        """REST shape of a session entry in GET /api/v1/logs."""
        return {
            "session_id": self.session_id,
            "started_at": round(self.started_at, 3),
            "duration_s": round(self.duration_s, 3),
            "total_frames": self.total_frames,
        }


class LogStore:
    """Thread-safe ring buffer of frames plus the session registry."""

    def __init__(self, max_frames: int) -> None:
        """Create a store holding at most ``max_frames`` frames in the ring."""
        self._ring: deque[LogEntry] = deque(maxlen=max_frames)
        self._sessions: dict[str, SessionRecord] = {}
        self._session_order: list[str] = []
        self._active: SessionRecord | None = None

    # -- session lifecycle ----------------------------------------------------

    def begin_session(self, session_id: str) -> None:
        """Start a new session: clears the ring and registers the session."""
        self._ring.clear()
        record = SessionRecord(session_id=session_id, started_at=time.time())
        self._sessions[session_id] = record
        self._session_order.append(session_id)
        self._active = record

    def end_session(self) -> None:
        """Finalize the active session (snapshot frames, freeze duration)."""
        record = self._active
        if record is None:
            return
        record.duration_s = time.time() - record.started_at
        record.frames = list(self._ring)
        self._active = None

    @property
    def active_session_id(self) -> str | None:
        """Session id currently recording (None when stopped)."""
        return self._active.session_id if self._active else None

    # -- frame intake ----------------------------------------------------------

    def on_frame(self, frame: Frame, bus: str) -> None:
        """Append a frame to the ring (and count it on the active session)."""
        self._ring.append(LogEntry(frame=frame, bus=bus))
        if self._active is not None:
            self._active.total_frames += 1

    # -- queries -----------------------------------------------------------------

    @property
    def current_buffer_frames(self) -> int:
        """Number of frames currently held in the ring buffer."""
        return len(self._ring)

    def sessions(self) -> list[dict[str, object]]:
        """All sessions (oldest first) in their REST shape."""
        return [self._sessions[sid].as_dict() for sid in self._session_order]

    def latest_session_id(self) -> str | None:
        """Most recently created session id, if any."""
        return self._session_order[-1] if self._session_order else None

    def resolve_session_frames(self, session: str) -> list[LogEntry]:
        """Resolve 'current' or a session id to a list of log entries."""
        if session == "current":
            return list(self._ring)
        record = self._sessions.get(session)
        if record is None:
            raise KeyError(session)
        return list(record.frames or [])

    def get_frames(
        self,
        limit: int = 200,
        can_id: int | None = None,
        direction: str | None = None,
    ) -> tuple[list[LogEntry], int]:
        """Return (newest-first frames, matching count) from the ring buffer."""
        matching = [
            entry
            for entry in self._ring
            if (can_id is None or entry.frame.can_id == can_id)
            and (direction is None or entry.frame.direction == direction)
        ]
        total = len(matching)
        return list(reversed(matching[-limit:])), total

    # -- export -------------------------------------------------------------------

    @staticmethod
    def export_filename(session: str, fmt: str) -> str:
        """Download filename for an export request."""
        return f"canforge_session_{session}.{fmt}"

    @staticmethod
    def export_content(entries: Iterable[LogEntry], fmt: str) -> str:
        """Render log entries to the requested export format string."""
        entries = list(entries)
        if fmt == "json":
            payload = {"frames": [frame_to_dict(e.frame) for e in entries]}
            return json.dumps(payload, indent=2)
        if fmt == "csv":
            buffer = io.StringIO()
            writer = csv.writer(buffer, lineterminator="\n")
            writer.writerow(CSV_HEADER)
            for entry in entries:
                frame = entry.frame
                writer.writerow(
                    [
                        f"{frame.timestamp:.3f}",
                        frame.channel,
                        frame.direction,
                        frame.can_id,
                        frame.dlc,
                        " ".join(f"{b:02X}" for b in frame.data[: frame.dlc]),
                    ]
                )
            return buffer.getvalue()
        if fmt == "txt":
            lines = [
                f"{frame.timestamp:.3f} {frame.channel} {frame.direction} "
                f"0x{frame.can_id:x} {frame.dlc} "
                + " ".join(f"{b:02X}" for b in frame.data[: frame.dlc])
                for frame in (e.frame for e in entries)
            ]
            return "\n".join(lines) + ("\n" if lines else "")
        raise ValueError(f"unknown export format: {fmt!r} (expected json|csv|txt)")


def frame_to_dict(frame: Frame) -> dict[str, object]:
    """Convert an engine Frame into the contract FRAME dict shape."""
    out = FrameOut.build(
        can_id=frame.can_id,
        dlc=frame.dlc,
        data=frame.data,
        timestamp=frame.timestamp,
        channel=frame.channel,
        direction=frame.direction,
        extended=frame.extended,
        rtr=frame.rtr,
        error=frame.error,
    )
    return out.model_dump()
