# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""POST /api/v1/frames validation, injection and GET /frames filtering tests."""

from __future__ import annotations

import time

from conftest import wait_for_frames
from fastapi.testclient import TestClient


def test_post_valid_frame_accepted(running_client: TestClient) -> None:
    """A valid frame returns 202 with the FRAME shape and enters the buffer."""
    response = running_client.post(
        "/api/v1/frames",
        json={
            "bus": "sim_bus_1",
            "can_id": 0x123,
            "dlc": 3,
            "data": [1, 2, 3],
            "extended": False,
            "direction": "tx",
        },
    )
    assert response.status_code == 202, response.text
    payload = response.json()
    assert payload["accepted"] is True
    frame = payload["frame"]
    assert frame["can_id"] == 0x123
    assert frame["can_id_hex"] == "0x123"
    assert frame["dlc"] == 3
    assert frame["data"] == [1, 2, 3]
    assert frame["data_hex"] == "01 02 03"
    assert frame["direction"] == "tx"
    assert frame["flags"] == {"rtr": False, "error": False}
    assert frame["timestamp"] > 0

    # The injected frame is the newest one in GET /frames.
    listed = running_client.get("/api/v1/frames", params={"limit": 1, "can_id": 0x123}).json()
    assert listed["returned"] == 1
    assert listed["frames"][0]["data"] == [1, 2, 3]


def test_post_frame_validation_errors(running_client: TestClient) -> None:
    """Contract validation rules map to FastAPI 422 responses."""
    base = {"bus": "sim_bus_1", "dlc": 1, "data": [0]}
    cases = [
        {"can_id": 0x20000000},  # beyond 29-bit maximum
        {"can_id": 0x800, "extended": False},  # standard frame above 0x7FF
        {"can_id": 256, "dlc": 9, "data": [0] * 9},  # dlc out of range
        {"can_id": 256, "dlc": 3, "data": [1, 2]},  # data length != dlc
        {"can_id": 256, "dlc": 1, "data": [256]},  # byte value out of range
        {"can_id": 256, "dlc": 1, "data": [-1]},  # negative byte
        {"can_id": 256, "dlc": 1, "data": [0], "direction": "zz"},  # bad direction
    ]
    for override in cases:
        body = {**base, "can_id": 256, **override}
        response = running_client.post("/api/v1/frames", json=body)
        assert response.status_code == 422, f"{body} -> {response.status_code} {response.text}"


def test_post_frame_unknown_bus(running_client: TestClient) -> None:
    """Injection on a bus that does not exist is a 400 semantic error."""
    response = running_client.post(
        "/api/v1/frames",
        json={"bus": "nope_bus", "can_id": 0x100, "dlc": 1, "data": [7]},
    )
    assert response.status_code == 400
    assert "detail" in response.json()


def test_post_frame_requires_running_simulation(client: TestClient) -> None:
    """Without a running simulation there is no bus to inject into (400)."""
    response = client.post(
        "/api/v1/frames",
        json={"bus": "sim_bus_1", "can_id": 0x100, "dlc": 1, "data": [7]},
    )
    assert response.status_code == 400
    assert "detail" in response.json()


def test_get_frames_filters(running_client: TestClient) -> None:
    """can_id / direction / limit filters work; total counts matches."""
    # >= 10 frames guarantees at least two 10 ms rpm_sweep (0x100) emissions:
    # the tick-0 burst alone (4 frames, one per ECU) is not enough for the
    # assertions below (worklog: one frame per periodic spec per tick).
    wait_for_frames(running_client, min_frames=10)
    # Inject one rx frame with a distinctive id.
    running_client.post(
        "/api/v1/frames",
        json={"bus": "sim_bus_1", "can_id": 0x321, "dlc": 2, "data": [9, 9], "direction": "rx"},
    )

    by_id = running_client.get("/api/v1/frames", params={"can_id": 0x321}).json()
    assert by_id["total"] == 1
    assert by_id["returned"] == 1
    assert by_id["frames"][0]["direction"] == "rx"

    by_dir = running_client.get(
        "/api/v1/frames", params={"direction": "rx", "can_id": 0x321}
    ).json()
    assert by_dir["total"] == 1

    only_100 = running_client.get("/api/v1/frames", params={"can_id": 256}).json()
    assert only_100["total"] > 1
    assert all(f["can_id"] == 256 for f in only_100["frames"])

    limited = running_client.get("/api/v1/frames", params={"limit": 5, "can_id": 256}).json()
    assert limited["returned"] == 5
    # The simulation keeps running (~100 fps on 0x100), so the live total can
    # only have grown since the previous read — never shrink.
    assert limited["total"] >= only_100["total"]

    # Newest first ordering.
    frames = running_client.get("/api/v1/frames", params={"limit": 10}).json()["frames"]
    timestamps = [f["timestamp"] for f in frames]
    assert timestamps == sorted(timestamps, reverse=True)


def test_get_frames_limit_bounds(running_client: TestClient) -> None:
    """limit must stay within 1..1000 (validation -> 422)."""
    assert running_client.get("/api/v1/frames", params={"limit": 0}).status_code == 422
    assert running_client.get("/api/v1/frames", params={"limit": 1001}).status_code == 422
    assert running_client.get("/api/v1/frames", params={"limit": 1000}).status_code == 200


def test_frames_fill_over_time(running_client: TestClient) -> None:
    """Periodic traffic keeps flowing while the simulation runs."""
    first = wait_for_frames(running_client)
    time.sleep(0.4)
    second = running_client.get("/api/v1/statistics").json()
    assert second["total_frames"] > first["total_frames"]
