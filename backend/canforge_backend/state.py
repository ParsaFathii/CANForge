# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Application state container shared by the API routes and the WS endpoint."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field

from .config import Settings
from .engine.manager import EngineManager
from .services.diagnostics import DiagnosticsService
from .services.log_store import LogStore
from .services.preset_loader import PresetService
from .services.replay import ReplayService
from .services.signal_db import SignalDatabase
from .services.simulation import SimulationService
from .services.stats import StatsCollector
from .ws.manager import ConnectionManager


@dataclass
class AppState:
    """Everything the routes and WS endpoint need, assembled in create_app()."""

    settings: Settings
    engine_manager: EngineManager
    presets: PresetService
    signal_db: SignalDatabase
    logs: LogStore
    stats: StatsCollector
    diagnostics: DiagnosticsService
    simulation: SimulationService
    replay: ReplayService
    ws_manager: ConnectionManager
    started_at: float = field(default_factory=time.time)
    statistics_provider: Callable[[], dict[str, object]] | None = None
    ecu_status_provider: Callable[[], list[dict[str, object]]] | None = None

    @property
    def uptime_s(self) -> float:
        """Server uptime in seconds."""
        return max(0.0, time.time() - self.started_at)

    def status_payload(self) -> dict[str, object]:
        """The WS 'status' channel payload (sent on connect and on changes)."""
        return {
            "connected": True,
            "engine_mode": self.engine_manager.active_mode,
            "simulation_running": self.simulation.running,
        }

    def statistics_payload(self) -> dict[str, object]:
        """The statistics payload for the WS channel (same as GET /statistics)."""
        return self.simulation.statistics()

    def ecu_status_payload(self) -> list[dict[str, object]]:
        """The lightweight ECU status list for the WS channel."""
        return [
            {
                "name": ecu.name,
                "bus": ecu.bus,
                "status": "online" if ecu.online else "offline",
                "tx_count": ecu.tx_count,
                "rx_count": ecu.rx_count,
            }
            for ecu in self.engine_manager.engine.ecus()
        ]
