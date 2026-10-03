# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Tests for the canforge_analytics command line interface."""

from __future__ import annotations

import csv
import io
import json
import subprocess
import sys

import pytest
from helpers import DEMO_DBC, DEMO_PRESET, FIXTURES_DIR

from canforge_analytics.cli import main

CLEAN = str(FIXTURES_DIR / "demo_5s.jsonl")
ANOMALY = str(FIXTURES_DIR / "demo_anomaly.jsonl")


class TestAnalyzeCommand:
    def test_markdown_to_stdout_by_default(self, capsys):
        code = main(["analyze", "--input", CLEAN])
        assert code == 0
        out = capsys.readouterr().out
        assert out.startswith("# CANForge Analytics Report")
        assert "## Anomalies" in out
        assert "No anomalies detected" in out

    def test_full_analyze_with_dbc_and_preset(self, capsys):
        code = main(
            [
                "analyze",
                "--input",
                ANOMALY,
                "--dbc",
                str(DEMO_DBC),
                "--preset",
                str(DEMO_PRESET),
            ]
        )
        assert code == 0
        out = capsys.readouterr().out
        assert "periodic_gap" in out
        assert "error_frame" in out
        assert "EngineStatus" in out
        assert "0x400" in out

    def test_format_json(self, capsys):
        code = main(
            ["analyze", "--input", ANOMALY, "--dbc", str(DEMO_DBC), "--format", "json"]
        )
        assert code == 0
        document = json.loads(capsys.readouterr().out)
        assert document["frames_loaded"] == 662
        assert document["anomaly_detection"]["anomaly_count"] >= 1

    def test_format_csv(self, capsys):
        code = main(["analyze", "--input", CLEAN, "--format", "csv"])
        assert code == 0
        rows = list(csv.reader(io.StringIO(capsys.readouterr().out)))
        assert rows[0][0] == "can_id"
        assert len(rows) == 5

    def test_output_file(self, tmp_path, capsys):
        target = tmp_path / "report.md"
        code = main(["analyze", "--input", CLEAN, "--output", str(target)])
        assert code == 0
        assert capsys.readouterr().out == ""
        text = target.read_text(encoding="utf-8")
        assert text.startswith("# CANForge Analytics Report")

    def test_missing_input_file_exit_1(self, capsys):
        code = main(["analyze", "--input", "/nonexistent/session.jsonl"])
        assert code == 1
        assert "error:" in capsys.readouterr().err

    def test_invalid_log_format_exit_1(self, tmp_path, capsys):
        bad = tmp_path / "bad.json"
        bad.write_text(json.dumps({"nonsense": True}), encoding="utf-8")
        assert main(["analyze", "--input", str(bad)]) == 1
        assert "error:" in capsys.readouterr().err

    def test_bad_format_choice_exit_2(self):
        with pytest.raises(SystemExit) as excinfo:
            main(["analyze", "--input", CLEAN, "--format", "xml"])
        assert excinfo.value.code == 2

    def test_missing_required_input_exit_2(self):
        with pytest.raises(SystemExit) as excinfo:
            main(["analyze"])
        assert excinfo.value.code == 2

    def test_invalid_dbc_exit_1(self, tmp_path, capsys):
        broken = tmp_path / "broken_dbc.json"
        broken.write_text("{oops", encoding="utf-8")
        code = main(["analyze", "--input", CLEAN, "--dbc", str(broken)])
        assert code == 1
        assert "error:" in capsys.readouterr().err

    def test_invalid_dbc_definition_exit_1(self, tmp_path, capsys):
        invalid = tmp_path / "invalid_dbc.json"
        invalid.write_text(
            json.dumps(
                {
                    "namespace": "Bad",
                    "messages": [
                        {
                            "can_id": 16,
                            "name": "M",
                            "length": 8,
                            "signals": [
                                {"name": "S", "start_bit": 0, "bit_length": 0,
                                 "byte_order": "intel"}
                            ],
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        assert main(["analyze", "--input", CLEAN, "--dbc", str(invalid)]) == 1

    def test_invalid_preset_exit_1(self, tmp_path, capsys):
        broken = tmp_path / "broken_preset.json"
        broken.write_text("[]", encoding="utf-8")
        code = main(["analyze", "--input", CLEAN, "--preset", str(broken)])
        assert code == 1
        assert "error:" in capsys.readouterr().err

    def test_loader_warnings_go_to_stderr(self, tmp_path, capsys):
        dirty = tmp_path / "dirty.jsonl"
        dirty.write_text(
            '{"can_id": 256, "dlc": 1, "data": [1], "timestamp": 1.0}\nbroken line\n',
            encoding="utf-8",
        )
        code = main(["analyze", "--input", str(dirty)])
        assert code == 0
        captured = capsys.readouterr()
        assert captured.out.startswith("# CANForge Analytics Report")
        assert "warning:" in captured.err
        assert "line 2" in captured.err


class TestIdsCommand:
    def test_ids_prints_per_id_table(self, capsys):
        code = main(["ids", "--input", CLEAN])
        assert code == 0
        rows = list(csv.reader(io.StringIO(capsys.readouterr().out)))
        assert rows[0][0] == "can_id"
        assert [row[1] for row in rows[1:]] == ["0x100", "0x200", "0x300", "0x400"]
        assert rows[1][2] == "500"

    def test_ids_anomaly_fixture_includes_error_id(self, capsys):
        code = main(["ids", "--input", ANOMALY])
        assert code == 0
        rows = list(csv.reader(io.StringIO(capsys.readouterr().out)))
        assert len(rows) == 6
        assert rows[1][1] == "0x0"

    def test_ids_missing_input_exit_1(self, capsys):
        assert main(["ids", "--input", "/nonexistent.csv"]) == 1
        assert "error:" in capsys.readouterr().err

    def test_no_command_exit_2(self):
        with pytest.raises(SystemExit) as excinfo:
            main([])
        assert excinfo.value.code == 2


class TestModuleExecution:
    def test_python_dash_m_invocation(self):
        result = subprocess.run(
            [sys.executable, "-m", "canforge_analytics", "ids", "--input", CLEAN],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0
        assert result.stdout.startswith("can_id,can_id_hex")

    def test_python_dash_m_analyze(self):
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "canforge_analytics",
                "analyze",
                "--input",
                CLEAN,
                "--format",
                "csv",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0
        assert "0x100" in result.stdout
