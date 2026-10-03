# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""WebSocket /ws protocol tests (subscribe/unsubscribe/ping/pong + channels)."""

from __future__ import annotations

import queue
import threading
import time
from typing import Any

from conftest import wait_for_frames
from fastapi.testclient import TestClient


def _next_channel_message(ws, channel: str, timeout_s: float = 5.0) -> dict:
    """Receive messages until one for the wanted channel arrives."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        message = ws.receive_json()
        if message.get("channel") == channel:
            return message
    raise AssertionError(f"no '{channel}' message within {timeout_s}s")


def test_ws_status_on_connect(running_client: TestClient) -> None:
    """The first message after connecting is the status event."""
    with running_client.websocket_connect("/ws") as ws:
        message = ws.receive_json()
        assert message["channel"] == "status"
        data = message["data"]
        assert data["connected"] is True
        assert data["engine_mode"] in ("native", "fallback")
        assert data["simulation_running"] is True


def test_ws_subscribe_frames_and_ping(running_client: TestClient) -> None:
    """subscribe delivers batched frames; ping answers pong."""
    wait_for_frames(running_client)
    with running_client.websocket_connect("/ws") as ws:
        ws.receive_json()  # initial status
        ws.send_json({"type": "subscribe", "channels": ["frames"]})
        ack = ws.receive_json()
        assert ack == {"type": "subscribed", "channels": ["frames"]}

        frames_msg = _next_channel_message(ws, "frames")
        batch = frames_msg["data"]
        assert isinstance(batch, list) and len(batch) > 0
        assert 0 < len(batch) <= 100  # contract: max 100 frames per batch
        first = batch[0]
        assert "can_id_hex" in first and "data_hex" in first and "timestamp" in first

        ws.send_json({"type": "ping"})
        deadline = time.monotonic() + 5.0
        pong = None
        while time.monotonic() < deadline:
            message = ws.receive_json()
            if message.get("type") == "pong":
                pong = message
                break
        assert pong == {"type": "pong"}


def test_ws_statistics_channel(running_client: TestClient) -> None:
    """The statistics channel mirrors GET /statistics once per second."""
    wait_for_frames(running_client)
    with running_client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "subscribe", "channels": ["statistics", "ecu_status"]})
        ws.receive_json()  # subscription ack
        stats_msg = _next_channel_message(ws, "statistics")
        data = stats_msg["data"]
        assert data["total_frames"] > 0
        for key in (
            "total_frames",
            "frames_per_second",
            "bytes_per_second",
            "bus_utilization_pct",
            "error_frames",
            "active_ecu_count",
            "uptime_s",
            "per_id_counts",
            "history",
        ):
            assert key in data

        ecu_msg = _next_channel_message(ws, "ecu_status")
        ecus = ecu_msg["data"]
        assert len(ecus) == 4
        assert {e["name"] for e in ecus} == {
            "EngineECU",
            "TransmissionECU",
            "BodyECU",
            "InstrumentClusterECU",
        }
        first = ecus[0]
        assert set(first.keys()) == {"name", "bus", "status", "tx_count", "rx_count"}
        assert first["status"] == "online"


def test_ws_unsubscribe_stops_frames(running_client: TestClient) -> None:
    """After unsubscribing 'frames' no frame batches arrive anymore."""
    wait_for_frames(running_client)
    with running_client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "subscribe", "channels": ["frames", "statistics"]})
        ws.receive_json()
        _ = _next_channel_message(ws, "frames")  # frames flow before unsubscribing

        ws.send_json({"type": "unsubscribe", "channels": ["frames"]})
        ack = ws.receive_json()
        assert ack == {"type": "unsubscribed", "channels": ["frames"]}

        # Receive two statistics snapshots; no frames batch may appear between.
        stats_seen = 0
        deadline = time.monotonic() + 8.0
        while stats_seen < 2 and time.monotonic() < deadline:
            message = ws.receive_json()
            if message.get("channel") == "frames":
                raise AssertionError("frames batch received after unsubscribe")
            if message.get("channel") == "statistics":
                stats_seen += 1
        assert stats_seen == 2


def test_ws_status_event_on_simulation_change(client: TestClient) -> None:
    """A status event is pushed when the simulation state changes.

    Starlette's test-session ``receive_json()`` blocks forever when no message
    arrives, so a background drain thread feeds a bounded inbox: this test can
    never hang, even if the server stopped sending status events (hard timeout).
    """
    inbox: queue.Queue[Any] = queue.Queue()
    closed = object()  # sentinel pushed when the session ends

    def _next_status(timeout_s: float) -> dict[str, Any]:
        """Next 'status' message within a hard deadline (never blocks forever)."""
        deadline = time.monotonic() + timeout_s
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise AssertionError(f"no 'status' message within {timeout_s}s (hard timeout)")
            try:
                message = inbox.get(timeout=remaining)
            except queue.Empty:
                raise AssertionError(
                    f"no 'status' message within {timeout_s}s (hard timeout)"
                ) from None
            if message is closed:
                raise AssertionError("websocket closed before a status message arrived")
            if message.get("channel") == "status":
                return message

    with client.websocket_connect("/ws") as ws:

        def _drain() -> None:
            try:
                while True:
                    inbox.put(ws.receive_json())
            except Exception:  # noqa: BLE001 - session closed: stop draining
                inbox.put(closed)

        drain = threading.Thread(target=_drain, name="ws-status-drain", daemon=True)
        drain.start()

        initial = _next_status(5.0)
        assert initial["data"]["simulation_running"] is False

        client.post("/api/v1/simulation/start", json={})
        running_event = _next_status(5.0)
        assert running_event["data"]["simulation_running"] is True

        client.post("/api/v1/simulation/stop")
        stopped_event = _next_status(5.0)
        assert stopped_event["data"]["simulation_running"] is False


def test_ws_unknown_message_type(running_client: TestClient) -> None:
    """Unknown client messages receive an error notice but keep the socket open."""
    with running_client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "dance"})
        message = ws.receive_json()
        assert message["type"] == "error"
        # The connection still works afterwards.
        ws.send_json({"type": "ping"})
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            message = ws.receive_json()
            if message.get("type") == "pong":
                break
