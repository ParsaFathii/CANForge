# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""GET /api/v1/health and /api/v1/config tests."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_ok(client: TestClient) -> None:
    """Health reports ok, the backend version and the active engine mode."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["version"] == "1.0.0"
    assert payload["engine"]["mode"] in ("native", "fallback")
    assert isinstance(payload["uptime_s"], (int, float))
    assert payload["uptime_s"] >= 0.0


def test_config_defaults(client: TestClient) -> None:
    """Config exposes the engine mode setting, defaults and limits."""
    response = client.get("/api/v1/config")
    assert response.status_code == 200
    payload = response.json()
    assert payload["version"] == "1.0.0"
    assert payload["engine"]["mode_setting"] in ("auto", "native", "fallback")
    assert payload["defaults"]["preset"] == "demo_vehicle"
    assert payload["limits"]["frame_buffer"] >= 100
    assert payload["limits"]["ws_batch_ms"] >= 10


def test_openapi_docs_available(client: TestClient) -> None:
    """OpenAPI schema is generated with the contract title/version."""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert schema["info"]["title"] == "CANForge API"
    assert schema["info"]["version"] == "1.0.0"
    paths = schema["paths"]
    for expected in (
        "/api/v1/health",
        "/api/v1/buses",
        "/api/v1/ecus",
        "/api/v1/frames",
        "/api/v1/signals",
        "/api/v1/signals/decode",
        "/api/v1/statistics",
        "/api/v1/logs",
        "/api/v1/logs/export",
        "/api/v1/simulation/start",
        "/api/v1/simulation/stop",
        "/api/v1/simulation/replay",
        "/api/v1/simulation/replay/control",
        "/api/v1/diagnostics/read",
        "/api/v1/diagnostics/clear",
    ):
        assert expected in paths, f"missing route {expected}"
