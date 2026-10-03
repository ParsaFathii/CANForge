# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Tests for canforge_analytics.loader (JSON/JSONL/CSV/TXT parsing + presets)."""

from __future__ import annotations

import json

import pytest
from helpers import DEMO_PRESET, FIXTURES_DIR, load_fixture, load_generator_module

from canforge_analytics import FileFormatError, load_preset, load_session


class TestFixtureLoading:
    """The generated fixtures must load losslessly in every export format."""

    def test_load_jsonl_fixture_counts(self):
        session = load_fixture("demo_5s.jsonl")
        assert session.format == "jsonl"
        assert len(session.frames) == 675
        assert session.warnings == ()
        counts: dict[int, int] = {}
        for record in session.frames:
            counts[record.can_id] = counts.get(record.can_id, 0) + 1
        assert counts == {0x100: 500, 0x200: 100, 0x300: 25, 0x400: 50}

    def test_load_json_document_fixture(self):
        session = load_fixture("demo_5s.json")
        assert session.format == "json"
        assert len(session.frames) == 675
        assert session.warnings == ()

    def test_load_csv_fixture(self):
        session = load_fixture("demo_5s.csv")
        assert session.format == "csv"
        assert len(session.frames) == 675
        assert session.warnings == ()

    def test_all_formats_load_identical_frames(self):
        jsonl = load_fixture("demo_5s.jsonl")
        csv_session = load_fixture("demo_5s.csv")
        json_doc = load_fixture("demo_5s.json")
        assert jsonl.frames == csv_session.frames
        assert jsonl.frames == json_doc.frames
        first = jsonl.frames[0]
        assert first.can_id == 0x100
        assert first.can_id_hex == "0x100"
        assert first.dlc == 8
        assert first.data[0] == 128 and first.data[1] == 12
        assert first.data_hex == "80 0C 5A 14 00 00 00 00"
        assert first.timestamp == 1700000000.0
        assert first.direction == "tx"

    def test_error_frame_flags_preserved_in_jsonl(self):
        session = load_fixture("demo_anomaly.jsonl")
        error_frames = [record for record in session.frames if record.error]
        assert len(error_frames) == 1
        assert error_frames[0].can_id == 0x000
        assert error_frames[0].dlc == 0
        assert error_frames[0].data == ()
        assert error_frames[0].direction == "rx"

    def test_fixture_matches_generator(self):
        """The committed files must be exactly what make_fixtures.py produces."""
        generator = load_generator_module()
        generated = generator.build_frames()
        session = load_fixture("demo_5s.jsonl")
        assert len(generated) == len(session.frames)
        for raw, record in zip(generated, session.frames, strict=True):
            assert record.can_id == raw["can_id"]
            assert record.dlc == raw["dlc"]
            assert record.data == tuple(raw["data"])
            assert record.timestamp == pytest.approx(raw["timestamp"], abs=1e-9)
            assert record.direction == raw["direction"]
            assert record.channel == raw["channel"]
            assert record.extended == raw["extended"]


class TestMalformedInput:
    """Malformed lines must be skipped with warnings, never crash."""

    def _write(self, tmp_path, name: str, content: str):
        path = tmp_path / name
        path.write_text(content, encoding="utf-8")
        return path

    def test_empty_file_is_valid_empty_session(self, tmp_path):
        jsonl = load_session(self._write(tmp_path, "empty.jsonl", ""))
        assert jsonl.frames == ()
        assert jsonl.warnings == ()
        assert jsonl.is_empty
        csv_session = load_session(self._write(tmp_path, "empty.csv", ""))
        assert csv_session.frames == ()
        assert csv_session.is_empty

    def test_malformed_jsonl_lines_skipped_with_warnings(self, tmp_path):
        good = json.dumps(
            {
                "can_id": 256,
                "can_id_hex": "0x100",
                "extended": False,
                "dlc": 8,
                "data": [1] * 8,
                "data_hex": "01 01 01 01 01 01 01 01",
                "timestamp": 1.0,
                "channel": 0,
                "direction": "tx",
                "flags": {"rtr": False, "error": False},
            }
        )
        path = self._write(
            tmp_path,
            "mixed.jsonl",
            good + "\nnot json at all\n" + json.dumps({"can_id": "x"}) + "\n" + good + "\n",
        )
        session = load_session(path)
        assert len(session.frames) == 2
        assert len(session.warnings) == 2
        assert session.warnings[0].line == 2
        assert "malformed JSON" in str(session.warnings[0])
        assert session.warnings[1].line == 3
        assert "invalid frame" in str(session.warnings[1])

    def test_invalid_frame_entries_skipped_in_json_document(self, tmp_path):
        document = {
            "frames": [
                {"can_id": 256, "dlc": 2, "data": [1, 2], "timestamp": 1.0},
                {"dlc": 2, "data": [1, 2], "timestamp": 1.0},  # missing can_id
                {"can_id": 256, "dlc": 9, "data": [], "timestamp": 1.0},  # dlc out of range
                {"can_id": 256, "dlc": 1, "data": [300], "timestamp": 1.0},  # byte > 255
                {"can_id": 256, "dlc": 1, "data": [7], "timestamp": "soon"},  # bad timestamp
                {"can_id": 256, "dlc": 1, "data": [7], "timestamp": 2.0, "direction": "up"},
            ]
        }
        path = self._write(tmp_path, "doc.json", json.dumps(document))
        session = load_session(path)
        assert len(session.frames) == 1
        assert len(session.warnings) == 5
        assert session.frames[0].can_id == 256
        assert session.frames[0].data == (1, 2)

    def test_json_wrong_shape_raises(self, tmp_path):
        path = self._write(tmp_path, "wrong.json", json.dumps({"foo": 1}))
        with pytest.raises(FileFormatError):
            load_session(path)

    def test_json_frames_not_a_list_raises(self, tmp_path):
        path = self._write(tmp_path, "badframes.json", json.dumps({"frames": "yes"}))
        with pytest.raises(FileFormatError):
            load_session(path)

    def test_single_frame_document(self, tmp_path):
        path = self._write(
            tmp_path,
            "one.json",
            json.dumps({"can_id": 512, "dlc": 1, "data": [9], "timestamp": 5.5}),
        )
        session = load_session(path)
        assert len(session.frames) == 1
        assert session.frames[0].can_id == 512

    def test_missing_file_raises(self):
        with pytest.raises(FileFormatError):
            load_session(FIXTURES_DIR / "does_not_exist.jsonl")

    def test_jsonl_payload_padded_and_truncated_to_dlc(self, tmp_path):
        path = self._write(
            tmp_path,
            "pad.jsonl",
            json.dumps({"can_id": 256, "dlc": 8, "data": [1, 2, 3], "timestamp": 1.0})
            + "\n"
            + json.dumps({"can_id": 256, "dlc": 2, "data": [1, 2, 3], "timestamp": 2.0})
            + "\n",
        )
        session = load_session(path)
        assert session.frames[0].data == (1, 2, 3, 0, 0, 0, 0, 0)
        assert session.frames[1].data == (1, 2)

    def test_jsonl_data_hex_fallback(self, tmp_path):
        path = self._write(
            tmp_path,
            "hex.jsonl",
            json.dumps(
                {"can_id": 256, "dlc": 3, "data_hex": "0a FF 01", "timestamp": 1.0}
            )
            + "\n",
        )
        session = load_session(path)
        assert session.frames[0].data == (10, 255, 1)

    def test_frame_defaults_are_lenient(self, tmp_path):
        path = self._write(
            tmp_path,
            "min.jsonl",
            json.dumps({"can_id": 256, "dlc": 1, "data": [5], "timestamp": 2.0}) + "\n",
        )
        record = load_session(path).frames[0]
        assert record.channel == 0
        assert record.direction == "tx"
        assert record.extended is False
        assert record.rtr is False
        assert record.error is False


class TestCsvParsing:
    """CSV specifics: exact backend header, decimal can_id, malformed rows."""

    HEADER = "timestamp,channel,direction,can_id,dlc,data_hex\n"

    def test_wrong_header_raises(self, tmp_path):
        path = tmp_path / "bad.csv"
        path.write_text("a,b,c,d,e,f\n1,2,3,4,5,6\n", encoding="utf-8")
        with pytest.raises(FileFormatError):
            load_session(path)

    def test_malformed_rows_skipped_with_warnings(self, tmp_path):
        content = (
            self.HEADER
            + "1700000000.000,0,tx,256,8,80 0C 5A 14 00 00 00 00\n"
            + "not-a-timestamp,0,tx,256,8,00\n"
            + "1700000000.100,0,sideways,256,8,00 00 00 00 00 00 00 00\n"
            + "1700000000.200,0,tx,256,8,00 00 00\n"
            + "1700000000.300,0,tx,999,8,00 00 00 00 00 00 00 00,extra\n"
            + "1700000000.400,0,tx,512,2,01 02\n"
        )
        path = tmp_path / "rows.csv"
        path.write_text(content, encoding="utf-8")
        session = load_session(path)
        assert len(session.frames) == 2
        assert len(session.warnings) == 4
        assert session.frames[0].can_id == 256
        assert session.frames[1].can_id == 512
        assert session.frames[1].data == (1, 2)

    def test_csv_dlc_zero_row_with_empty_payload(self, tmp_path):
        content = self.HEADER + "1700000001.250,0,rx,0,0,\n"
        path = tmp_path / "dlc0.csv"
        path.write_text(content, encoding="utf-8")
        record = load_session(path).frames[0]
        assert record.can_id == 0
        assert record.dlc == 0
        assert record.data == ()
        assert record.error is False  # CSV cannot carry the error flag


class TestTxtParsing:
    """TXT export lines: '<ts> <channel> <direction> <can_id_hex> <dlc> <bytes...>'."""

    def test_txt_line_parsed(self, tmp_path):
        path = tmp_path / "log.txt"
        path.write_text(
            "1700000000.123 0 tx 0x100 8 10 27 00 00 00 00 00 00\n",
            encoding="utf-8",
        )
        record = load_session(path).frames[0]
        assert record.can_id == 0x100
        assert record.timestamp == pytest.approx(1700000000.123)
        assert record.data == (16, 39, 0, 0, 0, 0, 0, 0)
        assert record.direction == "tx"

    def test_txt_malformed_line_skipped(self, tmp_path):
        path = tmp_path / "log.txt"
        path.write_text("garbage\n1700000000.000 0 tx 0x100 1 2A\n", encoding="utf-8")
        session = load_session(path)
        assert len(session.frames) == 1
        assert len(session.warnings) == 1
        assert session.frames[0].data == (0x2A,)


class TestWarningObject:
    def test_load_warning_str(self):
        from canforge_analytics import LoadWarning

        assert str(LoadWarning(3, "boom")) == "line 3: boom"
        assert str(LoadWarning(None, "boom")) == "boom"


class TestPresetLoading:
    def test_demo_preset_loads(self):
        preset = load_preset(DEMO_PRESET)
        assert preset.name == "CANForge Demo Vehicle"
        assert preset.buses == (("sim_bus_1", 500000),)
        assert [ecu[0] for ecu in preset.ecus] == [
            "EngineECU",
            "TransmissionECU",
            "BodyECU",
            "InstrumentClusterECU",
        ]
        assert preset.periods == {256: 0.01, 512: 0.05, 768: 0.2, 1024: 0.1}
        assert preset.period_ms(1024) == 100
        assert preset.period_ms(0x7DF) is None
        assert [(spec.can_id, spec.period_ms, spec.pattern) for spec in preset.periodic] == [
            (256, 10, "rpm_sweep"),
            (512, 50, "counter"),
            (768, 200, "toggle"),
            (1024, 100, "speed_profile"),
        ]

    def test_preset_missing_file_raises(self):
        with pytest.raises(FileFormatError):
            load_preset(FIXTURES_DIR / "no_such_preset.json")

    def test_preset_invalid_json_raises(self, tmp_path):
        path = tmp_path / "broken.json"
        path.write_text("{not json", encoding="utf-8")
        with pytest.raises(FileFormatError):
            load_preset(path)

    def test_preset_unknown_bus_rejected(self, tmp_path):
        preset = {
            "name": "bad",
            "buses": [{"name": "bus_a", "bitrate": 500000}],
            "ecus": [{"name": "Ecu", "bus": "bus_b", "base_can_id": 1, "periodic": []}],
        }
        path = tmp_path / "bad_bus.json"
        path.write_text(json.dumps(preset), encoding="utf-8")
        with pytest.raises(FileFormatError):
            load_preset(path)

    def test_preset_bad_period_ms_rejected(self, tmp_path):
        preset = {
            "name": "bad",
            "buses": [{"name": "bus_a", "bitrate": 500000}],
            "ecus": [
                {
                    "name": "Ecu",
                    "bus": "bus_a",
                    "base_can_id": 1,
                    "periodic": [{"can_id": 16, "dlc": 8, "period_ms": 0, "pattern": "counter"}],
                }
            ],
        }
        path = tmp_path / "bad_period.json"
        path.write_text(json.dumps(preset), encoding="utf-8")
        with pytest.raises(FileFormatError):
            load_preset(path)
