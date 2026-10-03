# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Shared test helpers: fixture paths, synthetic frame/session builders."""

from __future__ import annotations

import importlib.util
from collections.abc import Sequence
from pathlib import Path

from canforge_analytics.loader import FrameRecord, LogSession, load_session

TESTS_DIR = Path(__file__).resolve().parent
FIXTURES_DIR = TESTS_DIR / "fixtures"
REPO_ROOT = TESTS_DIR.parents[1]
DEMO_DBC = REPO_ROOT / "examples" / "dbc" / "canforge_demo_dbc.json"
DEMO_PRESET = REPO_ROOT / "examples" / "ecus" / "demo_vehicle.json"


def frame(
    timestamp: float,
    can_id: int = 0x100,
    dlc: int = 8,
    data: Sequence[int] | None = None,
    direction: str = "tx",
    channel: int = 0,
    extended: bool = False,
    rtr: bool = False,
    error: bool = False,
) -> FrameRecord:
    """Build a FrameRecord (payload zero-padded/truncated to ``dlc``)."""
    if data is None:
        payload = (0,) * dlc
    else:
        values = list(data[:dlc])
        values.extend([0] * (dlc - len(values)))
        payload = tuple(values)
    return FrameRecord(
        timestamp=timestamp,
        can_id=can_id,
        dlc=dlc,
        data=payload,
        channel=channel,
        direction=direction,
        extended=extended,
        rtr=rtr,
        error=error,
    )


def session_of(*frames: FrameRecord, source: str = "synthetic") -> LogSession:
    """Build a LogSession from individual frames."""
    return LogSession(source=source, format="jsonl", frames=tuple(frames))


def load_fixture(name: str) -> LogSession:
    """Load one of the generated fixture files by name."""
    return load_session(FIXTURES_DIR / name)


def load_generator_module():
    """Import make_fixtures.py as a module (determinism cross-checks)."""
    spec = importlib.util.spec_from_file_location(
        "make_fixtures", FIXTURES_DIR / "make_fixtures.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
