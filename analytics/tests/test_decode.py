# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Tests for canforge_analytics.decode (DBC-like database + signal decoding).

The decode semantics must match the backend service exactly; several expected
values below are hand-computed from the shared contract formulas.
"""

from __future__ import annotations

import json

import pytest
from helpers import DEMO_DBC, load_generator_module

from canforge_analytics import SignalDatabase, SignalDatabaseError


def sig(**overrides) -> dict:
    """A minimal valid signal definition with overrides."""
    base = {
        "name": "Sig",
        "start_bit": 0,
        "bit_length": 8,
        "byte_order": "intel",
        "is_signed": False,
        "scale": 1.0,
        "offset": 0.0,
        "unit": "",
    }
    base.update(overrides)
    return base


def msg(**overrides) -> dict:
    """A minimal valid message definition with overrides."""
    base = {"can_id": 0x100, "name": "Msg", "length": 8, "signals": [sig()]}
    base.update(overrides)
    return base


def db_from(messages: list[dict], namespace: str = "Test") -> SignalDatabase:
    """Build a database from raw message dicts."""
    return SignalDatabase.from_dict({"namespace": namespace, "messages": messages})


class TestDatabaseLoading:
    def test_load_demo_dbc(self):
        database = SignalDatabase.from_file(DEMO_DBC)
        assert database.namespace == "CANForgeDemoVehicle"
        assert database.message_names() == [
            "EngineStatus",
            "TransmissionStatus",
            "BodyStatus",
            "InstrumentCluster",
        ]
        assert [m.can_id for m in database.messages] == [256, 512, 768, 1024]
        assert database.has_message(256)
        assert not database.has_message(0x7DF)

    def test_missing_dbc_file_raises(self, tmp_path):
        with pytest.raises(SignalDatabaseError):
            SignalDatabase.from_file(tmp_path / "missing.json")

    def test_invalid_json_raises(self, tmp_path):
        path = tmp_path / "broken.json"
        path.write_text("{oops", encoding="utf-8")
        with pytest.raises(SignalDatabaseError):
            SignalDatabase.from_file(path)

    def test_top_level_must_be_object(self):
        with pytest.raises(SignalDatabaseError):
            SignalDatabase.from_dict([msg()])

    def test_empty_messages_rejected(self):
        with pytest.raises(SignalDatabaseError):
            db_from([])

    def test_duplicate_message_can_id_rejected(self):
        with pytest.raises(SignalDatabaseError, match="duplicate message can_id"):
            db_from([msg(), msg(name="Other")])

    def test_namespace_must_be_string(self):
        with pytest.raises(SignalDatabaseError):
            SignalDatabase.from_dict({"namespace": "", "messages": [msg()]})


class TestDefinitionValidation:
    """Invalid definitions must be rejected like the backend rejects them."""

    def test_bit_length_zero_rejected(self):
        with pytest.raises(SignalDatabaseError, match="bit_length"):
            db_from([msg(signals=[sig(bit_length=0)])])

    def test_bit_length_over_64_rejected(self):
        with pytest.raises(SignalDatabaseError, match="bit_length"):
            db_from([msg(signals=[sig(bit_length=65)])])

    def test_start_bit_out_of_range_rejected(self):
        with pytest.raises(SignalDatabaseError, match="start_bit"):
            db_from([msg(signals=[sig(start_bit=64)])])
        with pytest.raises(SignalDatabaseError, match="start_bit"):
            db_from([msg(signals=[sig(start_bit=-1)])])

    def test_intel_spanning_beyond_64_bits_rejected(self):
        with pytest.raises(SignalDatabaseError, match="exceeds 64 bits"):
            db_from([msg(signals=[sig(start_bit=60, bit_length=8)])])

    def test_unknown_byte_order_rejected(self):
        with pytest.raises(SignalDatabaseError, match="byte_order"):
            db_from([msg(signals=[sig(byte_order="big_endian")])])

    def test_non_numeric_scale_rejected(self):
        with pytest.raises(SignalDatabaseError, match="scale"):
            db_from([msg(signals=[sig(scale="0.25")])])

    def test_boolean_scale_rejected(self):
        with pytest.raises(SignalDatabaseError, match="scale"):
            db_from([msg(signals=[sig(scale=True)])])

    def test_non_numeric_offset_rejected(self):
        with pytest.raises(SignalDatabaseError, match="offset"):
            db_from([msg(signals=[sig(offset=None)])])

    def test_duplicate_signal_names_rejected(self):
        with pytest.raises(SignalDatabaseError, match="duplicate signal names"):
            db_from([msg(signals=[sig(name="A"), sig(name="A", start_bit=8)])])

    def test_message_length_out_of_range_rejected(self):
        with pytest.raises(SignalDatabaseError, match="length"):
            db_from([msg(length=0)])
        with pytest.raises(SignalDatabaseError, match="length"):
            db_from([msg(length=9)])

    def test_message_can_id_out_of_range_rejected(self):
        with pytest.raises(SignalDatabaseError, match="can_id"):
            db_from([msg(can_id=0x20000000)])

    def test_empty_signal_list_rejected(self):
        with pytest.raises(SignalDatabaseError, match="signals"):
            db_from([msg(signals=[])])


class TestDecoding:
    """Decode values must match the backend formulas exactly."""

    def test_decode_engine_status_known_values(self):
        database = SignalDatabase.from_file(DEMO_DBC)
        decoded = database.decode(256, [0x80, 0x0C, 90, 20, 0, 0, 0, 0])
        assert decoded.message_name == "EngineStatus"
        values = {s.name: s for s in decoded.signals}
        assert values["EngineRPM"].raw_value == 3200
        assert values["EngineRPM"].physical_value == 800.0
        assert values["EngineRPM"].unit == "rpm"
        assert values["EngineRPM"].in_range is True
        assert values["CoolantTempC"].raw_value == 90
        assert values["CoolantTempC"].physical_value == 50.0
        assert values["ThrottlePositionPct"].physical_value == 8.0

    def test_decode_matches_pattern_formulas(self):
        """rpm_sweep at t=0.0 and t=2.5 decoded through the real DBC."""
        generator = load_generator_module()
        database = SignalDatabase.from_file(DEMO_DBC)
        for t, expected_rpm, expected_coolant in ((0.0, 800.0, 50.0), (2.5, 1500.0, 55.0)):
            data = generator.rpm_sweep_pattern(t)
            decoded = database.decode(256, data)
            values = {s.name: s.physical_value for s in decoded.signals}
            assert values["EngineRPM"] == expected_rpm
            assert values["CoolantTempC"] == expected_coolant

    def test_speed_profile_decodes(self):
        generator = load_generator_module()
        database = SignalDatabase.from_file(DEMO_DBC)
        decoded = database.decode(1024, generator.speed_profile_pattern(0.0))
        values = {s.name: s for s in decoded.signals}
        assert values["VehicleSpeed"].physical_value == pytest.approx(50.0)
        assert values["OdometerKm"].physical_value == pytest.approx(12345.6)
        assert values["FuelLevelPct"].physical_value == pytest.approx(37.5)
        assert all(s.in_range for s in decoded.signals)

    def test_in_range_false_beyond_maximum(self):
        database = SignalDatabase.from_file(DEMO_DBC)
        decoded = database.decode(256, [0xFF, 0xFF, 90, 20, 0, 0, 0, 0])
        values = {s.name: s for s in decoded.signals}
        assert values["EngineRPM"].physical_value == 16383.75
        assert values["EngineRPM"].in_range is False

    def test_in_range_true_when_bounds_absent(self):
        database = db_from([msg(signals=[sig(minimum=None, maximum=None)])])
        decoded = database.decode(0x100, [255] * 8)
        assert decoded.signals[0].in_range is True

    def test_signed_sign_extension(self):
        database = db_from(
            [msg(signals=[sig(bit_length=16, is_signed=True, scale=1.0, offset=0.0)])]
        )
        decoded = database.decode(0x100, [0xFF, 0xFF, 0, 0, 0, 0, 0, 0])
        assert decoded.signals[0].raw_value == -1
        assert decoded.signals[0].physical_value == -1.0

    def test_scale_and_offset_applied(self):
        database = db_from([msg(signals=[sig(scale=0.5, offset=-10.0)])])
        decoded = database.decode(0x100, [100, 0, 0, 0, 0, 0, 0, 0])
        assert decoded.signals[0].physical_value == pytest.approx(40.0)

    def test_short_payload_zero_padded_like_backend(self):
        database = db_from([msg(signals=[sig(start_bit=16, bit_length=8)])])
        decoded = database.decode(0x100, [1, 2])  # zero-padded to 8 bytes
        assert decoded.signals[0].raw_value == 0

    def test_unknown_can_id_raises_key_error(self):
        database = SignalDatabase.from_file(DEMO_DBC)
        with pytest.raises(KeyError):
            database.decode(0x7DF, [0] * 8)

    def test_out_of_range_bytes_raise(self):
        database = SignalDatabase.from_file(DEMO_DBC)
        with pytest.raises(SignalDatabaseError):
            database.decode(256, [256] + [0] * 7)


class TestMotorolaDecoding:
    """Motorola start_bit is the MSB in standard DBC sawtooth numbering."""

    def test_hand_computed_two_byte_signal(self):
        # start_bit 7 (MSB at byte 0 bit 7), 16 bits: bytes 0..1 big-endian.
        database = db_from(
            [msg(signals=[sig(start_bit=7, bit_length=16, byte_order="motorola")])]
        )
        decoded = database.decode(0x100, [0xAB, 0xCD, 0, 0, 0, 0, 0, 0])
        assert decoded.signals[0].raw_value == 0xABCD

    def test_within_byte_signal(self):
        database = db_from(
            [msg(signals=[sig(start_bit=7, bit_length=8, byte_order="motorola")])]
        )
        decoded = database.decode(0x100, [0x9A, 0, 0, 0, 0, 0, 0, 0])
        assert decoded.signals[0].raw_value == 0x9A

    def test_start_bit_inside_byte(self):
        # start_bit 3: MSB is byte 0 bit 3; 4 bits descend 3..0 within byte 0.
        database = db_from(
            [msg(signals=[sig(start_bit=3, bit_length=4, byte_order="motorola")])]
        )
        decoded = database.decode(0x100, [0b0101_1010, 0, 0, 0, 0, 0, 0, 0])
        assert decoded.signals[0].raw_value == 0b1010

    def test_cross_byte_continuation(self):
        # start_bit 7, 10 bits: 8 bits from byte 0, then bits 7..6 of byte 1.
        database = db_from(
            [msg(signals=[sig(start_bit=7, bit_length=10, byte_order="motorola")])]
        )
        decoded = database.decode(0x100, [0x03, 0x80, 0, 0, 0, 0, 0, 0])
        assert decoded.signals[0].raw_value == (0x03 << 2) | 0b10


class TestDemoDbcFileValidity:
    def test_demo_dbc_json_shape(self):
        raw = json.loads(DEMO_DBC.read_text(encoding="utf-8"))
        assert raw["format"] == "canforge-dbc-json"
        assert raw["version"] == 1
        assert raw["namespace"] == "CANForgeDemoVehicle"
        for message in raw["messages"]:
            names = [s["name"] for s in message["signals"]]
            assert len(names) == len(set(names))
