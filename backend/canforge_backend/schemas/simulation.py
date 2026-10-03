# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Simulation schemas: start/stop plus replay request/response shapes."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StartRequest(BaseModel):
    """POST /api/v1/simulation/start request body ({} means the default preset)."""

    model_config = ConfigDict(extra="forbid")

    preset: str = "demo_vehicle"


class StartResponse(BaseModel):
    """POST /api/v1/simulation/start response."""

    started: bool
    session_id: str
    preset: str
    engine_mode: str


class StopSummary(BaseModel):
    """Summary block of the stop response."""

    duration_s: float
    total_frames: int
    avg_frames_per_second: float


class StopResponse(BaseModel):
    """POST /api/v1/simulation/stop response.

    ``stopped`` is false and ``summary`` is None when no simulation was running
    (the endpoint is graceful in that case).
    """

    stopped: bool
    summary: StopSummary | None = None


class ReplayRequest(BaseModel):
    """POST /api/v1/simulation/replay request body.

    ``source``: 'sample' (examples/logs/demo_session.json, else the current buffer)
    or 'session' (a finished/active session by id, defaults to the most recent one).
    ``speed``: 0.1..10 playback speed multiplier.
    """

    model_config = ConfigDict(extra="forbid")

    source: Literal["sample", "session"]
    session_id: str | None = None
    speed: float = Field(default=1.0, ge=0.1, le=10.0)


class ReplayResponse(BaseModel):
    """POST /api/v1/simulation/replay response."""

    started: bool
    replay_id: str
    frame_count: int
    speed: float


class ReplayControlRequest(BaseModel):
    """POST /api/v1/simulation/replay/control request body.

    ``action``: 'pause' | 'resume' | 'stop'; ``speed`` optionally updates the
    playback speed (0.1..10) together with the action.
    """

    model_config = ConfigDict(extra="forbid")

    action: Literal["pause", "resume", "stop"]
    speed: float | None = Field(default=None, ge=0.1, le=10.0)


class ReplayControlResponse(BaseModel):
    """POST /api/v1/simulation/replay/control response."""

    ok: bool
    state: Literal["running", "paused", "stopped"]
