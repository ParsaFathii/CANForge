# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""WebSocket connection manager.

Channels (per the shared contract):
- ``frames``    : batched frame arrays, one batch every ``ws_batch_ms``,
                  at most 100 frames per batch, per-client bounded queue with
                  drop-oldest semantics when a client is slow
- ``statistics``: the GET /statistics payload, every 1 s
- ``ecu_status``: lightweight ECU status list, every 1 s
- ``status``    : connection/engine status, on connect and on changes
"""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from collections.abc import Callable

from fastapi import WebSocket

from ..engine.base import Frame

LOGGER = logging.getLogger(__name__)

CHANNELS = ("frames", "statistics", "ecu_status")
MAX_FRAMES_PER_BATCH = 100
PER_CLIENT_QUEUE = 512  # bounded per-client frame queue (drop-oldest)


class _Client:
    """Per-connection state."""

    __slots__ = ("websocket", "channels", "queue", "lock")

    def __init__(self, websocket: WebSocket) -> None:
        self.websocket = websocket
        self.channels: set[str] = set()
        self.queue: deque[dict[str, object]] = deque(maxlen=PER_CLIENT_QUEUE)
        self.lock = asyncio.Lock()


class ConnectionManager:
    """Tracks WebSocket clients and broadcasts channel messages."""

    def __init__(self, batch_ms: int) -> None:
        """Create the manager with the configured batching interval."""
        self._batch_s = max(10, batch_ms) / 1000.0
        self._clients: dict[WebSocket, _Client] = {}
        self._pending_tasks: set[asyncio.Task] = set()

    # -- connection lifecycle --------------------------------------------------

    @property
    def client_count(self) -> int:
        """Number of connected clients."""
        return len(self._clients)

    async def connect(self, websocket: WebSocket, status_payload: dict[str, object]) -> None:
        """Accept a connection, register it and send the initial status event."""
        await websocket.accept()
        client = _Client(websocket)
        self._clients[websocket] = client
        await self._send(client, {"channel": "status", "data": status_payload})

    def disconnect(self, websocket: WebSocket) -> None:
        """Unregister a connection (idempotent)."""
        self._clients.pop(websocket, None)

    # -- subscription control ------------------------------------------------------

    def subscribe(self, websocket: WebSocket, channels: list[str]) -> list[str]:
        """Subscribe a client to channels; returns the accepted channels."""
        client = self._clients.get(websocket)
        if client is None:
            return []
        accepted = [ch for ch in channels if ch in CHANNELS]
        client.channels.update(accepted)
        return accepted

    def unsubscribe(self, websocket: WebSocket, channels: list[str]) -> list[str]:
        """Unsubscribe a client from channels; returns the removed channels."""
        client = self._clients.get(websocket)
        if client is None:
            return []
        removed = [ch for ch in channels if ch in client.channels]
        client.channels.difference_update(removed)
        return removed

    # -- inbound frame feed (called on the event loop) ---------------------------------

    def enqueue_frame(self, frame: Frame, bus: str) -> None:
        """Queue one engine frame for every client subscribed to 'frames'."""
        payload = {
            "can_id": frame.can_id,
            "can_id_hex": f"0x{frame.can_id:x}",
            "extended": frame.extended,
            "dlc": frame.dlc,
            "data": list(frame.data[: frame.dlc]),
            "data_hex": " ".join(f"{b:02X}" for b in frame.data[: frame.dlc]),
            "timestamp": round(frame.timestamp, 3),
            "channel": frame.channel,
            "direction": frame.direction,
            "flags": {"rtr": frame.rtr, "error": frame.error},
        }
        for client in self._clients.values():
            if "frames" in client.channels:
                client.queue.append(payload)  # deque(maxlen=...) drops oldest when full

    # -- broadcasting tasks ---------------------------------------------------------------

    async def run_frames_batcher(self) -> None:
        """Periodic task: flush queued frames as batches every batch_ms."""
        while True:
            await asyncio.sleep(self._batch_s)
            for client in list(self._clients.values()):
                if "frames" not in client.channels or not client.queue:
                    continue
                batch = []
                while client.queue and len(batch) < MAX_FRAMES_PER_BATCH:
                    batch.append(client.queue.popleft())
                if batch:
                    await self._send(client, {"channel": "frames", "data": batch})

    async def run_periodic_broadcasts(
        self,
        statistics_provider: Callable[[], dict[str, object]],
        ecu_status_provider: Callable[[], list[dict[str, object]]],
    ) -> None:
        """Periodic task: statistics + ecu_status snapshots every second."""
        while True:
            await asyncio.sleep(1.0)
            stats_needed = [c for c in self._clients.values() if "statistics" in c.channels]
            ecu_needed = [c for c in self._clients.values() if "ecu_status" in c.channels]
            if stats_needed:
                payload = {"channel": "statistics", "data": statistics_provider()}
                for client in stats_needed:
                    await self._send(client, payload)
            if ecu_needed:
                payload = {"channel": "ecu_status", "data": ecu_status_provider()}
                for client in ecu_needed:
                    await self._send(client, payload)

    def broadcast_status(
        self,
        status_provider: Callable[[], dict[str, object]],
        loop: asyncio.AbstractEventLoop,
    ) -> Callable[[], None]:
        """Build the state-change hook used by the simulation service.

        The hook may be invoked from worker threads (sync routes run in the
        FastAPI threadpool), so the actual send tasks are scheduled onto the
        captured event loop via ``call_soon_threadsafe``.
        """

        def _dispatch() -> None:
            payload = {"channel": "status", "data": status_provider()}
            for client in list(self._clients.values()):
                try:
                    task = loop.create_task(self._send(client, payload))
                except RuntimeError:  # loop closed during shutdown
                    continue
                self._pending_tasks.add(task)
                task.add_done_callback(self._pending_tasks.discard)

        def hook() -> None:
            try:
                loop.call_soon_threadsafe(_dispatch)
            except RuntimeError:  # pragma: no cover - loop closed during shutdown
                LOGGER.debug("status broadcast skipped: event loop is closed")

        return hook

    # -- internals --------------------------------------------------------------------------

    async def _send(self, client: _Client, payload: dict[str, object]) -> None:
        """Serialize sends per client and drop misbehaving connections."""
        async with client.lock:
            try:
                await client.websocket.send_json(payload)
            except Exception:  # noqa: BLE001 - client went away
                LOGGER.debug("websocket send failed; dropping client", exc_info=True)
                self._clients.pop(client.websocket, None)
