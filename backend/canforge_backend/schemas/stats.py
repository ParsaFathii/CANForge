# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Statistics / bus / ECU response schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class HistorySample(BaseModel):
    """One 1-second statistics sample (t = seconds since simulation start)."""

    t: float
    fps: float
    bytes_per_second: float


class StatisticsOut(BaseModel):
    """GET /api/v1/statistics and the WebSocket statistics channel payload."""

    total_frames: int
    frames_per_second: float
    bytes_per_second: float
    bus_utilization_pct: float
    error_frames: int
    active_ecu_count: int
    uptime_s: float
    per_id_counts: dict[str, int] = Field(default_factory=dict)
    history: list[HistorySample] = Field(default_factory=list)


class PeriodicMessageOut(BaseModel):
    """Periodic message descriptor inside EcuOut."""

    can_id: int
    dlc: int
    period_ms: int
    pattern: str


class EcuOut(BaseModel):
    """GET /api/v1/ecus entry."""

    name: str
    bus: str
    base_can_id: str
    tx_count: int
    rx_count: int
    status: Literal["online", "offline"]
    periodic_messages: list[PeriodicMessageOut] = Field(default_factory=list)


class EcuStatusOut(BaseModel):
    """Lightweight ECU status entry for the WebSocket ecu_status channel."""

    name: str
    bus: str
    status: Literal["online", "offline"]
    tx_count: int
    rx_count: int


class BusOut(BaseModel):
    """GET /api/v1/buses entry."""

    name: str
    bitrate: int
    ecu_count: int
    frame_count: int
    status: Literal["running", "idle"]
