# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Session statistics: totals, rates, per-CAN-ID breakdowns and signal stats.

All computations are deterministic: frames are consumed in file order, per-ID
results are sorted by ``can_id`` and means are plain arithmetic means.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover - import cycle guard for type checkers
    from .decode import SignalDatabase
    from .loader import LogSession


@dataclass(frozen=True, slots=True)
class ByteStat:
    """Statistics of one payload byte position across the frames of one CAN ID."""

    position: int
    minimum: int
    maximum: int
    mean: float
    samples: int


@dataclass(frozen=True, slots=True)
class IdStats:
    """Traffic statistics of a single CAN identifier."""

    can_id: int
    frames: int
    bytes: int
    share_pct: float
    error_frames: int
    first_timestamp: float
    last_timestamp: float
    directions: dict[str, int]
    dlc_min: int
    dlc_max: int
    byte_stats: tuple[ByteStat, ...]

    @property
    def can_id_hex(self) -> str:
        """CAN identifier in ``0x`` hexadecimal notation."""
        return f"0x{self.can_id:x}"


@dataclass(frozen=True, slots=True)
class SessionStats:
    """Aggregated statistics of one loaded session."""

    total_frames: int
    error_frames: int
    total_bytes: int
    first_timestamp: float | None
    last_timestamp: float | None
    duration_s: float
    frames_per_second: float
    bytes_per_second: float
    direction_counts: dict[str, int]
    dlc_distribution: dict[int, int]
    per_id: tuple[IdStats, ...]

    def top_ids(self, n: int = 10) -> list[IdStats]:
        """The ``n`` busiest CAN IDs (by frame count, ties broken by can_id)."""
        ranked = sorted(self.per_id, key=lambda item: (-item.frames, item.can_id))
        return ranked[:n]


@dataclass(frozen=True, slots=True)
class SignalStat:
    """Physical-value statistics of one signal across a session."""

    can_id: int
    message_name: str
    signal_name: str
    unit: str
    minimum: float
    maximum: float
    mean: float
    last: float
    samples: int


class _Accumulator:
    """Running min/max/sum/last accumulator for one signal."""

    def __init__(self) -> None:
        self.minimum = float("inf")
        self.maximum = float("-inf")
        self.total = 0.0
        self.last = 0.0
        self.samples = 0

    def update(self, value: float) -> None:
        """Fold one physical value into the accumulator."""
        self.minimum = min(self.minimum, value)
        self.maximum = max(self.maximum, value)
        self.total += value
        self.last = value
        self.samples += 1


def compute_stats(session: LogSession) -> SessionStats:
    """Compute frame-level session statistics.

    The duration is ``last_timestamp - first_timestamp``; rates are
    ``total / duration`` and defined as 0.0 when the duration is zero
    (empty session or all frames sharing one timestamp).
    """
    frames = session.frames
    total = len(frames)
    error_frames = sum(1 for frame in frames if frame.error)
    total_bytes = sum(frame.dlc for frame in frames)
    first = min((frame.timestamp for frame in frames), default=None)
    last = max((frame.timestamp for frame in frames), default=None)
    duration = 0.0
    if first is not None and last is not None:
        duration = max(0.0, last - first)
    fps = total / duration if duration > 0 else 0.0
    bps = total_bytes / duration if duration > 0 else 0.0

    direction_counts = {"tx": 0, "rx": 0}
    dlc_counts: dict[int, int] = {}
    grouped: dict[int, list] = {}
    for frame in frames:
        direction_counts[frame.direction] += 1
        dlc_counts[frame.dlc] = dlc_counts.get(frame.dlc, 0) + 1
        grouped.setdefault(frame.can_id, []).append(frame)

    per_id: list[IdStats] = []
    for can_id in sorted(grouped):
        id_frames = grouped[can_id]
        count = len(id_frames)
        directions = {"tx": 0, "rx": 0}
        error_count = 0
        for frame in id_frames:
            directions[frame.direction] += 1
            if frame.error:
                error_count += 1
        max_dlc = max(frame.dlc for frame in id_frames)
        byte_stats: list[ByteStat] = []
        for position in range(max_dlc):
            values = [frame.data[position] for frame in id_frames if position < frame.dlc]
            byte_stats.append(
                ByteStat(
                    position=position,
                    minimum=min(values),
                    maximum=max(values),
                    mean=sum(values) / len(values),
                    samples=len(values),
                )
            )
        per_id.append(
            IdStats(
                can_id=can_id,
                frames=count,
                bytes=sum(frame.dlc for frame in id_frames),
                share_pct=(count / total * 100.0) if total else 0.0,
                error_frames=error_count,
                first_timestamp=min(frame.timestamp for frame in id_frames),
                last_timestamp=max(frame.timestamp for frame in id_frames),
                directions=directions,
                dlc_min=min(frame.dlc for frame in id_frames),
                dlc_max=max_dlc,
                byte_stats=tuple(byte_stats),
            )
        )

    return SessionStats(
        total_frames=total,
        error_frames=error_frames,
        total_bytes=total_bytes,
        first_timestamp=first,
        last_timestamp=last,
        duration_s=duration,
        frames_per_second=fps,
        bytes_per_second=bps,
        direction_counts=direction_counts,
        dlc_distribution={dlc: dlc_counts[dlc] for dlc in sorted(dlc_counts)},
        per_id=tuple(per_id),
    )


def compute_signal_stats(session: LogSession, database: SignalDatabase) -> tuple[SignalStat, ...]:
    """Compute per-signal physical min/max/mean/last statistics.

    Frames with the error flag set are excluded (error frames are bus fault
    events, not message content).  Results are ordered by ``can_id`` and then
    by the signal definition order inside each message.
    """
    acc: dict[tuple[int, int], _Accumulator] = {}
    for frame in session.frames:
        if frame.error or not database.has_message(frame.can_id):
            continue
        decoded = database.decode(frame.can_id, frame.data)
        for index, signal in enumerate(decoded.signals):
            acc.setdefault((frame.can_id, index), _Accumulator()).update(signal.physical_value)

    stats: list[SignalStat] = []
    for message in database.messages:
        for index, signal_def in enumerate(message.signals):
            entry = acc.get((message.can_id, index))
            if entry is None or entry.samples == 0:
                continue
            stats.append(
                SignalStat(
                    can_id=message.can_id,
                    message_name=message.name,
                    signal_name=signal_def.name,
                    unit=signal_def.unit,
                    minimum=entry.minimum,
                    maximum=entry.maximum,
                    mean=entry.total / entry.samples,
                    last=entry.last,
                    samples=entry.samples,
                )
            )
    return tuple(stats)
