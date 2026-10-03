# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Time series helpers: fixed-width bucket aggregation and inter-arrival gaps."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from .loader import FrameRecord


@dataclass(frozen=True, slots=True)
class Bucket:
    """One time bucket of the session (start/end relative to the first frame)."""

    index: int
    start_s: float
    end_s: float
    frame_count: int
    byte_count: int
    distinct_ids: int


def bucketize(
    frames: Sequence[FrameRecord], bucket_seconds: float = 1.0
) -> list[Bucket]:
    """Aggregate frames into fixed-width buckets starting at the first frame.

    The first frame's timestamp marks ``t0``; bucket ``i`` covers
    ``[t0 + i*bucket_seconds, t0 + (i+1)*bucket_seconds)``.  Buckets are
    emitted for the whole session span, including empty ones (frame_count 0),
    so downstream rate analysis sees the quiet periods too.  Frames are sorted
    by ``(timestamp, can_id)`` internally, so input order does not matter.
    """
    if bucket_seconds <= 0:
        raise ValueError(f"bucket_seconds must be positive, got {bucket_seconds}")
    if not frames:
        return []
    ordered = sorted(frames, key=lambda frame: (frame.timestamp, frame.can_id))
    t0 = ordered[0].timestamp
    t_max = ordered[-1].timestamp
    count = math.floor((t_max - t0) / bucket_seconds) + 1
    frame_counts = [0] * count
    byte_counts = [0] * count
    seen_ids: list[set[int]] = [set() for _ in range(count)]
    for frame in ordered:
        index = math.floor((frame.timestamp - t0) / bucket_seconds)
        if index >= count:  # float-noise guard at the right edge
            index = count - 1
        index = max(index, 0)
        frame_counts[index] += 1
        byte_counts[index] += frame.dlc
        seen_ids[index].add(frame.can_id)
    return [
        Bucket(
            index=i,
            start_s=i * bucket_seconds,
            end_s=(i + 1) * bucket_seconds,
            frame_count=frame_counts[i],
            byte_count=byte_counts[i],
            distinct_ids=len(seen_ids[i]),
        )
        for i in range(count)
    ]


def inter_arrival_gaps(frames: Sequence[FrameRecord]) -> dict[int, list[float]]:
    """Per-CAN-ID inter-arrival gaps (seconds), IDs sorted ascending.

    Timestamps of each CAN ID are sorted before differencing, so out-of-order
    input still yields correct gaps.  An ID with fewer than two frames simply
    has no gaps.
    """
    by_id: dict[int, list[float]] = {}
    for frame in frames:
        by_id.setdefault(frame.can_id, []).append(frame.timestamp)
    gaps: dict[int, list[float]] = {}
    for can_id in sorted(by_id):
        timestamps = sorted(by_id[can_id])
        gaps[can_id] = [
            timestamps[i + 1] - timestamps[i] for i in range(len(timestamps) - 1)
        ]
    return gaps


def percentile(values: Sequence[float], q: float) -> float:
    """Linear-interpolation percentile (``q`` in 0..100); 0.0 for empty input."""
    if not 0 <= q <= 100:
        raise ValueError(f"percentile q must be within 0..100, got {q}")
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * (q / 100.0)
    lower = math.floor(rank)
    upper = math.ceil(rank)
    if lower == upper:
        return ordered[lower]
    weight = rank - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight
