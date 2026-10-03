# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Tests for canforge_analytics.stats (session + signal statistics)."""

from __future__ import annotations

import pytest
from helpers import DEMO_DBC, frame, load_fixture, session_of

from canforge_analytics import SignalDatabase, compute_signal_stats, compute_stats


class TestSessionStats:
    def test_clean_session_totals(self):
        stats = compute_stats(load_fixture("demo_5s.jsonl"))
        assert stats.total_frames == 675
        assert stats.error_frames == 0
        assert stats.total_bytes == 5400
        assert stats.duration_s == pytest.approx(4.99)
        assert stats.first_timestamp == 1700000000.0
        assert stats.last_timestamp == 1700000004.99
        assert stats.frames_per_second == pytest.approx(135.271, abs=0.001)
        assert stats.bytes_per_second == pytest.approx(1082.164, abs=0.001)
        assert stats.direction_counts == {"tx": 675, "rx": 0}
        assert stats.dlc_distribution == {8: 675}

    def test_anomaly_session_totals(self):
        stats = compute_stats(load_fixture("demo_anomaly.jsonl"))
        assert stats.total_frames == 662
        assert stats.error_frames == 1
        assert stats.total_bytes == 5288
        assert stats.direction_counts == {"tx": 661, "rx": 1}
        assert stats.dlc_distribution == {0: 1, 8: 661}

    def test_per_id_counts_and_shares(self):
        stats = compute_stats(load_fixture("demo_5s.jsonl"))
        per_id = {entry.can_id: entry for entry in stats.per_id}
        assert [entry.can_id for entry in stats.per_id] == [0x100, 0x200, 0x300, 0x400]
        assert per_id[0x100].frames == 500
        assert per_id[0x100].bytes == 4000
        assert per_id[0x100].share_pct == pytest.approx(74.074, abs=0.01)
        assert per_id[0x400].frames == 50
        assert per_id[0x400].first_timestamp == 1700000000.0
        assert per_id[0x400].last_timestamp == 1700000004.9

    def test_top_ids_ordering(self):
        stats = compute_stats(load_fixture("demo_5s.jsonl"))
        top = stats.top_ids(2)
        assert [entry.can_id for entry in top] == [0x100, 0x200]
        # ordered by frame count (ties broken by can_id): 500, 100, 50, 25
        assert [entry.can_id for entry in stats.top_ids(10)] == [0x100, 0x200, 0x400, 0x300]

    def test_byte_stats_known_values(self):
        """0x300 toggles 0x00/0xFF: byte 2 is 13 times 0 and 12 times 255."""
        stats = compute_stats(load_fixture("demo_5s.jsonl"))
        per_id = {entry.can_id: entry for entry in stats.per_id}
        body = per_id[0x300].byte_stats
        assert len(body) == 8
        byte2 = body[2]
        assert byte2.position == 2
        assert byte2.minimum == 0
        assert byte2.maximum == 255
        assert byte2.mean == pytest.approx(12 * 255 / 25)
        assert byte2.samples == 25
        # 0x100 rpm_sweep keeps bytes 4..7 at zero.
        engine = per_id[0x100].byte_stats
        assert engine[4].minimum == 0 and engine[4].maximum == 0 and engine[4].mean == 0.0

    def test_byte_stats_empty_for_zero_dlc_id(self):
        stats = compute_stats(load_fixture("demo_anomaly.jsonl"))
        per_id = {entry.can_id: entry for entry in stats.per_id}
        assert per_id[0x0].frames == 1
        assert per_id[0x0].byte_stats == ()

    def test_byte_stats_samples_vary_with_dlc(self):
        session = session_of(
            frame(1.0, can_id=0x123, dlc=8, data=[1, 2, 3, 4, 5, 6, 7, 8]),
            frame(2.0, can_id=0x123, dlc=2, data=[9, 9]),
        )
        entry = compute_stats(session).per_id[0]
        assert entry.dlc_min == 2 and entry.dlc_max == 8
        assert entry.byte_stats[0].samples == 2
        assert entry.byte_stats[7].samples == 1

    def test_empty_session_stats(self):
        stats = compute_stats(session_of())
        assert stats.total_frames == 0
        assert stats.first_timestamp is None
        assert stats.last_timestamp is None
        assert stats.duration_s == 0.0
        assert stats.frames_per_second == 0.0
        assert stats.bytes_per_second == 0.0
        assert stats.per_id == ()
        assert stats.direction_counts == {"tx": 0, "rx": 0}
        assert stats.dlc_distribution == {}

    def test_single_frame_session(self):
        stats = compute_stats(session_of(frame(5.0)))
        assert stats.total_frames == 1
        assert stats.duration_s == 0.0
        assert stats.frames_per_second == 0.0

    def test_mixed_directions_and_dlcs(self):
        session = session_of(
            frame(1.0, can_id=0x10, dlc=3, data=[1, 2, 3], direction="rx"),
            frame(1.5, can_id=0x20, dlc=8, direction="tx"),
            frame(2.0, can_id=0x10, dlc=3, data=[4, 5, 6], direction="rx"),
        )
        stats = compute_stats(session)
        assert stats.direction_counts == {"tx": 1, "rx": 2}
        assert stats.dlc_distribution == {3: 2, 8: 1}
        assert stats.total_bytes == 14
        entry = stats.per_id[0]
        assert entry.can_id == 0x10
        assert entry.directions == {"tx": 0, "rx": 2}
        assert entry.byte_stats[0].minimum == 1 and entry.byte_stats[0].maximum == 4


class TestSignalStats:
    def test_signal_stats_clean_fixture(self):
        database = SignalDatabase.from_file(DEMO_DBC)
        stats = compute_signal_stats(load_fixture("demo_5s.jsonl"), database)
        by_name = {entry.signal_name: entry for entry in stats}
        assert len(stats) == 13
        rpm = by_name["EngineRPM"]
        assert rpm.message_name == "EngineStatus"
        assert rpm.unit == "rpm"
        assert rpm.minimum == 800.0
        assert rpm.maximum == 1500.0
        assert rpm.samples == 500
        assert rpm.minimum <= rpm.mean <= rpm.maximum
        coolant = by_name["CoolantTempC"]
        assert coolant.minimum == 50.0 and coolant.maximum == 55.0
        odometer = by_name["OdometerKm"]
        assert odometer.minimum == pytest.approx(12345.6)
        fuel = by_name["FuelLevelPct"]
        assert fuel.minimum == fuel.maximum == fuel.last == pytest.approx(37.5)

    def test_signal_stats_last_value(self):
        database = SignalDatabase.from_file(DEMO_DBC)
        session = load_fixture("demo_5s.jsonl")
        stats = compute_signal_stats(session, database)
        by_name = {entry.signal_name: entry for entry in stats}
        last_frame = [f for f in session.frames if f.can_id == 0x100][-1]
        expected = database.decode(0x100, last_frame.data)
        expected_rpm = {s.name: s.physical_value for s in expected.signals}["EngineRPM"]
        assert by_name["EngineRPM"].last == expected_rpm

    def test_signal_stats_ordering(self):
        database = SignalDatabase.from_file(DEMO_DBC)
        stats = compute_signal_stats(load_fixture("demo_5s.jsonl"), database)
        assert [entry.can_id for entry in stats] == [256] * 3 + [512] * 3 + [768] * 4 + [1024] * 3
        assert [entry.signal_name for entry in stats if entry.can_id == 256] == [
            "EngineRPM",
            "CoolantTempC",
            "ThrottlePositionPct",
        ]

    def test_signal_stats_excludes_error_frames(self):
        database = SignalDatabase.from_file(DEMO_DBC)
        session = session_of(
            frame(1.0, can_id=256, data=[0x80, 0x0C, 90, 20, 0, 0, 0, 0]),
            frame(1.1, can_id=256, data=[0x90, 0x0C, 90, 20, 0, 0, 0, 0], error=True),
        )
        stats = compute_signal_stats(session, database)
        rpm = next(entry for entry in stats if entry.signal_name == "EngineRPM")
        assert rpm.samples == 1
        assert rpm.minimum == rpm.maximum == rpm.last == 800.0

    def test_signal_stats_without_matching_frames(self):
        database = SignalDatabase.from_file(DEMO_DBC)
        session = session_of(frame(1.0, can_id=0x7DF))
        assert compute_signal_stats(session, database) == ()
