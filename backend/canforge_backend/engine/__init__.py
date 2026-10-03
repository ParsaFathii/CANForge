# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Engine subpackage: interface, deterministic patterns, native + fallback engines."""

from .base import (
    BusInfo,
    EcuInfo,
    EngineError,
    EngineInterface,
    EngineStats,
    Frame,
    FrameCallback,
    PeriodicMessage,
)
from .fallback import FallbackEngine
from .manager import EngineManager
from .native import NativeEngine
from .patterns import (
    PATTERNS,
    counter_pattern,
    generate,
    rpm_sweep_pattern,
    speed_profile_pattern,
    toggle_pattern,
)

__all__ = [
    "PATTERNS",
    "BusInfo",
    "EngineError",
    "EngineInterface",
    "EngineManager",
    "EngineStats",
    "EcuInfo",
    "FallbackEngine",
    "Frame",
    "FrameCallback",
    "NativeEngine",
    "PeriodicMessage",
    "counter_pattern",
    "generate",
    "rpm_sweep_pattern",
    "speed_profile_pattern",
    "toggle_pattern",
]
