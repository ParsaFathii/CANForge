# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Backend services: presets, signal database, logs, replay, diagnostics, stats."""

from .bridge import FrameBridge
from .diagnostics import DiagnosticsError, DiagnosticsService
from .log_store import LogEntry, LogStore, frame_to_dict
from .preset_loader import Preset, PresetError, PresetService, load_preset
from .replay import ReplayService
from .signal_db import DecodedMessage, SignalDatabase, SignalValidationError
from .simulation import SimulationService
from .stats import HISTORY_LIMIT, StatsCollector

__all__ = [
    "DecodedMessage",
    "DiagnosticsError",
    "DiagnosticsService",
    "FrameBridge",
    "HISTORY_LIMIT",
    "LogEntry",
    "LogStore",
    "Preset",
    "PresetError",
    "PresetService",
    "ReplayService",
    "SignalDatabase",
    "SignalValidationError",
    "SimulationService",
    "StatsCollector",
    "frame_to_dict",
    "load_preset",
]
