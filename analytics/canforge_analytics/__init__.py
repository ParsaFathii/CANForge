# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""canforge_analytics — offline analytics for CANForge CAN bus session logs.

A stdlib-only Python 3.12 package that loads the export formats written by
the CANForge backend (JSON/JSONL/CSV/TXT), decodes signals with the exact
DBC-like semantics of the backend, computes traffic/time-series statistics,
runs documented anomaly heuristics and renders deterministic reports.

This package analyzes synthetic educational simulator data only; it never
interacts with a real vehicle.
"""

VERSION = "1.0.0"
__version__ = VERSION

from .anomalies import Anomaly, detect_anomalies
from .decode import (
    DecodedMessage,
    DecodedSignal,
    MessageDefinition,
    SignalDatabase,
    SignalDatabaseError,
    SignalDefinition,
)
from .loader import (
    FileFormatError,
    FrameRecord,
    LoadWarning,
    LogSession,
    PeriodicSpec,
    Preset,
    load_preset,
    load_session,
)
from .report import (
    Analysis,
    analyze,
    analyze_file,
    per_id_csv,
    render,
    to_csv,
    to_json,
)
from .stats import (
    ByteStat,
    IdStats,
    SessionStats,
    SignalStat,
    compute_signal_stats,
    compute_stats,
)
from .timeseries import Bucket, bucketize, inter_arrival_gaps, percentile

__all__ = [
    "VERSION",
    "Analysis",
    "Anomaly",
    "Bucket",
    "ByteStat",
    "DecodedMessage",
    "DecodedSignal",
    "FileFormatError",
    "FrameRecord",
    "IdStats",
    "LoadWarning",
    "LogSession",
    "MessageDefinition",
    "PeriodicSpec",
    "Preset",
    "SessionStats",
    "SignalDatabase",
    "SignalDatabaseError",
    "SignalDefinition",
    "SignalStat",
    "analyze",
    "analyze_file",
    "bucketize",
    "compute_signal_stats",
    "compute_stats",
    "detect_anomalies",
    "inter_arrival_gaps",
    "load_preset",
    "load_session",
    "per_id_csv",
    "percentile",
    "render",
    "to_csv",
    "to_json",
]
