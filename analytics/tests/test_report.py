# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Tests for canforge_analytics.report (JSON/CSV/Markdown rendering)."""

from __future__ import annotations

import csv
import io
import json

import pytest
from helpers import DEMO_DBC, DEMO_PRESET, load_fixture

from canforge_analytics import (
    SignalDatabase,
    analyze,
    load_preset,
    per_id_csv,
    render,
    to_json,
)


def _analysis(name="demo_anomaly.jsonl", with_dbc=True, with_preset=True):
    database = SignalDatabase.from_file(DEMO_DBC) if with_dbc else None
    periods = load_preset(DEMO_PRESET).periods if with_preset else None
    return analyze(load_fixture(name), database, periods, "CANForge Demo Vehicle")


class TestMarkdown:
    def test_sections_present_in_order(self):
        text = render(_analysis(), "markdown")
        sections = [
            "# CANForge Analytics Report",
            "## Session Overview",
            "## Traffic",
            "## Per-ID Table",
            "## Signals",
            "## Time Series",
            "## Anomalies",
        ]
        positions = [text.index(section) for section in sections]
        assert positions == sorted(positions)

    def test_clean_session_reports_no_anomalies(self):
        text = render(_analysis("demo_5s.jsonl"), "markdown")
        assert "No anomalies detected" in text
        assert "periodic_gap" not in text

    def test_anomalies_listed_with_evidence(self):
        text = render(_analysis(), "markdown")
        assert "periodic_gap" in text
        assert "error_frame" in text
        assert "[critical] error_frame" in text
        assert "[warning] periodic_gap" in text
        assert "max_gap_s: 1.5" in text

    def test_signal_section_lists_messages(self):
        text = render(_analysis(), "markdown")
        for message in ("EngineStatus", "TransmissionStatus", "BodyStatus", "InstrumentCluster"):
            assert message in text
        assert "EngineRPM" in text and "OdometerKm" in text

    def test_markdown_without_dbc_mentions_option(self):
        text = render(_analysis(with_dbc=False), "markdown")
        assert "--dbc" in text

    def test_time_series_bucket_rows(self):
        text = render(_analysis(), "markdown")
        assert "1.0 s buckets, 5 buckets" in text
        # five data rows plus header and separator
        assert text.count("| 4 | 4.00 | 5.00 |") == 1

    def test_header_mentions_sources(self):
        text = render(_analysis(), "markdown")
        assert "demo_anomaly.jsonl" in text
        assert "CANForgeDemoVehicle" in text
        assert "CANForge Demo Vehicle" in text


class TestJson:
    def test_json_document_structure(self):
        document = json.loads(to_json(_analysis()))
        assert document["tool"] == "canforge-analytics"
        assert document["version"] == "1.0.0"
        assert document["frames_loaded"] == 662
        assert document["load_warnings"] == []
        session = document["session"]
        assert session["total_frames"] == 662
        assert session["error_frames"] == 1
        assert session["duration_s"] == 4.99
        assert session["frames_per_second"] == pytest.approx(132.665, abs=0.001)
        assert session["direction_counts"] == {"tx": 661, "rx": 1}
        assert len(document["per_id"]) == 5
        assert document["per_id"][0]["can_id"] == 0
        assert document["per_id"][0]["message"] is None
        assert document["per_id"][1]["message"] == "EngineStatus"
        assert len(document["signals"]) == 13
        assert document["time_series"]["bucket_count"] == 5
        assert document["anomaly_detection"]["anomaly_count"] == 2
        kinds = [a["kind"] for a in document["anomaly_detection"]["anomalies"]]
        assert kinds == ["periodic_gap", "error_frame"]

    def test_json_contains_expected_periods(self):
        document = json.loads(to_json(_analysis()))
        expected = document["anomaly_detection"]["expected_periods_s"]
        assert expected == {"256": 0.01, "512": 0.05, "768": 0.2, "1024": 0.1}

    def test_json_clean_session(self):
        document = json.loads(to_json(_analysis("demo_5s.jsonl")))
        assert document["session"]["total_frames"] == 675
        assert document["anomaly_detection"]["anomaly_count"] == 0
        assert document["anomaly_detection"]["anomalies"] == []


class TestCsv:
    def test_csv_per_id_table(self):
        text = render(_analysis(), "csv")
        rows = list(csv.reader(io.StringIO(text)))
        assert rows[0] == [
            "can_id",
            "can_id_hex",
            "frames",
            "share_pct",
            "bytes",
            "tx",
            "rx",
            "error",
            "first_timestamp",
            "last_timestamp",
        ]
        assert len(rows) == 6  # header + 5 IDs
        assert [row[1] for row in rows[1:]] == ["0x0", "0x100", "0x200", "0x300", "0x400"]
        assert rows[1][2] == "1" and rows[1][7] == "1"  # the error frame
        shares = sum(float(row[3]) for row in rows[1:])
        assert shares == pytest.approx(100.0, abs=0.05)

    def test_per_id_csv_matches_stats(self):
        analysis = _analysis("demo_5s.jsonl")
        rows = list(csv.reader(io.StringIO(per_id_csv(analysis.stats))))
        assert len(rows) == 5
        assert rows[1][1] == "0x100" and rows[1][2] == "500"


class TestDeterminism:
    def test_render_is_deterministic(self):
        first = to_json(_analysis())
        second = to_json(_analysis())
        assert first == second
        assert render(_analysis(), "markdown") == render(_analysis(), "markdown")
        assert render(_analysis(), "csv") == render(_analysis(), "csv")

    def test_render_rejects_unknown_format(self):
        with pytest.raises(ValueError, match="unknown report format"):
            render(_analysis(), "xml")
