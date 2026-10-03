# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Tests for canforge_analytics.timeseries (buckets, gaps, percentiles)."""

from __future__ import annotations

import pytest
from helpers import frame, load_fixture

from canforge_analytics import bucketize, inter_arrival_gaps, percentile


class TestBucketize:
    def test_buckets_clean_fixture(self):
        buckets = bucketize(load_fixture("demo_5s.jsonl").frames)
        assert len(buckets) == 5
        for bucket in buckets:
            assert bucket.frame_count == 135
            assert bucket.byte_count == 1080
            assert bucket.distinct_ids == 4
        assert buckets[0].start_s == 0.0
        assert buckets[0].end_s == 1.0
        assert buckets[4].start_s == 4.0

    def test_buckets_include_empty_ones(self):
        frames = [frame(0.0), frame(0.5), frame(3.0), frame(3.5)]
        buckets = bucketize(frames, 1.0)
        assert len(buckets) == 4
        assert [b.frame_count for b in buckets] == [2, 0, 0, 2]
        assert [b.byte_count for b in buckets] == [16, 0, 0, 16]
        assert [b.distinct_ids for b in buckets] == [1, 0, 0, 1]

    def test_custom_bucket_seconds(self):
        buckets = bucketize(load_fixture("demo_5s.jsonl").frames, 0.5)
        assert len(buckets) == 10
        assert sum(b.frame_count for b in buckets) == 675
        assert buckets[0].start_s == 0.0 and buckets[0].end_s == 0.5

    def test_distinct_ids_per_bucket(self):
        frames = [
            frame(0.1, can_id=0x100),
            frame(0.2, can_id=0x200),
            frame(1.1, can_id=0x200),
        ]
        buckets = bucketize(frames)
        assert buckets[0].distinct_ids == 2
        assert buckets[1].distinct_ids == 1

    def test_bucketize_sorts_input(self):
        frames = [frame(2.0), frame(0.0), frame(1.0)]
        buckets = bucketize(frames)
        assert [b.frame_count for b in buckets] == [1, 1, 1]

    def test_empty_input(self):
        assert bucketize([]) == []

    def test_invalid_bucket_seconds(self):
        with pytest.raises(ValueError):
            bucketize([frame(0.0)], 0.0)


class TestInterArrivalGaps:
    def test_gaps_clean_fixture(self):
        gaps = inter_arrival_gaps(load_fixture("demo_5s.jsonl").frames)
        assert sorted(gaps) == [0x100, 0x200, 0x300, 0x400]
        assert len(gaps[0x100]) == 499
        assert all(g == pytest.approx(0.01, abs=1e-6) for g in gaps[0x100])
        assert len(gaps[0x300]) == 24
        assert all(g == pytest.approx(0.2, abs=1e-6) for g in gaps[0x300])

    def test_gap_in_anomaly_fixture(self):
        gaps = inter_arrival_gaps(load_fixture("demo_anomaly.jsonl").frames)
        assert max(gaps[0x400]) == pytest.approx(1.5, abs=1e-6)
        assert len(gaps[0x400]) == 35
        assert sum(1 for g in gaps[0x400] if g > 0.11) == 1

    def test_gaps_independent_of_input_order(self):
        ordered = [frame(i * 0.1) for i in range(10)]
        reversed_frames = list(reversed(ordered))
        assert inter_arrival_gaps(ordered) == inter_arrival_gaps(reversed_frames)

    def test_single_frame_has_no_gaps(self):
        gaps = inter_arrival_gaps([frame(1.0)])
        assert gaps == {0x100: []}


class TestPercentile:
    def test_percentile_known_values(self):
        values = list(range(1, 101))
        assert percentile(values, 0) == 1
        assert percentile(values, 50) == pytest.approx(50.5)
        assert percentile(values, 95) == pytest.approx(95.05)
        assert percentile(values, 100) == 100

    def test_percentile_interpolates(self):
        # 30 gaps: 26 x 0.1 and 4 x 0.5 -> p95 interpolates inside the 0.5 block
        gaps = [0.1] * 26 + [0.5] * 4
        assert percentile(gaps, 95) == pytest.approx(0.5)
        # 17 gaps: 16 x 0.2 and 1 x 1.6 -> p95 = 0.2*0.8 + 1.6*0.2 = 0.48
        gaps2 = [0.2] * 16 + [1.6]
        assert percentile(gaps2, 95) == pytest.approx(0.48)

    def test_percentile_empty_and_single(self):
        assert percentile([], 95) == 0.0
        assert percentile([7.5], 95) == 7.5

    def test_percentile_invalid_q(self):
        with pytest.raises(ValueError):
            percentile([1.0], 101)
        with pytest.raises(ValueError):
            percentile([1.0], -1)
