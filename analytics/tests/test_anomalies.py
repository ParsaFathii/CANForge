# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Tests for canforge_analytics.anomalies (documented heuristics)."""

from __future__ import annotations

import pytest
from helpers import DEMO_PRESET, frame, load_fixture, session_of

from canforge_analytics import detect_anomalies, load_preset

PERIODS = {0x100: 0.01, 0x200: 0.05, 0x300: 0.2, 0x400: 0.1}


def _demo_periods():
    return load_preset(DEMO_PRESET).periods


class TestCleanSession:
    def test_clean_fixture_has_no_anomalies(self):
        session = load_fixture("demo_5s.jsonl")
        assert detect_anomalies(session, _demo_periods()) == []

    def test_single_frame_session_no_anomalies(self):
        session = session_of(frame(1.0, can_id=0x400))
        assert detect_anomalies(session, {0x400: 0.1}) == []

    def test_empty_session_no_anomalies(self):
        assert detect_anomalies(session_of(), PERIODS) == []


class TestPeriodicGap:
    def test_gap_in_anomaly_fixture_detected(self):
        session = load_fixture("demo_anomaly.jsonl")
        anomalies = detect_anomalies(session, _demo_periods())
        gaps = [a for a in anomalies if a.kind == "periodic_gap"]
        assert len(gaps) == 1
        anomaly = gaps[0]
        assert anomaly.can_id == 0x400
        assert anomaly.severity == "warning"
        assert anomaly.evidence["expected_period_s"] == pytest.approx(0.1)
        assert anomaly.evidence["max_gap_s"] == pytest.approx(1.5)
        assert anomaly.evidence["p95_gap_s"] == pytest.approx(0.1)
        assert anomaly.evidence["max_ratio"] == pytest.approx(15.0)
        assert anomaly.evidence["triggered_by"] == "max"
        assert "0x400" in anomaly.explanation

    def test_p95_gap_triggers_for_sustained_jitter(self):
        # 30 gaps: 26 fast (0.1 s) + 4 slow (0.5 s) -> p95 = 0.5 s > 2.5x0.1 s
        times = []
        t = 100.0
        for gap in [0.1] * 26 + [0.5] * 4:
            times.append(t)
            t += gap
        session = session_of(*[frame(ts, can_id=0x400) for ts in times])
        anomalies = detect_anomalies(session, {0x400: 0.1})
        assert len(anomalies) == 1
        assert anomalies[0].kind == "periodic_gap"
        assert anomalies[0].evidence["triggered_by"] == "p95"

    def test_gap_needs_minimum_samples(self):
        # Only two frames (a single gap): too little evidence to judge periodicity.
        session = session_of(frame(1.0, can_id=0x400), frame(2.0, can_id=0x400))
        assert detect_anomalies(session, {0x400: 0.1}) == []

    def test_no_preset_skips_gap_heuristic(self):
        session = load_fixture("demo_anomaly.jsonl")
        kinds = [a.kind for a in detect_anomalies(session)]
        assert "periodic_gap" not in kinds

    def test_unknown_ids_are_ignored(self):
        # 0x7DF has no expected period; its irregular arrivals must not flag.
        times = [1.0, 2.0, 3.7, 9.0]
        session = session_of(*[frame(ts, can_id=0x7DF) for ts in times])
        assert detect_anomalies(session, PERIODS) == []


class TestErrorFrames:
    def test_error_frame_detected(self):
        session = load_fixture("demo_anomaly.jsonl")
        anomalies = detect_anomalies(session)
        errors = [a for a in anomalies if a.kind == "error_frame"]
        assert len(errors) == 1
        anomaly = errors[0]
        assert anomaly.severity == "critical"
        assert anomaly.evidence["count"] == 1
        assert anomaly.evidence["can_ids"] == ["0x0"]
        assert anomaly.evidence["first_seen_s"] == pytest.approx(1.25)
        assert "error" in anomaly.explanation.lower()

    def test_csv_variant_loses_error_flag(self):
        """CSV cannot carry flags: the error frame becomes a plain rx frame.

        The 1.5 s gap is still detected; the (now ordinary) 0x0 frame shows up
        as an ID disappearance instead of an error frame. Documented format
        limitation of the backend CSV export.
        """
        session = load_fixture("demo_anomaly.csv")
        kinds = [a.kind for a in detect_anomalies(session, _demo_periods())]
        assert kinds == ["periodic_gap", "id_disappearance"]


class TestIdDisappearance:
    def test_disappearance_detected(self):
        frames = [frame(t, can_id=0x100) for t in (0.0, 0.5, 1.0, 1.5)]
        frames += [frame(t, can_id=0x200) for t in (0.0, 1.0, 2.0, 3.0)]
        session = session_of(*frames)
        anomalies = detect_anomalies(session)
        assert [a.kind for a in anomalies] == ["id_disappearance"]
        anomaly = anomalies[0]
        assert anomaly.can_id == 0x100
        assert anomaly.severity == "warning"
        assert anomaly.evidence["frames_first_half"] == 4
        assert anomaly.evidence["last_seen_s"] == pytest.approx(1.5)
        assert anomaly.explanation

    def test_disappearance_ignores_error_frames(self):
        # 0x555 appears only as an error frame in the first half: the error
        # itself is reported, but 0x555 is NOT treated as a vanished message.
        frames = [frame(0.5, can_id=0x555, error=True), frame(2.5, can_id=0x200)]
        session = session_of(*frames)
        kinds = [a.kind for a in detect_anomalies(session)]
        assert kinds == ["error_frame"]

    def test_all_ids_alive_no_disappearance(self):
        frames = [frame(0.0), frame(3.0), frame(0.0, can_id=0x200), frame(3.0, can_id=0x200)]
        assert detect_anomalies(session_of(*frames)) == []


class TestBurst:
    def test_burst_detected(self):
        # Traffic in buckets 0-2 with a burst in bucket 1, quiet buckets 3-8,
        # and one late frame stretching the span to 10 buckets.
        frames = [frame(t * 0.01, can_id=0x100) for t in range(50)]
        frames += [frame(1.0 + t * 0.002, can_id=0x100) for t in range(400)]  # burst
        frames += [frame(2.0 + t * 0.01, can_id=0x100) for t in range(50)]
        frames.append(frame(9.5, can_id=0x100))
        session = session_of(*frames)
        anomalies = detect_anomalies(session)
        bursts = [a for a in anomalies if a.kind == "burst"]
        assert len(bursts) == 1
        anomaly = bursts[0]
        assert anomaly.severity == "warning"
        assert anomaly.evidence["bucket_index"] == 1
        assert anomaly.evidence["bucket_frames"] == 400
        assert anomaly.evidence["ratio"] > 3.0
        assert anomaly.evidence["mean_bucket_frames"] == pytest.approx(50.1, abs=0.01)
        assert "burst" in anomaly.explanation

    def test_uniform_traffic_no_burst(self):
        frames = [frame(t * 0.01) for t in range(500)]
        assert detect_anomalies(session_of(*frames)) == []


class TestAnomalyFixtureOverall:
    def test_anomaly_fixture_exact_findings(self):
        session = load_fixture("demo_anomaly.jsonl")
        anomalies = detect_anomalies(session, _demo_periods())
        assert [(a.kind, a.can_id) for a in anomalies] == [
            ("periodic_gap", 0x400),
            ("error_frame", None),
        ]

    def test_every_anomaly_carries_evidence_and_explanation(self):
        session = load_fixture("demo_anomaly.jsonl")
        for anomaly in detect_anomalies(session, _demo_periods()):
            assert anomaly.title
            assert anomaly.evidence
            assert anomaly.explanation
            assert anomaly.severity in ("info", "warning", "critical")
            for value in anomaly.evidence.values():
                assert isinstance(value, (str, int, float, list))
