# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Shared fixtures for the backend test suite."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from canforge_backend.main import create_app


@pytest.fixture()
def client() -> Iterator[TestClient]:
    """Fresh application + TestClient per test (lifespan included)."""
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def running_client(client: TestClient) -> TestClient:
    """Client with the demo_vehicle simulation already started."""
    response = client.post("/api/v1/simulation/start", json={})
    assert response.status_code == 200, response.text
    return client


def wait_for_frames(
    client: TestClient, timeout_s: float = 5.0, min_frames: int = 1
) -> dict[str, object]:
    """Poll /statistics until at least ``min_frames`` frames have been emitted.

    ``min_frames > 1`` is needed by tests that assert multiple emissions of a
    periodic message: the engine emits one frame per ECU at t=0 (tick-0 burst,
    per the worklog pattern vectors), so ``total_frames > 0`` alone can be true
    before a second 10 ms rpm_sweep frame exists.
    """
    import time

    deadline = time.monotonic() + timeout_s
    stats: dict[str, object] = {}
    while time.monotonic() < deadline:
        stats = client.get("/api/v1/statistics").json()
        if stats.get("total_frames", 0) >= min_frames:
            return stats
        time.sleep(0.1)
    return stats
