# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Virtual diagnostics service tests (identify / read_data / read_dtc / clear)."""

from __future__ import annotations

import pytest
from conftest import wait_for_frames
from fastapi.testclient import TestClient


def _read(client: TestClient, body: dict) -> dict:
    response = client.post("/api/v1/diagnostics/read", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_identify_engine_ecu(client: TestClient) -> None:
    """identify returns the synthetic identity block."""
    payload = _read(client, {"ecu": "EngineECU", "service": "identify"})
    assert payload["ecu"] == "EngineECU"
    assert payload["service"] == "identify"
    result = payload["result"]
    assert result["ecu_name"] == "EngineECU"
    assert result["part_number"] == "CFG-ENG-01"
    assert result["serial_number"] == "CF-SIM-0001"
    assert result["synthetic_vin"] == "CFSIM2026ENG0001"


def test_read_data_static_dids(client: TestClient) -> None:
    """F190/F195/F197 return VIN / part number / serial."""
    vin = _read(client, {"ecu": "EngineECU", "service": "read_data", "did": "0xF190"})
    assert vin["did"] == "0xF190"
    assert vin["value"] == "CFSIM2026ENG0001"
    assert vin["unit"] == ""

    part = _read(client, {"ecu": "TransmissionECU", "service": "read_data", "did": "0xF195"})
    assert part["value"] == "CFG-TRX-01"

    serial = _read(client, {"ecu": "BodyECU", "service": "read_data", "did": "0xF197"})
    assert serial["value"] == "CF-SIM-0003"


def test_read_data_unknown_did(client: TestClient) -> None:
    """An unsupported DID is a 400 semantic error."""
    response = client.post(
        "/api/v1/diagnostics/read",
        json={"ecu": "EngineECU", "service": "read_data", "did": "0x1234"},
    )
    assert response.status_code == 400
    assert "detail" in response.json()


def test_read_data_missing_did_is_422(client: TestClient) -> None:
    """read_data without a did fails validation (422)."""
    response = client.post(
        "/api/v1/diagnostics/read", json={"ecu": "EngineECU", "service": "read_data"}
    )
    assert response.status_code == 422


def test_read_data_dynamic_did_engine_rpm(running_client: TestClient) -> None:
    """0x2101 tracks the decoded EngineRPM of the last 0x100 frame."""
    wait_for_frames(running_client)
    payload = _read(
        running_client, {"ecu": "EngineECU", "service": "read_data", "did": "0x2101"}
    )
    assert payload["unit"] == "rpm"
    rpm = float(payload["value"])
    assert 0 < rpm <= 8000  # pattern range: 100..1500 rpm


def test_read_data_dynamic_did_vehicle_speed(running_client: TestClient) -> None:
    """0x2102 tracks the decoded VehicleSpeed of the last 0x400 frame."""
    # >= 10 frames guarantees a 0x400 (speed_profile) frame was pumped: the
    # tick-0 burst may otherwise be observed only partially.
    wait_for_frames(running_client, min_frames=10)
    payload = _read(
        running_client,
        {"ecu": "InstrumentClusterECU", "service": "read_data", "did": "0x2102"},
    )
    assert payload["unit"] == "km/h"
    speed = float(payload["value"])
    assert 0 < speed <= 300  # pattern range: 0..100 km/h


def test_dynamic_did_bound_to_owner_ecu(running_client: TestClient) -> None:
    """0x2101 exists only on EngineECU, 0x2102 only on InstrumentClusterECU."""
    wait_for_frames(running_client)
    wrong = running_client.post(
        "/api/v1/diagnostics/read",
        json={"ecu": "BodyECU", "service": "read_data", "did": "0x2101"},
    )
    assert wrong.status_code == 400


def test_read_dtc_engine_ecu(client: TestClient) -> None:
    """read_dtc on EngineECU returns the two synthetic DTCs."""
    payload = _read(client, {"ecu": "EngineECU", "service": "read_dtc"})
    assert payload["service"] == "read_dtc"
    dtcs = payload["dtcs"]
    assert [d["code"] for d in dtcs] == ["CF101", "CF102"]
    assert dtcs[0]["status"] == "active"
    assert dtcs[1]["status"] == "passive"
    for dtc in dtcs:
        assert dtc["code"].startswith("CF")
        assert dtc["description"].startswith("Simulated:")


def test_read_dtc_other_ecus(client: TestClient) -> None:
    """The other ECUs expose their configured DTC sets."""
    trx = _read(client, {"ecu": "TransmissionECU", "service": "read_dtc"})["dtcs"]
    assert [d["code"] for d in trx] == ["CF201"]
    body = _read(client, {"ecu": "BodyECU", "service": "read_dtc"})["dtcs"]
    assert [d["code"] for d in body] == ["CF301", "CF302"]
    cluster = _read(client, {"ecu": "InstrumentClusterECU", "service": "read_dtc"})["dtcs"]
    assert [d["code"] for d in cluster] == ["CF401"]


def test_clear_dtcs(client: TestClient) -> None:
    """clear removes all DTCs; read_dtc is empty afterwards."""
    assert len(_read(client, {"ecu": "EngineECU", "service": "read_dtc"})["dtcs"]) == 2
    response = client.post("/api/v1/diagnostics/clear", json={"ecu": "EngineECU"})
    assert response.status_code == 200
    assert response.json() == {"ecu": "EngineECU", "cleared": 2, "remaining": 0}
    assert _read(client, {"ecu": "EngineECU", "service": "read_dtc"})["dtcs"] == []
    # Clearing again is graceful.
    assert client.post("/api/v1/diagnostics/clear", json={"ecu": "EngineECU"}).json()[
        "cleared"
    ] == 0


def test_unknown_ecu_is_400(client: TestClient) -> None:
    """Unknown ECU names are 400 for every service."""
    for service in ("identify", "read_dtc"):
        response = client.post(
            "/api/v1/diagnostics/read", json={"ecu": "GhostECU", "service": service}
        )
        assert response.status_code == 400
    response = client.post("/api/v1/diagnostics/clear", json={"ecu": "GhostECU"})
    assert response.status_code == 400


def test_simulation_start_resets_dtc_state(client: TestClient) -> None:
    """A new simulation session restores the demo DTC state."""
    client.post("/api/v1/diagnostics/clear", json={"ecu": "EngineECU"})
    assert _read(client, {"ecu": "EngineECU", "service": "read_dtc"})["dtcs"] == []
    client.post("/api/v1/simulation/start", json={})
    dtcs = _read(client, {"ecu": "EngineECU", "service": "read_dtc"})["dtcs"]
    assert len(dtcs) == 2
    client.post("/api/v1/simulation/stop")


def test_did_parsing_variants(client: TestClient) -> None:
    """DIDs parse with or without the 0x prefix (hex)."""
    for did in ("0xF190", "F190", "f190"):
        payload = _read(client, {"ecu": "EngineECU", "service": "read_data", "did": did})
        assert payload["did"] == "0xF190"
        assert payload["value"] == "CFSIM2026ENG0001"


@pytest.mark.parametrize(
    ("ecu", "part", "serial", "vin"),
    [
        ("EngineECU", "CFG-ENG-01", "CF-SIM-0001", "CFSIM2026ENG0001"),
        ("TransmissionECU", "CFG-TRX-01", "CF-SIM-0002", "CFSIM2026TRX0001"),
        ("BodyECU", "CFG-BDY-01", "CF-SIM-0003", "CFSIM2026BDY0001"),
        ("InstrumentClusterECU", "CFG-ICL-01", "CF-SIM-0004", "CFSIM2026ICL0001"),
    ],
)
def test_all_ecu_identities(client: TestClient, ecu: str, part: str, serial: str, vin: str) -> None:
    """Every ECU reports its configured synthetic identity."""
    result = _read(client, {"ecu": ecu, "service": "identify"})["result"]
    assert result["part_number"] == part
    assert result["serial_number"] == serial
    assert result["synthetic_vin"] == vin
    assert vin.startswith("CFSIM")
