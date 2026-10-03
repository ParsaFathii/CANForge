# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Simulation start/stop, topology listing, statistics and history tests."""

from __future__ import annotations

import time

from conftest import wait_for_frames
from fastapi.testclient import TestClient


def test_start_lists_topology(client: TestClient) -> None:
    """Starting the demo preset registers the bus and the four ECUs."""
    start = client.post("/api/v1/simulation/start", json={})
    assert start.status_code == 200
    payload = start.json()
    assert payload["started"] is True
    assert payload["preset"] == "demo_vehicle"
    assert payload["engine_mode"] in ("native", "fallback")
    assert len(payload["session_id"]) > 0

    buses = client.get("/api/v1/buses").json()["buses"]
    assert len(buses) == 1
    assert buses[0]["name"] == "sim_bus_1"
    assert buses[0]["bitrate"] == 500000
    assert buses[0]["ecu_count"] == 4
    assert buses[0]["status"] == "running"

    ecus = client.get("/api/v1/ecus").json()["ecus"]
    assert [e["name"] for e in ecus] == [
        "EngineECU",
        "TransmissionECU",
        "BodyECU",
        "InstrumentClusterECU",
    ]
    engine = ecus[0]
    assert engine["bus"] == "sim_bus_1"
    assert engine["base_can_id"] == "0x100"
    assert engine["status"] == "online"
    assert engine["periodic_messages"] == [
        {"can_id": 256, "dlc": 8, "period_ms": 10, "pattern": "rpm_sweep"}
    ]
    cluster = ecus[3]
    assert cluster["base_can_id"] == "0x400"
    assert cluster["periodic_messages"][0]["pattern"] == "speed_profile"
    client.post("/api/v1/simulation/stop")


def test_frames_flow_and_statistics(client: TestClient) -> None:
    """Frames flow, statistics report fps > 0 and per-id counts."""
    client.post("/api/v1/simulation/start", json={})
    # >= 10 frames guarantees every periodic id (0x100..0x400) has been emitted
    # AND pumped: the tick-0 burst may otherwise be observed only partially.
    stats = wait_for_frames(client, min_frames=10)
    assert stats["total_frames"] > 0
    assert stats["frames_per_second"] > 0
    assert stats["bytes_per_second"] > 0
    assert stats["bus_utilization_pct"] > 0
    assert stats["error_frames"] == 0
    assert stats["active_ecu_count"] == 4
    assert stats["uptime_s"] > 0
    assert "0x100" in stats["per_id_counts"]
    assert "0x400" in stats["per_id_counts"]


def test_statistics_history_samples(client: TestClient) -> None:
    """History gains one sample per second (t in seconds since start)."""
    client.post("/api/v1/simulation/start", json={})
    wait_for_frames(client)
    time.sleep(1.4)
    stats = client.get("/api/v1/statistics").json()
    assert len(stats["history"]) >= 1
    first = stats["history"][0]
    assert set(first.keys()) == {"t", "fps", "bytes_per_second"}
    assert first["t"] >= 0.5
    assert first["fps"] > 0


def test_stop_summary_and_frozen_statistics(client: TestClient) -> None:
    """Stop returns a summary; statistics freeze afterwards."""
    client.post("/api/v1/simulation/start", json={})
    wait_for_frames(client)
    stop = client.post("/api/v1/simulation/stop")
    assert stop.status_code == 200
    payload = stop.json()
    assert payload["stopped"] is True
    summary = payload["summary"]
    assert summary["duration_s"] > 0
    assert summary["total_frames"] > 0
    assert summary["avg_frames_per_second"] > 0

    frozen = client.get("/api/v1/statistics").json()
    assert frozen["total_frames"] == summary["total_frames"]
    assert frozen["active_ecu_count"] == 0

    # Buses persist as idle after stop (topology stays inspectable).
    buses = client.get("/api/v1/buses").json()["buses"]
    assert buses[0]["status"] == "idle"
    assert buses[0]["frame_count"] == summary["total_frames"]


def test_double_start_conflict(client: TestClient) -> None:
    """Documented choice: a second start while running returns 409."""
    assert client.post("/api/v1/simulation/start", json={}).status_code == 200
    second = client.post("/api/v1/simulation/start", json={})
    assert second.status_code == 409
    assert "detail" in second.json()
    client.post("/api/v1/simulation/stop")


def test_stop_when_not_running_is_graceful(client: TestClient) -> None:
    """Stopping without a session returns stopped=false and no summary."""
    response = client.post("/api/v1/simulation/stop")
    assert response.status_code == 200
    payload = response.json()
    assert payload["stopped"] is False
    assert payload["summary"] is None


def test_restart_after_stop(client: TestClient) -> None:
    """A new session can be started right after stopping the previous one."""
    assert client.post("/api/v1/simulation/start", json={}).status_code == 200
    assert client.post("/api/v1/simulation/stop").json()["stopped"] is True
    second = client.post("/api/v1/simulation/start", json={})
    assert second.status_code == 200
    assert second.json()["started"] is True
    assert wait_for_frames(client)["total_frames"] > 0
    client.post("/api/v1/simulation/stop")


def test_unknown_preset_rejected(client: TestClient) -> None:
    """Unknown preset names are 400 semantic errors."""
    response = client.post("/api/v1/simulation/start", json={"preset": "rocket_car"})
    assert response.status_code == 400
    assert "detail" in response.json()
