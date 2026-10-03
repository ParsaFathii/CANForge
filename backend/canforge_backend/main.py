# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""FastAPI application factory for the CANForge backend.

Run with:
    uvicorn canforge_backend.main:app --port 8000
"""

from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import __version__
from .api.routes import router as api_router
from .config import Settings
from .engine.manager import EngineManager
from .errors import ConflictError, SemanticError
from .services.bridge import FrameBridge
from .services.diagnostics import DiagnosticsService
from .services.log_store import LogStore
from .services.preset_loader import PresetService
from .services.replay import ReplayService
from .services.signal_db import SignalDatabase
from .services.simulation import SimulationService
from .services.stats import StatsCollector
from .state import AppState
from .ws.endpoint import websocket_endpoint
from .ws.manager import ConnectionManager

LOGGER = logging.getLogger(__name__)

DATA_DIR = Path(__file__).resolve().parent / "data"


def build_state(settings: Settings) -> AppState:
    """Assemble the full application state (engine, services, WS manager)."""
    engine_manager = EngineManager(settings.engine_mode, settings.engine_lib_path)
    presets = PresetService(settings.preset_path)
    signal_db = SignalDatabase.from_file(settings.dbc_path)
    logs = LogStore(max_frames=settings.frame_buffer)
    stats = StatsCollector()
    diagnostics = DiagnosticsService(DATA_DIR / "diagnostics_demo.json", signal_db)
    simulation = SimulationService(
        engine=engine_manager.engine,
        engine_mode=engine_manager.active_mode,
        presets=presets,
        logs=logs,
        stats=stats,
        diagnostics=diagnostics,
    )
    replay = ReplayService(simulation, settings.replay_sample_path)
    ws_manager = ConnectionManager(settings.ws_batch_ms)
    simulation.set_stop_hook(replay.abort)
    return AppState(
        settings=settings,
        engine_manager=engine_manager,
        presets=presets,
        signal_db=signal_db,
        logs=logs,
        stats=stats,
        diagnostics=diagnostics,
        simulation=simulation,
        replay=replay,
        ws_manager=ws_manager,
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create the FastAPI application (engine + assets are wired in lifespan)."""
    resolved = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        state = build_state(resolved)
        app.state.canforge = state
        state.started_at = time.time()
        loop = asyncio.get_running_loop()
        bridge = FrameBridge(
            loop,
            consumers=[
                state.logs.on_frame,
                state.stats.on_frame,
                state.diagnostics.on_frame,
                state.ws_manager.enqueue_frame,
            ],
        )
        state.engine_manager.engine.set_callback(bridge.submit)
        # Pass the provider (callable) and the running loop: the hook fires
        # from worker threads (sync routes run in the threadpool), so the
        # broadcast must be scheduled onto the loop thread-safely.
        state.simulation.set_on_state_change(
            state.ws_manager.broadcast_status(state.status_payload, loop)
        )
        tasks = [
            asyncio.create_task(state.ws_manager.run_frames_batcher(), name="ws-frames-batcher"),
            asyncio.create_task(
                state.ws_manager.run_periodic_broadcasts(
                    state.statistics_payload, state.ecu_status_payload
                ),
                name="ws-periodic-broadcasts",
            ),
            asyncio.create_task(_history_ticker(state), name="stats-history-ticker"),
        ]
        LOGGER.info(
            "CANForge backend %s ready (engine mode: %s)",
            __version__,
            state.engine_manager.active_mode,
        )
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            state.replay.abort()
            bridge.close()
            state.engine_manager.shutdown()
            for task in tasks:
                try:
                    await task
                except asyncio.CancelledError:
                    pass
                except Exception:  # noqa: BLE001 - shutdown best effort
                    LOGGER.exception("background task did not shut down cleanly")
            LOGGER.info("CANForge backend shut down")

    app = FastAPI(
        title="CANForge API",
        description=(
            "REST + WebSocket API for the CANForge educational CAN bus simulator, "
            "analyzer and diagnostics laboratory. All data is synthetic."
        ),
        version=__version__,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router)
    app.websocket("/ws")(websocket_endpoint)

    # Safety net so every canforge_backend.errors exception maps to a proper
    # HTTP response (worklog contract: 400 semantic, 409 conflict) even when a
    # route forgets to translate it locally.
    @app.exception_handler(SemanticError)
    async def _handle_semantic_error(_request: Request, exc: SemanticError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(ConflictError)
    async def _handle_conflict_error(_request: Request, exc: ConflictError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    return app


async def _history_ticker(state: AppState) -> None:
    """Record one statistics history sample per second while a session runs."""
    while True:
        await asyncio.sleep(1.0)
        if state.simulation.running:
            state.stats.record_history_sample()


# Module-level app for `uvicorn canforge_backend.main:app`.
app = create_app()
