# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Signal database listing, decoding and definition-validation tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from canforge_backend.services.signal_db import SignalDatabase, SignalValidationError

REPO_DBC = (
    Path(__file__).resolve().parents[2] / "examples" / "dbc" / "canforge_demo_dbc.json"
)


def test_get_signals_database(client: TestClient) -> None:
    """GET /signals returns the bundled database with all 4 messages."""
    response = client.get("/api/v1/signals")
    assert response.status_code == 200
    database = response.json()["database"]
    assert database["namespace"] == "CANForgeDemoVehicle"
    assert len(database["messages"]) == 4
    names = {m["name"] for m in database["messages"]}
    assert names == {"EngineStatus", "TransmissionStatus", "BodyStatus", "InstrumentCluster"}


def test_decode_engine_rpm(client: TestClient) -> None:
    """EngineRPM physical = raw * 0.25 (offset 0) with in_range reporting."""
    response = client.post(
        "/api/v1/signals/decode",
        json={"can_id": 256, "data": [0x10, 0x27, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["message"] == "EngineStatus"
    by_name = {s["name"]: s for s in payload["signals"]}
    rpm = by_name["EngineRPM"]
    assert rpm["raw_value"] == 0x2710  # 10000
    assert rpm["physical_value"] == pytest.approx(10000 * 0.25)
    assert rpm["unit"] == "rpm"
    assert rpm["in_range"] is True


def test_decode_in_range_false_when_out_of_bounds(client: TestClient) -> None:
    """A raw value beyond maximum reports in_range false."""
    response = client.post(
        "/api/v1/signals/decode",
        json={"can_id": 256, "data": [0xFF, 0xFF, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]},
    )
    signals = {s["name"]: s for s in response.json()["signals"]}
    rpm = signals["EngineRPM"]
    assert rpm["raw_value"] == 0xFFFF
    assert rpm["physical_value"] == pytest.approx(65535 * 0.25)  # 16383.75 > 8000
    assert rpm["in_range"] is False


def test_decode_signed_and_offset(client: TestClient) -> None:
    """CoolantTempC is signed with offset -40."""
    response = client.post(
        "/api/v1/signals/decode",
        json={"can_id": 256, "data": [0x00, 0x00, 0x82, 0x00, 0x00, 0x00, 0x00, 0x00]},
    )
    signals = {s["name"]: s for s in response.json()["signals"]}
    coolant = signals["CoolantTempC"]
    assert coolant["raw_value"] == -126  # 0x82 as int8
    assert coolant["physical_value"] == pytest.approx(-126.0 + -40.0)
    assert coolant["unit"] == "degC"


def test_decode_unknown_can_id(client: TestClient) -> None:
    """Unknown can_id decode is a 400 semantic error."""
    response = client.post("/api/v1/signals/decode", json={"can_id": 999, "data": [1, 2]})
    assert response.status_code == 400
    assert "detail" in response.json()


def test_decode_request_validation(client: TestClient) -> None:
    """Bad decode payloads are 422."""
    bad_bodies = [
        {"can_id": 256, "data": [256]},  # byte out of range
        {"can_id": 0x20000000, "data": [0]},  # can_id out of range
        {"data": [0]},  # missing can_id
    ]
    for body in bad_bodies:
        response = client.post("/api/v1/signals/decode", json=body)
        assert response.status_code == 422, body


def test_bundled_dbc_matches_examples_asset() -> None:
    """The bundled DBC copy is identical to examples/dbc/canforge_demo_dbc.json."""
    bundled = (
        Path(__file__).resolve().parent.parent
        / "canforge_backend"
        / "data"
        / "canforge_demo_dbc.json"
    )
    assert bundled.is_file()
    assert json.loads(bundled.read_text()) == json.loads(REPO_DBC.read_text())


def _write_dbc(tmp_path: Path, signals: list[dict], length: int = 8) -> Path:
    doc = {
        "namespace": "TestDB",
        "messages": [
            {"can_id": 256, "name": "TestMessage", "length": length, "signals": signals}
        ],
    }
    path = tmp_path / "bad_dbc.json"
    path.write_text(json.dumps(doc))
    return path


def test_invalid_signal_definitions_rejected(tmp_path: Path) -> None:
    """Every contract validation rule rejects the file with SignalValidationError."""
    valid_signal = {
        "name": "Ok",
        "start_bit": 0,
        "bit_length": 8,
        "byte_order": "intel",
        "is_signed": False,
        "scale": 1.0,
        "offset": 0.0,
        "unit": "",
    }

    def with_signal(**override: object) -> list[dict]:
        return [{**valid_signal, **override}]

    invalid_cases: list[tuple[list[dict], int | None]] = [
        (with_signal(bit_length=0), None),  # bit_length 0
        (with_signal(bit_length=65), None),  # bit_length > 64
        (with_signal(start_bit=60, bit_length=8), None),  # intel beyond 64 bits
        (with_signal(byte_order="big_endian"), None),  # unknown byte order
        (with_signal(scale="fast"), None),  # non-numeric scale
        (with_signal(offset=None), None),  # non-numeric offset
        (
            [
                {**valid_signal, "name": "Dup"},
                {**valid_signal, "name": "Dup", "start_bit": 8},
            ],
            None,
        ),  # duplicate signal names
    ]
    for signals, _length in invalid_cases:
        path = _write_dbc(tmp_path, signals)
        with pytest.raises(SignalValidationError):
            SignalDatabase.from_file(path)

    # message length out of 1..8
    for bad_length in (0, 9):
        path = _write_dbc(tmp_path, with_signal(), length=bad_length)
        with pytest.raises(SignalValidationError):
            SignalDatabase.from_file(path)


def test_valid_file_loads(tmp_path: Path) -> None:
    """A valid definition file loads (bundled + a minimal generated one)."""
    db = SignalDatabase.from_file(REPO_DBC)
    assert db.namespace == "CANForgeDemoVehicle"
    assert len(db.messages) == 4

    path = _write_dbc(
        tmp_path,
        [
            {
                "name": "One",
                "start_bit": 0,
                "bit_length": 16,
                "byte_order": "intel",
                "is_signed": False,
                "scale": 0.5,
                "offset": 1.0,
                "unit": "x",
            }
        ],
    )
    small = SignalDatabase.from_file(path)
    decoded = small.decode(256, [0x02, 0x00, 0, 0, 0, 0, 0, 0])
    assert decoded.signals[0].raw_value == 2
    assert decoded.signals[0].physical_value == pytest.approx(2.0)
