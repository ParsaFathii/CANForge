# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Log listing and export (json/csv/txt) tests."""

from __future__ import annotations

import csv
import io
import json
import re

from conftest import wait_for_frames
from fastapi.testclient import TestClient

CSV_HEADER = "timestamp,channel,direction,can_id,dlc,data_hex"
TXT_LINE = re.compile(
    r"^\d+\.\d{3}\s+\d+\s+(tx|rx)\s+0x[0-9a-fA-F]+\s+\d+(\s+[0-9A-F]{2})*$"
)


def test_logs_listing(running_client: TestClient) -> None:
    """GET /logs reports the buffer occupancy and the session registry."""
    wait_for_frames(running_client)
    payload = running_client.get("/api/v1/logs").json()
    assert payload["current_buffer_frames"] > 0
    assert len(payload["sessions"]) == 1
    session = payload["sessions"][0]
    assert set(session.keys()) == {"session_id", "started_at", "duration_s", "total_frames"}
    assert session["total_frames"] > 0


def test_export_json(running_client: TestClient) -> None:
    """JSON export parses and contains contract FRAME objects."""
    wait_for_frames(running_client)
    response = running_client.get("/api/v1/logs/export", params={"format": "json"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["format"] == "json"
    assert payload["filename"] == "canforge_session_current.json"
    frames = json.loads(payload["content"])["frames"]
    assert len(frames) == payload["frame_count"] > 0
    first = frames[0]
    for key in (
        "can_id",
        "can_id_hex",
        "extended",
        "dlc",
        "data",
        "data_hex",
        "timestamp",
        "channel",
        "direction",
        "flags",
    ):
        assert key in first
    assert first["data_hex"] == " ".join(f"{b:02X}" for b in first["data"])


def test_export_csv(running_client: TestClient) -> None:
    """CSV export has the contract header and one row per frame."""
    wait_for_frames(running_client)
    response = running_client.get("/api/v1/logs/export", params={"format": "csv"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["filename"] == "canforge_session_current.csv"
    lines = payload["content"].splitlines()
    assert lines[0] == CSV_HEADER
    rows = list(csv.DictReader(io.StringIO(payload["content"])))
    assert len(rows) == payload["frame_count"] > 0
    for row in rows:
        assert row["direction"] in ("tx", "rx")
        assert 0 <= int(row["can_id"]) <= 0x1FFFFFFF
        assert 0 <= int(row["dlc"]) <= 8
        bytes_hex = row["data_hex"].split(" ")
        assert len(bytes_hex) == int(row["dlc"])
        assert all(re.fullmatch(r"[0-9A-F]{2}", b) for b in bytes_hex)


def test_export_txt(running_client: TestClient) -> None:
    """TXT export is one parseable line per frame."""
    wait_for_frames(running_client)
    response = running_client.get("/api/v1/logs/export", params={"format": "txt"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["filename"] == "canforge_session_current.txt"
    lines = payload["content"].splitlines()
    assert len(lines) == payload["frame_count"] > 0
    for line in lines:
        assert TXT_LINE.fullmatch(line), line
        # data byte count matches dlc
        parts = line.split()
        dlc = int(parts[4])
        assert len(parts) == 5 + dlc


def test_export_unknown_format_422(running_client: TestClient) -> None:
    """Unknown export formats fail validation (422)."""
    wait_for_frames(running_client)
    response = running_client.get("/api/v1/logs/export", params={"format": "xml"})
    assert response.status_code == 422


def test_export_unknown_session_400(running_client: TestClient) -> None:
    """Unknown session ids are 400."""
    response = running_client.get(
        "/api/v1/logs/export", params={"format": "json", "session": "nope"}
    )
    assert response.status_code == 400


def test_export_stored_session_after_stop(running_client: TestClient) -> None:
    """A finished session exports by id even after a new one started."""
    wait_for_frames(running_client)
    session_id = running_client.get("/api/v1/logs").json()["sessions"][0]["session_id"]
    running_client.post("/api/v1/simulation/stop")
    # Read the session total AFTER the stop: while the simulation runs,
    # ``total_frames`` is a live counter and frames keep flowing (~135 fps)
    # between an earlier read and the stop snapshot, which would race.
    total = running_client.get("/api/v1/logs").json()["sessions"][0]["total_frames"]

    by_id = running_client.get(
        "/api/v1/logs/export", params={"format": "json", "session": session_id}
    ).json()
    assert by_id["filename"] == f"canforge_session_{session_id}.json"
    assert len(json.loads(by_id["content"])["frames"]) == total

    # 'current' still works after stop (ring persists until the next start).
    current = running_client.get("/api/v1/logs/export", params={"format": "csv"}).json()
    assert current["frame_count"] > 0
