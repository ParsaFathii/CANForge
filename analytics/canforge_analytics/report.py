# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Report generation: JSON summary, CSV per-ID table and Markdown report.

All output is deterministic: dictionaries are built in a fixed insertion
order, tables are sorted by ``can_id`` (or bucket index) and floats are
rounded before rendering.  Markdown tables show timestamps relative to the
session start (seconds); the JSON report keeps absolute timestamps.
"""

from __future__ import annotations

import csv
import io
import json
from collections.abc import Mapping
from dataclasses import dataclass

from . import VERSION
from .anomalies import BUCKET_SECONDS as DEFAULT_BUCKET_SECONDS
from .anomalies import BURST_RATIO, GAP_RATIO, Anomaly, detect_anomalies
from .decode import SignalDatabase
from .loader import LogSession, load_preset, load_session
from .stats import SessionStats, SignalStat, compute_signal_stats, compute_stats
from .timeseries import Bucket, bucketize

RENDER_FORMATS = ("json", "csv", "markdown")

PER_ID_CSV_HEADER = (
    "can_id",
    "can_id_hex",
    "frames",
    "share_pct",
    "bytes",
    "tx",
    "rx",
    "error",
    "first_timestamp",
    "last_timestamp",
)


@dataclass(frozen=True, slots=True)
class Analysis:
    """Everything needed to render a report for one session."""

    session: LogSession
    stats: SessionStats
    signal_stats: tuple[SignalStat, ...]
    buckets: tuple[Bucket, ...]
    anomalies: tuple[Anomaly, ...]
    expected_periods: dict[int, float]
    database: SignalDatabase | None
    preset_name: str | None

    @property
    def dbc_namespace(self) -> str | None:
        """Namespace of the signal database, when one was provided."""
        return self.database.namespace if self.database is not None else None


def analyze(
    session: LogSession,
    database: SignalDatabase | None = None,
    expected_periods: Mapping[int, float] | None = None,
    preset_name: str | None = None,
) -> Analysis:
    """Run the full analysis pipeline over a loaded session."""
    stats = compute_stats(session)
    signal_stats = compute_signal_stats(session, database) if database is not None else ()
    buckets = tuple(bucketize(session.frames, DEFAULT_BUCKET_SECONDS))
    anomalies = tuple(detect_anomalies(session, expected_periods))
    return Analysis(
        session=session,
        stats=stats,
        signal_stats=signal_stats,
        buckets=buckets,
        anomalies=anomalies,
        expected_periods=dict(expected_periods or {}),
        database=database,
        preset_name=preset_name,
    )


# ---------------------------------------------------------------------------
# JSON
# ---------------------------------------------------------------------------


def _signal_to_dict(stat: SignalStat) -> dict[str, object]:
    """JSON shape of one signal statistic entry."""
    return {
        "can_id": stat.can_id,
        "can_id_hex": f"0x{stat.can_id:x}",
        "message": stat.message_name,
        "signal": stat.signal_name,
        "unit": stat.unit,
        "min": round(stat.minimum, 6),
        "max": round(stat.maximum, 6),
        "mean": round(stat.mean, 6),
        "last": round(stat.last, 6),
        "samples": stat.samples,
    }


def _anomaly_to_dict(anomaly: Anomaly) -> dict[str, object]:
    """JSON shape of one anomaly entry."""
    return {
        "kind": anomaly.kind,
        "severity": anomaly.severity,
        "can_id": anomaly.can_id,
        "can_id_hex": None if anomaly.can_id is None else f"0x{anomaly.can_id:x}",
        "title": anomaly.title,
        "evidence": anomaly.evidence,
        "explanation": anomaly.explanation,
    }


def to_json(analysis: Analysis) -> str:
    """Render the full analysis as an indented JSON document."""
    stats = analysis.stats
    session_payload: dict[str, object] = {
        "total_frames": stats.total_frames,
        "error_frames": stats.error_frames,
        "total_bytes": stats.total_bytes,
        "duration_s": round(stats.duration_s, 3),
        "first_timestamp": stats.first_timestamp,
        "last_timestamp": stats.last_timestamp,
        "frames_per_second": round(stats.frames_per_second, 3),
        "bytes_per_second": round(stats.bytes_per_second, 3),
        "direction_counts": dict(stats.direction_counts),
        "dlc_distribution": dict(stats.dlc_distribution),
    }
    per_id: list[dict[str, object]] = []
    for entry in stats.per_id:
        message_def = analysis.database.message_for(entry.can_id) if analysis.database else None
        per_id.append(
            {
                "can_id": entry.can_id,
                "can_id_hex": f"0x{entry.can_id:x}",
                "message": message_def.name if message_def is not None else None,
                "frames": entry.frames,
                "share_pct": round(entry.share_pct, 3),
                "bytes": entry.bytes,
                "tx": entry.directions["tx"],
                "rx": entry.directions["rx"],
                "error": entry.error_frames,
                "dlc_min": entry.dlc_min,
                "dlc_max": entry.dlc_max,
                "first_timestamp": entry.first_timestamp,
                "last_timestamp": entry.last_timestamp,
                "byte_stats": [
                    {
                        "position": byte.position,
                        "min": byte.minimum,
                        "max": byte.maximum,
                        "mean": round(byte.mean, 3),
                        "samples": byte.samples,
                    }
                    for byte in entry.byte_stats
                ],
            }
        )
    document = {
        "tool": "canforge-analytics",
        "version": VERSION,
        "source": analysis.session.source,
        "format": analysis.session.format,
        "frames_loaded": len(analysis.session.frames),
        "load_warnings": [str(warning) for warning in analysis.session.warnings],
        "session": session_payload,
        "per_id": per_id,
        "signals": [_signal_to_dict(stat) for stat in analysis.signal_stats],
        "time_series": {
            "bucket_seconds": DEFAULT_BUCKET_SECONDS,
            "bucket_count": len(analysis.buckets),
            "mean_frames_per_bucket": (
                round(
                    sum(bucket.frame_count for bucket in analysis.buckets) / len(analysis.buckets),
                    3,
                )
                if analysis.buckets
                else 0.0
            ),
            "buckets": [
                {
                    "index": bucket.index,
                    "start_s": round(bucket.start_s, 3),
                    "end_s": round(bucket.end_s, 3),
                    "frames": bucket.frame_count,
                    "bytes": bucket.byte_count,
                    "distinct_ids": bucket.distinct_ids,
                }
                for bucket in analysis.buckets
            ],
        },
        "anomaly_detection": {
            "preset": analysis.preset_name,
            "gap_threshold_ratio": GAP_RATIO,
            "burst_threshold_ratio": BURST_RATIO,
            "expected_periods_s": {
                str(can_id): round(period, 6)
                for can_id, period in sorted(analysis.expected_periods.items())
            },
            "anomaly_count": len(analysis.anomalies),
            "anomalies": [_anomaly_to_dict(anomaly) for anomaly in analysis.anomalies],
        },
    }
    return json.dumps(document, indent=2) + "\n"


# ---------------------------------------------------------------------------
# CSV (per-ID table)
# ---------------------------------------------------------------------------


def per_id_csv(stats: SessionStats) -> str:
    """Render the per-CAN-ID table as CSV (ascending can_id)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(PER_ID_CSV_HEADER)
    for entry in stats.per_id:
        writer.writerow(
            [
                entry.can_id,
                f"0x{entry.can_id:x}",
                entry.frames,
                f"{entry.share_pct:.2f}",
                entry.bytes,
                entry.directions["tx"],
                entry.directions["rx"],
                entry.error_frames,
                f"{entry.first_timestamp:.3f}",
                f"{entry.last_timestamp:.3f}",
            ]
        )
    return buffer.getvalue()


def to_csv(analysis: Analysis) -> str:
    """Render the per-CAN-ID table of the analysis as CSV."""
    return per_id_csv(analysis.stats)


# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------


def _md_table(headers: list[str], rows: list[list[str]]) -> list[str]:
    """Build a GitHub-style Markdown table as a list of lines."""
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return lines


def _fmt(value: float, digits: int = 2) -> str:
    """Fixed-precision float formatting for Markdown cells."""
    return f"{value:.{digits}f}"


def _ev(value: object) -> str:
    """Format an evidence value for Markdown."""
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def to_markdown(analysis: Analysis) -> str:
    """Render the full analysis as a Markdown report."""
    stats = analysis.stats
    session = analysis.session
    lines: list[str] = []
    lines.append("# CANForge Analytics Report")
    lines.append("")
    lines.append(f"- **Source:** `{session.source}` ({session.format})")
    lines.append(f"- **Frames loaded:** {stats.total_frames}")
    if analysis.dbc_namespace is not None:
        lines.append(f"- **Signal database:** {analysis.dbc_namespace}")
    if analysis.preset_name is not None:
        lines.append(f"- **Preset:** {analysis.preset_name}")
    lines.append("")

    # -- Session Overview ---------------------------------------------------
    lines.append("## Session Overview")
    lines.append("")
    rows = [
        ["Total frames", str(stats.total_frames)],
        ["Error frames", str(stats.error_frames)],
        ["Total payload bytes", str(stats.total_bytes)],
        ["Session duration", f"{stats.duration_s:.3f} s"],
        [
            "First / last timestamp",
            (
                f"{stats.first_timestamp:.3f} / {stats.last_timestamp:.3f}"
                if stats.first_timestamp is not None and stats.last_timestamp is not None
                else "-"
            ),
        ],
        ["Frames per second", _fmt(stats.frames_per_second, 3)],
        ["Bytes per second", _fmt(stats.bytes_per_second, 3)],
        ["TX / RX frames", f"{stats.direction_counts['tx']} / {stats.direction_counts['rx']}"],
        ["CAN IDs seen", str(len(stats.per_id))],
    ]
    lines.extend(_md_table(["Metric", "Value"], rows))
    lines.append("")
    if session.warnings:
        lines.append(f"Load warnings ({len(session.warnings)}):")
        for warning in session.warnings:
            lines.append(f"- {warning}")
    else:
        lines.append("Load warnings: none.")
    lines.append("")

    # -- Traffic -------------------------------------------------------------
    lines.append("## Traffic")
    lines.append("")
    lines.append(
        f"- Direction split: {stats.direction_counts['tx']} tx, {stats.direction_counts['rx']} rx."
    )
    if stats.dlc_distribution:
        dlc_text = ", ".join(
            f"{dlc} -> {count} frames" for dlc, count in stats.dlc_distribution.items()
        )
        lines.append(f"- DLC distribution: {dlc_text}.")
    top = stats.top_ids(5)
    if top:
        busiest = ", ".join(
            f"{entry.can_id_hex} ({entry.frames} frames, {entry.share_pct:.1f}%)"
            for entry in top
        )
        lines.append(f"- Busiest IDs: {busiest}.")
    lines.append("")

    # -- Per-ID Table ----------------------------------------------------------
    lines.append("## Per-ID Table")
    lines.append("")
    start = stats.first_timestamp if stats.first_timestamp is not None else 0.0
    rows = []
    for entry in stats.per_id:
        message_def = analysis.database.message_for(entry.can_id) if analysis.database else None
        message = message_def.name if message_def is not None else "-"
        rows.append(
            [
                str(entry.can_id),
                entry.can_id_hex,
                message,
                str(entry.frames),
                f"{entry.share_pct:.2f}%",
                str(entry.bytes),
                str(entry.directions["tx"]),
                str(entry.directions["rx"]),
                str(entry.error_frames),
                f"{entry.first_timestamp - start:.3f}",
                f"{entry.last_timestamp - start:.3f}",
            ]
        )
    lines.extend(
        _md_table(
            [
                "CAN ID",
                "Hex",
                "Message",
                "Frames",
                "Share",
                "Bytes",
                "TX",
                "RX",
                "Err",
                "First (s)",
                "Last (s)",
            ],
            rows,
        )
    )
    lines.append("")
    byte_rows: list[list[str]] = []
    for entry in stats.per_id:
        for byte in entry.byte_stats:
            byte_rows.append(
                [
                    entry.can_id_hex,
                    str(byte.position),
                    str(byte.minimum),
                    str(byte.maximum),
                    _fmt(byte.mean, 3),
                    str(byte.samples),
                ]
            )
    if byte_rows:
        lines.append("### Payload byte statistics")
        lines.append("")
        lines.extend(_md_table(["CAN ID", "Byte", "Min", "Max", "Mean", "Samples"], byte_rows))
        lines.append("")

    # -- Signals -----------------------------------------------------------------
    lines.append("## Signals")
    lines.append("")
    if analysis.signal_stats:
        by_message: dict[tuple[int, str], list[SignalStat]] = {}
        for stat in analysis.signal_stats:
            by_message.setdefault((stat.can_id, stat.message_name), []).append(stat)
        lines.append(
            f"Decoded with signal database **{analysis.dbc_namespace}** "
            f"({len(analysis.signal_stats)} signals across {len(by_message)} messages)."
        )
        lines.append("")
        for (can_id, message_name), signal_list in sorted(by_message.items()):
            lines.append(f"### {message_name} — 0x{can_id:x}")
            lines.append("")
            rows = [
                [
                    stat.signal_name,
                    stat.unit or "-",
                    _fmt(stat.minimum, 2),
                    _fmt(stat.maximum, 2),
                    _fmt(stat.mean, 2),
                    _fmt(stat.last, 2),
                    str(stat.samples),
                ]
                for stat in signal_list
            ]
            lines.extend(_md_table(["Signal", "Unit", "Min", "Max", "Mean", "Last", "Samples"], rows))
            lines.append("")
    else:
        lines.append(
            "No signal database was provided; pass `--dbc FILE` to decode signal values."
        )
        lines.append("")

    # -- Time Series ----------------------------------------------------------
    lines.append("## Time Series")
    lines.append("")
    if analysis.buckets:
        total = sum(bucket.frame_count for bucket in analysis.buckets)
        mean = total / len(analysis.buckets)
        lines.append(
            f"{DEFAULT_BUCKET_SECONDS:.1f} s buckets, {len(analysis.buckets)} buckets, "
            f"mean {mean:.1f} frames/bucket."
        )
        lines.append("")
        rows = [
            [
                str(bucket.index),
                _fmt(bucket.start_s, 2),
                _fmt(bucket.end_s, 2),
                str(bucket.frame_count),
                str(bucket.byte_count),
                str(bucket.distinct_ids),
            ]
            for bucket in analysis.buckets
        ]
        lines.extend(
            _md_table(["Bucket", "Start (s)", "End (s)", "Frames", "Bytes", "Distinct IDs"], rows)
        )
    else:
        lines.append("No frames; no time buckets.")
    lines.append("")

    # -- Anomalies ----------------------------------------------------------------
    lines.append("## Anomalies")
    lines.append("")
    if analysis.anomalies:
        for anomaly in analysis.anomalies:
            lines.append(f"- **[{anomaly.severity}] {anomaly.kind}** — {anomaly.title}")
            for key, value in anomaly.evidence.items():
                lines.append(f"  - {key}: {_ev(value)}")
            lines.append(f"  - {anomaly.explanation}")
    else:
        lines.append(
            "No anomalies detected. Heuristics checked: periodic gaps, error frames, "
            "ID disappearance, burst rates."
        )
    lines.append("")
    return "\n".join(lines)


def render(analysis: Analysis, fmt: str) -> str:
    """Render an analysis in one of the report formats (json|csv|markdown)."""
    if fmt == "json":
        return to_json(analysis)
    if fmt == "csv":
        return to_csv(analysis)
    if fmt == "markdown":
        return to_markdown(analysis)
    raise ValueError(f"unknown report format {fmt!r} (expected one of {RENDER_FORMATS})")


def analyze_file(
    log_path: str,
    dbc_path: str | None = None,
    preset_path: str | None = None,
) -> Analysis:
    """Convenience helper: load files and run the full analysis pipeline."""
    session = load_session(log_path)
    database = SignalDatabase.from_file(dbc_path) if dbc_path else None
    expected_periods = None
    preset_name = None
    if preset_path:
        preset = load_preset(preset_path)
        expected_periods = preset.periods
        preset_name = preset.name
    return analyze(
        session,
        database=database,
        expected_periods=expected_periods,
        preset_name=preset_name,
    )
