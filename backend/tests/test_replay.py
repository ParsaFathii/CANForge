# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Replay start/control tests."""

from __future__ import annotations

from conftest import wait_for_frames
from fastapi.testclient import TestClient


def test_replay_start_from_sample(running_client: TestClient) -> None:
    """Replaying the 'sample' source (current buffer fallback) starts a task."""
    wait_for_frames(running_client)
    response = running_client.post(
        "/api/v1/simulation/replay", json={"source": "sample", "speed": 1.0}
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["started"] is True
    assert payload["frame_count"] > 0
    assert payload["speed"] == 1.0
    assert len(payload["replay_id"]) > 0
    running_client.post("/api/v1/simulation/replay/control", json={"action": "stop"})


def test_replay_control_pause_resume_stop(running_client: TestClient) -> None:
    """pause/resume/stop transitions are reported verbatim."""
    wait_for_frames(running_client)
    assert (
        running_client.post("/api/v1/simulation/replay", json={"source": "sample", "speed": 0.5})
        .json()["started"]
        is True
    )
    paused = running_client.post(
        "/api/v1/simulation/replay/control", json={"action": "pause"}
    )
    assert paused.status_code == 200
    assert paused.json() == {"ok": True, "state": "paused"}

    resumed = running_client.post(
        "/api/v1/simulation/replay/control", json={"action": "resume", "speed": 2.0}
    )
    assert resumed.status_code == 200
    assert resumed.json() == {"ok": True, "state": "running"}

    stopped = running_client.post(
        "/api/v1/simulation/replay/control", json={"action": "stop"}
    )
    assert stopped.status_code == 200
    assert stopped.json() == {"ok": True, "state": "stopped"}


def test_replay_invalid_action(running_client: TestClient) -> None:
    """An unknown action is a 422 validation error."""
    wait_for_frames(running_client)
    running_client.post("/api/v1/simulation/replay", json={"source": "sample"})
    response = running_client.post(
        "/api/v1/simulation/replay/control", json={"action": "fast_forward"}
    )
    assert response.status_code == 422
    running_client.post("/api/v1/simulation/replay/control", json={"action": "stop"})


def test_replay_control_without_replay(running_client: TestClient) -> None:
    """Control without an active replay is a 400 semantic error."""
    response = running_client.post(
        "/api/v1/simulation/replay/control", json={"action": "pause"}
    )
    assert response.status_code == 400
    assert "detail" in response.json()


def test_replay_speed_bounds(running_client: TestClient) -> None:
    """Speed must stay within 0.1..10 (422 outside)."""
    for bad in (0.01, 11.0):
        response = running_client.post(
            "/api/v1/simulation/replay", json={"source": "sample", "speed": bad}
        )
        assert response.status_code == 422, bad


def test_replay_unknown_session(running_client: TestClient) -> None:
    """Replaying an unknown session id is a 400."""
    response = running_client.post(
        "/api/v1/simulation/replay", json={"source": "session", "session_id": "does-not-exist"}
    )
    assert response.status_code == 400


def test_replay_requires_running_simulation(client: TestClient) -> None:
    """Replay injects into a live bus; without a simulation it is a 400."""
    response = client.post("/api/v1/simulation/replay", json={"source": "sample"})
    assert response.status_code == 400


def test_replay_session_source(running_client: TestClient) -> None:
    """Replaying a stored session id works inside a fresh session."""
    wait_for_frames(running_client)
    old_session = running_client.get("/api/v1/logs").json()["sessions"][0]["session_id"]
    running_client.post("/api/v1/simulation/stop")
    # Read the frame count AFTER the stop: while running, ``total_frames`` is a
    # live counter and frames keep flowing between an earlier read and the
    # stop snapshot (the replay uses that snapshot).
    old_frames = running_client.get("/api/v1/logs").json()["sessions"][0]["total_frames"]
    assert old_frames > 0

    # Start a new session and replay the old one inside it.
    assert running_client.post("/api/v1/simulation/start", json={}).status_code == 200
    response = running_client.post(
        "/api/v1/simulation/replay",
        json={"source": "session", "session_id": old_session, "speed": 8.0},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["frame_count"] == old_frames
    assert payload["speed"] == 8.0
    running_client.post("/api/v1/simulation/replay/control", json={"action": "stop"})
