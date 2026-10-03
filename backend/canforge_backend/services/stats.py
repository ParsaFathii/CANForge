# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Statistics collector: sliding 1-second window semantics (worklog
Clarification #3) computed on the Python side, identically for native and
fallback engines.

- frames_per_second / bytes_per_second: frames whose timestamp falls within the
  last 1.0 s of the measurement instant (bytes = payload bytes, i.e. sum of dlc).
- bus_utilization_pct: sum(cf_frame_wire_bits) of the window frames divided by
  the bus bitrate, times 100, summed across buses (wire bits = 47 + 8*dlc for
  standard frames, 67 + 8*dlc for extended frames).
- history: one sample per second {t, fps, bytes_per_second}; the last 600
  samples are kept.
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Iterable

from ..engine.base import Frame

HISTORY_LIMIT = 600
WINDOW_S = 1.0


class StatsCollector:
    """Accumulates per-session frame statistics for the REST and WS layers."""

    def __init__(self) -> None:
        """Create an empty collector (no session started yet)."""
        self._window: deque[tuple[float, int, int, int]] = deque()  # (ts, dlc, wire_bits, bitrate)
        self._per_id_counts: dict[str, int] = {}
        self._total_frames = 0
        self._error_frames = 0
        self._history: list[dict[str, float]] = []
        self._start_wall = 0.0
        self._frozen_end: float | None = None
        self._bus_bitrates: dict[str, int] = {}

    # -- session lifecycle -----------------------------------------------------

    def begin(self) -> None:
        """Reset all counters for a new session (called on simulation start)."""
        self._window.clear()
        self._per_id_counts.clear()
        self._history.clear()
        self._total_frames = 0
        self._error_frames = 0
        self._start_wall = time.time()
        self._frozen_end = None
        self._bus_bitrates = {}

    def freeze(self) -> None:
        """Freeze the measurement instant (called on simulation stop)."""
        self._frozen_end = time.time()

    def set_bus_bitrates(self, bitrates: dict[str, int]) -> None:
        """Register the bus bitrates used for utilization calculations."""
        self._bus_bitrates = dict(bitrates)

    # -- intake ------------------------------------------------------------------

    def on_frame(self, frame: Frame, bus: str) -> None:
        """Account for one observed frame."""
        bitrate = self._bus_bitrates.get(bus, 0)
        self._window.append((frame.timestamp, frame.dlc, frame.wire_bits, bitrate))
        self._total_frames += 1
        if frame.error:
            self._error_frames += 1
        key = f"0x{frame.can_id:x}"
        self._per_id_counts[key] = self._per_id_counts.get(key, 0) + 1

    # -- measurement ---------------------------------------------------------------

    def _measure_end(self, running: bool) -> float:
        """The window end instant: now while running, frozen end after stop."""
        if self._frozen_end is not None:
            return self._frozen_end
        return time.time() if running else 0.0

    def _prune(self, end: float) -> None:
        """Drop window entries older than WINDOW_S before the end instant."""
        while self._window and self._window[0][0] < end - WINDOW_S:
            self._window.popleft()

    def snapshot(self, running: bool, active_ecu_count: int = 0) -> dict[str, object]:
        """Build the REST/WS statistics payload (works while running and after stop)."""
        end = self._measure_end(running)
        if self._start_wall == 0.0:
            return {
                "total_frames": 0,
                "frames_per_second": 0.0,
                "bytes_per_second": 0.0,
                "bus_utilization_pct": 0.0,
                "error_frames": 0,
                "active_ecu_count": 0,
                "uptime_s": 0.0,
                "per_id_counts": {},
                "history": [],
            }
        self._prune(end)
        fps = len(self._window) / WINDOW_S
        bytes_per_second = sum(dlc for _, dlc, _, _ in self._window) / WINDOW_S
        utilization = 0.0
        for _, _, bits, bitrate in self._window:
            if bitrate:
                utilization += bits / bitrate * 100.0
        uptime = max(0.0, end - self._start_wall) if end else 0.0
        return {
            "total_frames": self._total_frames,
            "frames_per_second": round(fps, 2),
            "bytes_per_second": round(bytes_per_second, 2),
            "bus_utilization_pct": round(utilization, 4),
            "error_frames": self._error_frames,
            "active_ecu_count": active_ecu_count,
            "uptime_s": round(uptime, 3),
            "per_id_counts": dict(self._per_id_counts),
            "history": list(self._history),
        }

    def record_history_sample(self) -> None:
        """Append a 1-second history sample (t = seconds since session start)."""
        if self._start_wall == 0.0:
            return
        end = self._measure_end(True)
        self._prune(end)
        sample = {
            "t": round(max(0.0, end - self._start_wall), 3),
            "fps": round(len(self._window) / WINDOW_S, 2),
            "bytes_per_second": round(sum(dlc for _, dlc, _, _ in self._window) / WINDOW_S, 2),
        }
        self._history.append(sample)
        if len(self._history) > HISTORY_LIMIT:
            del self._history[: len(self._history) - HISTORY_LIMIT]

    @property
    def history(self) -> list[dict[str, float]]:
        """The recorded history samples (oldest first)."""
        return list(self._history)

    @property
    def total_frames(self) -> int:
        """Total frames observed since session start."""
        return self._total_frames

    def summary(self) -> dict[str, float]:
        """Stop-summary block: duration/total/average fps (0 when no session)."""
        end = self._frozen_end or time.time()
        if self._start_wall == 0.0 or end <= self._start_wall:
            return {"duration_s": 0.0, "total_frames": 0, "avg_frames_per_second": 0.0}
        duration = end - self._start_wall
        return {
            "duration_s": round(duration, 3),
            "total_frames": self._total_frames,
            "avg_frames_per_second": round(self._total_frames / duration, 2) if duration else 0.0,
        }


def history_samples(history: Iterable[dict[str, float]]) -> list[dict[str, float]]:
    """Normalize raw history dicts (kept for API typing symmetry)."""
    return [dict(sample) for sample in history]
