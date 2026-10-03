# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""All REST endpoints of the CANForge API, mounted under /api/v1."""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Query, Request, status

from .. import __version__
from ..errors import ConflictError, SemanticError
from ..schemas.diagnostics import (
    ClearRequest,
    ClearResponse,
    DtcEntry,
    IdentifyResponse,
    IdentifyResult,
    ReadDataResponse,
    ReadDtcResponse,
    ReadRequest,
)
from ..schemas.frames import FrameIn, FrameOut
from ..schemas.signals import DecodeRequest, DecodeResponse, SignalDatabaseOut
from ..schemas.simulation import (
    ReplayControlRequest,
    ReplayControlResponse,
    ReplayRequest,
    ReplayResponse,
    StartRequest,
    StartResponse,
    StopResponse,
)
from ..schemas.stats import BusOut, EcuOut, PeriodicMessageOut
from ..services.diagnostics import DiagnosticsError
from ..services.log_store import EXPORT_FORMATS
from ..services.preset_loader import PresetError
from ..state import AppState

LOGGER = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1")


def _state(request: Request) -> AppState:
    """Fetch the application state container."""
    return request.app.state.canforge


def _semantic(detail: str) -> HTTPException:
    """Build the standard 400 error."""
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


# -- health / config -----------------------------------------------------------


@router.get("/health")
def health(request: Request) -> dict[str, object]:
    """Liveness probe with the active engine mode."""
    state = _state(request)
    return {
        "status": "ok",
        "version": __version__,
        "engine": {"mode": state.engine_manager.active_mode},
        "uptime_s": round(state.uptime_s, 3),
    }


@router.get("/config")
def config(request: Request) -> dict[str, object]:
    """Static configuration snapshot (settings, defaults, limits)."""
    state = _state(request)
    return {
        "version": __version__,
        "engine": {"mode_setting": state.engine_manager.mode_setting},
        "defaults": {"preset": "demo_vehicle"},
        "limits": {
            "frame_buffer": state.settings.frame_buffer,
            "ws_batch_ms": state.settings.ws_batch_ms,
        },
    }


# -- topology --------------------------------------------------------------------


def _idle_preset_buses(state: AppState) -> list[BusOut]:
    """Describe the configured preset buses when no session has started yet.

    The listing endpoints stay useful before the first ``simulation/start``:
    the configured topology is shown with ``idle`` buses / ``offline`` ECUs.
    """
    try:
        preset = state.presets.load_default()
    except PresetError:
        LOGGER.warning("idle topology listing: default preset failed to load")
        return []
    ecus_per_bus: dict[str, int] = {}
    for _name, bus, _base, _periodic in preset.ecus:
        ecus_per_bus[bus] = ecus_per_bus.get(bus, 0) + 1
    return [
        BusOut(
            name=name,
            bitrate=bitrate,
            ecu_count=ecus_per_bus.get(name, 0),
            frame_count=0,
            status="idle",
        )
        for name, bitrate in preset.buses
    ]


def _idle_preset_ecus(state: AppState) -> list[EcuOut]:
    """Describe the configured preset ECUs when no session has started yet."""
    try:
        preset = state.presets.load_default()
    except PresetError:
        LOGGER.warning("idle topology listing: default preset failed to load")
        return []
    return [
        EcuOut(
            name=name,
            bus=bus,
            base_can_id=f"0x{base_can_id:x}",
            tx_count=0,
            rx_count=0,
            status="offline",
            periodic_messages=[
                PeriodicMessageOut(
                    can_id=msg.can_id, dlc=msg.dlc, period_ms=msg.period_ms, pattern=msg.pattern
                )
                for msg in periodic
            ],
        )
        for name, bus, base_can_id, periodic in preset.ecus
    ]


@router.get("/buses")
def list_buses(request: Request) -> dict[str, object]:
    """List virtual buses with live counters."""
    state = _state(request)
    live = state.engine_manager.engine.buses()
    buses = [
        BusOut(
            name=bus.name,
            bitrate=bus.bitrate,
            ecu_count=bus.ecu_count,
            frame_count=bus.frame_count,
            status="running" if bus.running else "idle",
        )
        for bus in live
    ] or _idle_preset_buses(state)
    return {"buses": [b.model_dump() for b in buses]}


@router.get("/ecus")
def list_ecus(request: Request) -> dict[str, object]:
    """List virtual ECUs with periodic message descriptors."""
    state = _state(request)
    ecus = [
        EcuOut(
            name=ecu.name,
            bus=ecu.bus,
            base_can_id=f"0x{ecu.base_can_id:x}",
            tx_count=ecu.tx_count,
            rx_count=ecu.rx_count,
            status="online" if ecu.online else "offline",
            periodic_messages=[
                PeriodicMessageOut(
                    can_id=msg.can_id, dlc=msg.dlc, period_ms=msg.period_ms, pattern=msg.pattern
                )
                for msg in ecu.periodic
            ],
        )
        for ecu in state.engine_manager.engine.ecus()
    ] or _idle_preset_ecus(state)
    return {"ecus": [e.model_dump() for e in ecus]}


# -- frames ------------------------------------------------------------------------


@router.get("/frames")
def get_frames(
    request: Request,
    limit: int = Query(default=200, ge=1, le=1000),
    can_id: int | None = Query(default=None, ge=0, le=0x1FFFFFFF),
    direction: str | None = Query(default=None, pattern="^(tx|rx)$"),
) -> dict[str, object]:
    """Read frames from the ring buffer (newest first).

    ``total`` is the number of frames matching the filters (before the limit).
    """
    state = _state(request)
    if direction is not None and direction not in ("tx", "rx"):
        raise _semantic(f"invalid direction filter: {direction!r}")
    entries, total = state.logs.get_frames(limit=limit, can_id=can_id, direction=direction)
    frames = [
        FrameOut.build(
            can_id=e.frame.can_id,
            dlc=e.frame.dlc,
            data=e.frame.data,
            timestamp=e.frame.timestamp,
            channel=e.frame.channel,
            direction=e.frame.direction,
            extended=e.frame.extended,
            rtr=e.frame.rtr,
            error=e.frame.error,
        ).model_dump()
        for e in entries
    ]
    return {"frames": frames, "total": total, "returned": len(frames)}


@router.post("/frames", status_code=status.HTTP_202_ACCEPTED)
def post_frame(frame: FrameIn, request: Request) -> dict[str, object]:
    """Inject a single frame into the running simulation (202 Accepted)."""
    state = _state(request)
    try:
        emitted = state.simulation.inject_frame(frame)
    except SemanticError as exc:
        raise _semantic(str(exc)) from exc
    frame_out = FrameOut.build(
        can_id=emitted.can_id,
        dlc=emitted.dlc,
        data=emitted.data,
        timestamp=emitted.timestamp,
        channel=emitted.channel,
        direction=emitted.direction,
        extended=emitted.extended,
        rtr=emitted.rtr,
        error=emitted.error,
    )
    return {"accepted": True, "frame": frame_out.model_dump()}


# -- signals --------------------------------------------------------------------------


@router.get("/signals")
def get_signals(request: Request) -> dict[str, object]:
    """Return the loaded DBC-like signal database."""
    state = _state(request)
    db = state.signal_db
    payload = SignalDatabaseOut(
        namespace=db.namespace, messages=[m.model_dump() for m in db.messages]
    )
    return {"database": payload.model_dump()}


@router.post("/signals/decode")
def decode_signals(body: DecodeRequest, request: Request) -> dict[str, object]:
    """Decode a raw payload for a known CAN identifier."""
    state = _state(request)
    if not state.signal_db.has_message(body.can_id):
        raise _semantic(
            f"no message definition for can_id {body.can_id} (0x{body.can_id:x})"
        )
    decoded = state.signal_db.decode(body.can_id, body.data)
    response = DecodeResponse(
        message=decoded.message_name,
        signals=[s.model_dump() for s in decoded.signals],
    )
    return response.model_dump()


# -- statistics --------------------------------------------------------------------------


@router.get("/statistics")
def get_statistics(request: Request) -> dict[str, object]:
    """Statistics snapshot (live while running, frozen after stop)."""
    return _state(request).statistics_payload()


# -- simulation ----------------------------------------------------------------------------


@router.post("/simulation/start")
def start_simulation(body: StartRequest, request: Request) -> dict[str, object]:
    """Start a simulation session from a preset (default: demo_vehicle)."""
    state = _state(request)
    try:
        result = state.simulation.start(body.preset)
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except PresetError as exc:
        raise _semantic(str(exc)) from exc
    return StartResponse(**result).model_dump()


@router.post("/simulation/stop")
def stop_simulation(request: Request) -> dict[str, object]:
    """Stop the running simulation session (graceful when already stopped)."""
    state = _state(request)
    result = state.simulation.stop()
    return StopResponse(**result).model_dump()


@router.post("/simulation/replay")
async def start_replay(body: ReplayRequest, request: Request) -> dict[str, object]:
    """Start a replay of recorded frames honoring timing*speed."""
    state = _state(request)
    try:
        result = await state.replay.start(body)
    except SemanticError as exc:
        raise _semantic(str(exc)) from exc
    return ReplayResponse(**result).model_dump()


@router.post("/simulation/replay/control")
async def control_replay(body: ReplayControlRequest, request: Request) -> dict[str, object]:
    """Pause/resume/stop the active replay (optionally updating the speed)."""
    state = _state(request)
    try:
        result = await state.replay.control(body)
    except SemanticError as exc:
        raise _semantic(str(exc)) from exc
    return ReplayControlResponse(**result).model_dump()


# -- logs -------------------------------------------------------------------------------------


@router.get("/logs")
def get_logs(request: Request) -> dict[str, object]:
    """Ring buffer occupancy plus the session registry."""
    state = _state(request)
    return {
        "current_buffer_frames": state.logs.current_buffer_frames,
        "sessions": state.logs.sessions(),
    }


@router.get("/logs/export")
def export_logs(
    request: Request,
    format: str = Query(pattern="^(json|csv|txt)$"),  # noqa: A002 - contract query name
    session: str = Query(default="current"),
) -> dict[str, object]:
    """Export the current buffer or a stored session as json/csv/txt content."""
    state = _state(request)
    if format not in EXPORT_FORMATS:
        raise _semantic(f"unknown export format: {format!r} (expected json|csv|txt)")
    try:
        entries = state.logs.resolve_session_frames(session)
    except KeyError as exc:
        raise _semantic(f"unknown session: {session}") from exc
    content = state.logs.export_content(entries, format)
    return {
        "format": format,
        "filename": state.logs.export_filename(session, format),
        "content": content,
        "frame_count": len(entries),
    }


# -- diagnostics ---------------------------------------------------------------------------------


@router.post("/diagnostics/read")
def diagnostics_read(body: ReadRequest, request: Request) -> dict[str, object]:
    """identify / read_data / read_dtc on a virtual ECU (fully simulated)."""
    state = _state(request)
    try:
        if body.service == "identify":
            result = state.diagnostics.identify(body.ecu)
            return IdentifyResponse(
                ecu=body.ecu, service="identify", result=IdentifyResult(**result)
            ).model_dump()
        if body.service == "read_data":
            did, value, unit = state.diagnostics.read_data(body.ecu, body.did or "")
            return ReadDataResponse(
                ecu=body.ecu, service="read_data", did=did, value=value, unit=unit
            ).model_dump()
        dtcs = state.diagnostics.read_dtc(body.ecu)
        return ReadDtcResponse(
            ecu=body.ecu,
            service="read_dtc",
            dtcs=[DtcEntry(**dtc) for dtc in dtcs],
        ).model_dump()
    except DiagnosticsError as exc:
        raise _semantic(str(exc)) from exc


@router.post("/diagnostics/clear")
def diagnostics_clear(body: ClearRequest, request: Request) -> dict[str, object]:
    """Clear all stored DTCs of a virtual ECU."""
    state = _state(request)
    try:
        cleared, remaining = state.diagnostics.clear(body.ecu)
    except DiagnosticsError as exc:
        raise _semantic(str(exc)) from exc
    return ClearResponse(ecu=body.ecu, cleared=cleared, remaining=remaining).model_dump()
