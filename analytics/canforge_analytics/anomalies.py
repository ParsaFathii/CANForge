# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Documented traffic anomaly heuristics for a loaded session.

Every heuristic is deterministic and evidence-based: each result carries a
severity, a machine-readable evidence dict and a human explanation.  When a
heuristic finds nothing, no anomaly is emitted — findings are never invented.

Heuristics (in detection order):

1. ``periodic_gap`` (severity *warning*) — for every CAN ID with a known
   expected period (from an ECU preset such as ``demo_vehicle.json``) and at
   least ``MIN_GAPS`` observed inter-arrival gaps, the anomaly fires when the
   p95 gap **or** the maximum gap exceeds ``GAP_RATIO`` (2.5x) the expected
   period.  The p95 test catches sustained jitter (many late arrivals); the
   maximum-gap test catches a single transmitter outage, which a high
   percentile alone can miss on small samples.
2. ``error_frame`` (severity *critical*) — the session contains frames with
   ``flags.error == true`` (bus fault events).
3. ``id_disappearance`` (severity *warning*) — a CAN ID seen in the first
   half of the session (``timestamp <= midpoint``) that never appears in the
   second half, suggesting the ECU went offline.  Error frames are excluded
   from this check because they are fault events, not message sources.
4. ``burst`` (severity *warning*) — a 1-second bucket whose frame count
   exceeds ``BURST_RATIO`` (3x) the mean bucket rate (the mean includes empty
   buckets across the whole session span).

Heuristic parameters are module constants and reported in the evidence.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from .loader import FrameRecord, LogSession
from .timeseries import bucketize, inter_arrival_gaps, percentile

GAP_RATIO = 2.5
BURST_RATIO = 3.0
MIN_GAPS = 3
BUCKET_SECONDS = 1.0

KIND_PERIODIC_GAP = "periodic_gap"
KIND_ERROR_FRAME = "error_frame"
KIND_ID_DISAPPEARANCE = "id_disappearance"
KIND_BURST = "burst"

EvidenceValue = str | int | float | list[str]
Evidence = dict[str, EvidenceValue]


@dataclass(frozen=True, slots=True)
class Anomaly:
    """One detected anomaly with evidence, severity and human explanation."""

    kind: str
    severity: str
    title: str
    can_id: int | None
    evidence: Evidence
    explanation: str


def _round(value: float, digits: int = 6) -> float:
    """Deterministic rounding used for all evidence floats."""
    return round(value, digits)


def _check_periodic_gaps(
    frames: tuple[FrameRecord, ...],
    expected_periods: Mapping[int, float],
    out: list[Anomaly],
) -> None:
    """Heuristic 1: inter-arrival gaps of periodic IDs vs expected periods."""
    if not expected_periods:
        return
    gaps_by_id = inter_arrival_gaps(frames)
    for can_id in sorted(gaps_by_id):
        expected = expected_periods.get(can_id)
        if expected is None or expected <= 0:
            continue
        gaps = gaps_by_id[can_id]
        if len(gaps) < MIN_GAPS:
            continue
        threshold = GAP_RATIO * expected
        p95 = percentile(gaps, 95)
        worst = max(gaps)
        p95_ratio = p95 / expected
        max_ratio = worst / expected
        if p95 <= threshold and worst <= threshold:
            continue
        triggered = "p95" if p95 > threshold else "max"
        hex_id = f"0x{can_id:x}"
        out.append(
            Anomaly(
                kind=KIND_PERIODIC_GAP,
                severity="warning",
                title=f"Periodic gap on CAN ID {hex_id}",
                can_id=can_id,
                evidence={
                    "can_id": can_id,
                    "can_id_hex": hex_id,
                    "expected_period_s": _round(expected),
                    "threshold_s": _round(threshold),
                    "threshold_ratio": GAP_RATIO,
                    "p95_gap_s": _round(p95),
                    "max_gap_s": _round(worst),
                    "p95_ratio": _round(p95_ratio, 2),
                    "max_ratio": _round(max_ratio, 2),
                    "gap_samples": len(gaps),
                    "triggered_by": triggered,
                },
                explanation=(
                    f"CAN ID {hex_id} is expected every {expected:.3f} s but shows irregular "
                    f"arrivals: the p95 inter-arrival gap is {p95:.3f} s and the worst gap is "
                    f"{worst:.3f} s ({max_ratio:.1f}x the expected period, threshold "
                    f"{GAP_RATIO}x, detected via {triggered}). The transmitter may have "
                    "stalled or frames may have been dropped."
                ),
            )
        )


def _check_error_frames(
    frames: tuple[FrameRecord, ...], first_timestamp: float | None, out: list[Anomaly]
) -> None:
    """Heuristic 2: presence of error frames in the log."""
    error_frames = [frame for frame in frames if frame.error]
    if not error_frames:
        return
    involved = sorted({frame.can_id for frame in error_frames})
    first_seen = min(frame.timestamp for frame in error_frames)
    last_seen = max(frame.timestamp for frame in error_frames)
    relative_first = first_seen - first_timestamp if first_timestamp is not None else 0.0
    relative_last = last_seen - first_timestamp if first_timestamp is not None else 0.0
    out.append(
        Anomaly(
            kind=KIND_ERROR_FRAME,
            severity="critical",
            title=f"{len(error_frames)} error frame(s) recorded",
            can_id=None,
            evidence={
                "count": len(error_frames),
                "can_ids": [f"0x{can_id:x}" for can_id in involved],
                "first_seen_s": _round(relative_first),
                "last_seen_s": _round(relative_last),
            },
            explanation=(
                f"{len(error_frames)} frame(s) carry the error flag (first at "
                f"{relative_first:.3f} s into the session). Error frames mark bus fault "
                "conditions such as a controller entering the error passive state. "
                "This is synthetic simulation data."
            ),
        )
    )


def _check_id_disappearance(
    frames: tuple[FrameRecord, ...],
    first_timestamp: float | None,
    last_timestamp: float | None,
    out: list[Anomaly],
) -> None:
    """Heuristic 3: CAN IDs that stop appearing in the second half."""
    if first_timestamp is None or last_timestamp is None:
        return
    duration = last_timestamp - first_timestamp
    if duration <= 0:
        return
    midpoint = first_timestamp + duration / 2.0
    first_half: dict[int, int] = {}
    second_half: set[int] = set()
    for frame in frames:
        if frame.error:
            continue
        if frame.timestamp <= midpoint:
            first_half[frame.can_id] = first_half.get(frame.can_id, 0) + 1
        else:
            second_half.add(frame.can_id)
    for can_id in sorted(first_half):
        if can_id in second_half:
            continue
        last_seen = max(
            frame.timestamp for frame in frames if not frame.error and frame.can_id == can_id
        )
        hex_id = f"0x{can_id:x}"
        relative_last = last_seen - first_timestamp
        out.append(
            Anomaly(
                kind=KIND_ID_DISAPPEARANCE,
                severity="warning",
                title=f"CAN ID {hex_id} disappeared",
                can_id=can_id,
                evidence={
                    "can_id": can_id,
                    "can_id_hex": hex_id,
                    "frames_first_half": first_half[can_id],
                    "last_seen_s": _round(relative_last),
                    "midpoint_s": _round(duration / 2.0),
                },
                explanation=(
                    f"CAN ID {hex_id} was active in the first half of the session "
                    f"({first_half[can_id]} frames, last seen at {relative_last:.3f} s) but "
                    "sent nothing in the second half. The ECU may have gone offline or "
                    "been disconnected."
                ),
            )
        )


def _check_bursts(frames: tuple[FrameRecord, ...], out: list[Anomaly]) -> None:
    """Heuristic 4: buckets whose rate exceeds 3x the mean bucket rate."""
    buckets = bucketize(frames, BUCKET_SECONDS)
    if not buckets:
        return
    total = sum(bucket.frame_count for bucket in buckets)
    mean = total / len(buckets)
    if mean <= 0:
        return
    threshold = BURST_RATIO * mean
    for bucket in buckets:
        if bucket.frame_count <= threshold:
            continue
        ratio = bucket.frame_count / mean
        out.append(
            Anomaly(
                kind=KIND_BURST,
                severity="warning",
                title=f"Traffic burst in bucket {bucket.index}",
                can_id=None,
                evidence={
                    "bucket_index": bucket.index,
                    "bucket_start_s": _round(bucket.start_s),
                    "bucket_end_s": _round(bucket.end_s),
                    "bucket_frames": bucket.frame_count,
                    "mean_bucket_frames": _round(mean, 3),
                    "threshold_frames": _round(threshold, 3),
                    "threshold_ratio": BURST_RATIO,
                    "ratio": _round(ratio, 2),
                },
                explanation=(
                    f"Bucket {bucket.index} ({bucket.start_s:.2f} s to {bucket.end_s:.2f} s) "
                    f"carries {bucket.frame_count} frames — {ratio:.1f}x the mean bucket rate "
                    f"of {mean:.1f} frames per {BUCKET_SECONDS:.1f} s bucket — indicating a "
                    "traffic burst or storm."
                ),
            )
        )


def detect_anomalies(
    session: LogSession,
    expected_periods: Mapping[int, float] | None = None,
) -> list[Anomaly]:
    """Run all heuristics; returns anomalies in a fixed detection order.

    ``expected_periods`` maps ``can_id`` to the expected period in seconds
    (e.g. ``Preset.periods`` from ``load_preset``); without it the
    periodic-gap heuristic is skipped.
    """
    frames = session.frames
    first = min((frame.timestamp for frame in frames), default=None)
    last = max((frame.timestamp for frame in frames), default=None)
    out: list[Anomaly] = []
    _check_periodic_gaps(frames, expected_periods or {}, out)
    _check_error_frames(frames, first, out)
    _check_id_disappearance(frames, first, last, out)
    _check_bursts(frames, out)
    return out
