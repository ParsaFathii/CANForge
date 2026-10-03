# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Pytest configuration: make the package importable without installation."""

from __future__ import annotations

import sys
from pathlib import Path

ANALYTICS_ROOT = Path(__file__).resolve().parents[1]
if str(ANALYTICS_ROOT) not in sys.path:
    sys.path.insert(0, str(ANALYTICS_ROOT))
