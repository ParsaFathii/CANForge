# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""The /ws WebSocket endpoint implementing the shared protocol.

Client -> server messages:
- {"type": "subscribe", "channels": ["frames", "statistics", "ecu_status"]}
- {"type": "unsubscribe", "channels": [...]}
- {"type": "ping"}

Server -> client messages: see canforge_backend.ws.manager (contract channels).
"""

from __future__ import annotations

import logging

from fastapi import WebSocket, WebSocketDisconnect

from ..state import AppState
from .manager import CHANNELS

LOGGER = logging.getLogger(__name__)


async def websocket_endpoint(websocket: WebSocket) -> None:
    """Handle one WebSocket connection for its entire lifetime."""
    state: AppState = websocket.app.state.canforge
    manager = state.ws_manager
    await manager.connect(websocket, state.status_payload())
    try:
        while True:
            try:
                message = await websocket.receive_json()
            except ValueError:
                await _send_error(websocket, "message must be valid JSON")
                continue
            if not isinstance(message, dict):
                await _send_error(websocket, "message must be a JSON object")
                continue
            msg_type = message.get("type")
            if msg_type == "subscribe":
                channels = _channel_list(message.get("channels"))
                accepted = manager.subscribe(websocket, channels)
                await websocket.send_json(
                    {"type": "subscribed", "channels": accepted}
                )
            elif msg_type == "unsubscribe":
                channels = _channel_list(message.get("channels"))
                removed = manager.unsubscribe(websocket, channels)
                await websocket.send_json(
                    {"type": "unsubscribed", "channels": removed}
                )
            elif msg_type == "ping":
                await websocket.send_json({"type": "pong"})
            else:
                await _send_error(
                    websocket,
                    f"unknown message type: {msg_type!r} "
                    f"(expected subscribe|unsubscribe|ping)",
                )
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception:  # noqa: BLE001 - never leak exceptions into the server log as crashes
        LOGGER.exception("websocket handler failed")
        manager.disconnect(websocket)


def _channel_list(value: object) -> list[str]:
    """Normalize the 'channels' field to a list of strings."""
    if isinstance(value, list):
        return [str(ch) for ch in value]
    if isinstance(value, str):
        return [value]
    return []


async def _send_error(websocket: WebSocket, detail: str) -> None:
    """Send a protocol error notice (clients may ignore unknown types)."""
    await websocket.send_json({"type": "error", "detail": detail})


def _known_channels() -> tuple[str, ...]:
    """Public helper exposing the channel names (used by tests/docs)."""
    return CHANNELS
