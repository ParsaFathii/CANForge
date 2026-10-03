// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// Implementation of StatisticsEngine — deterministic traffic statistics for
// the simulated buses (see statistics_engine.hpp and worklog Contract
// Clarification #3).

#include "canforge/statistics_engine.hpp"

#include <vector>

namespace canforge {

void StatisticsEngine::on_frame(const CanFrame& frame, uint32_t bus_bitrate) {
    std::lock_guard<std::mutex> lock(mutex_);
    ++total_frames_;
    ++per_id_counts_[frame.id()];
    window_.push_back({frame.timestamp_seconds(), frame.dlc(), frame.wire_bits(), bus_bitrate});
    // keep only the trailing 1 s window (relative to the newest frame)
    const double newest = window_.back().t;
    while (!window_.empty() && window_.front().t < newest - kWindowSeconds) {
        window_.pop_front();
    }
}

void StatisticsEngine::on_error() noexcept {
    std::lock_guard<std::mutex> lock(mutex_);
    ++error_frames_;
}

void StatisticsEngine::set_active_ecu_count(uint32_t count) noexcept {
    std::lock_guard<std::mutex> lock(mutex_);
    active_ecu_count_ = count;
}

void StatisticsEngine::prune_window_locked(double uptime_s) {
    while (!window_.empty() && window_.front().t < uptime_s - kWindowSeconds) {
        window_.pop_front();
    }
}

void StatisticsEngine::compute_window_locked(double uptime_s,
                                             uint64_t& frames,
                                             uint64_t& bytes,
                                             double& utilization) const {
    frames = 0;
    bytes = 0;
    utilization = 0.0;
    for (const auto& entry : window_) {
        if (entry.t >= uptime_s - kWindowSeconds && entry.t <= uptime_s) {
            ++frames;
            bytes += entry.dlc;
            if (entry.bus_bitrate > 0) {
                utilization += static_cast<double>(entry.wire_bits) /
                               static_cast<double>(entry.bus_bitrate) * 100.0;
            }
        }
    }
}

void StatisticsEngine::update_history(uint64_t uptime_ms) {
    std::lock_guard<std::mutex> lock(mutex_);
    const double uptime_s = static_cast<double>(uptime_ms) / 1000.0;
    while (next_history_s_ <= uptime_s) {
        const double sample_t = next_history_s_;
        prune_window_locked(sample_t);
        uint64_t frames = 0;
        uint64_t bytes = 0;
        double utilization = 0.0;
        compute_window_locked(sample_t, frames, bytes, utilization);

        StatisticsSnapshot::HistorySample sample;
        sample.t = sample_t;
        sample.frames_per_second = static_cast<double>(frames) / kWindowSeconds;
        sample.bytes_per_second = static_cast<double>(bytes) / kWindowSeconds;
        history_.push_back(sample);
        while (history_.size() > kMaxHistorySamples) {
            history_.pop_front();
        }
        next_history_s_ += 1.0;
    }
}

StatisticsSnapshot StatisticsEngine::snapshot(uint64_t uptime_ms) const {
    std::lock_guard<std::mutex> lock(mutex_);
    StatisticsSnapshot snap;
    snap.total_frames = total_frames_;
    snap.error_frames = error_frames_;
    snap.active_ecu_count = active_ecu_count_;
    snap.uptime_ms = uptime_ms;

    const double uptime_s = static_cast<double>(uptime_ms) / 1000.0;
    // no pruning here: entries outside the window are filtered by
    // compute_window_locked; on_frame()/update_history() keep the deque bounded
    uint64_t frames = 0;
    uint64_t bytes = 0;
    double utilization = 0.0;
    compute_window_locked(uptime_s, frames, bytes, utilization);
    snap.frames_per_second = static_cast<double>(frames) / kWindowSeconds;
    snap.bytes_per_second = static_cast<double>(bytes) / kWindowSeconds;
    snap.bus_utilization_pct = utilization;

    snap.per_id_counts = per_id_counts_;
    snap.history.assign(history_.begin(), history_.end());
    return snap;
}

void StatisticsEngine::reset() noexcept {
    std::lock_guard<std::mutex> lock(mutex_);
    total_frames_ = 0;
    error_frames_ = 0;
    active_ecu_count_ = 0;
    per_id_counts_.clear();
    window_.clear();
    history_.clear();
    next_history_s_ = 1.0;
}

} // namespace canforge
