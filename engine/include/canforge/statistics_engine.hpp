// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// StatisticsEngine: deterministic traffic statistics for the simulated buses
// (worklog Contract Clarification #3). All data is derived from engine events
// — there is never any random or estimated input.
//
//   - total_frames / error_frames: monotonic counters.
//   - frames_per_second / bytes_per_second: measured over a sliding 1.0 s
//     window, i.e. frames whose timestamp t satisfies
//     uptime - 1.0 <= t <= uptime (both ends inclusive). bytes = sum of DLC.
//   - bus_utilization_pct: sum over the frames in the same window of
//     cf_frame_wire_bits(frame) / bus_bitrate * 100, summed across buses.
//   - per_id_counts: transmissions per CAN identifier.
//   - history: one sample per second of uptime {t, fps, bytes_per_second},
//     most recent 600 samples.
//
// Thread-safe: every method takes the internal mutex.

#ifndef CANFORGE_STATISTICS_ENGINE_HPP
#define CANFORGE_STATISTICS_ENGINE_HPP

#include "canforge/can_frame.hpp"

#include <cstdint>
#include <deque>
#include <map>
#include <mutex>
#include <vector>

namespace canforge {

struct StatisticsSnapshot {
    uint64_t total_frames = 0;
    uint64_t error_frames = 0;
    uint32_t active_ecu_count = 0;
    double frames_per_second = 0.0;
    double bytes_per_second = 0.0;
    double bus_utilization_pct = 0.0;
    uint64_t uptime_ms = 0;
    std::map<uint32_t, uint64_t> per_id_counts;

    struct HistorySample {
        double t = 0.0;               // seconds since start
        double frames_per_second = 0.0;
        double bytes_per_second = 0.0;
    };
    std::vector<HistorySample> history; // newest last, max 600 entries
};

class StatisticsEngine {
public:
    static constexpr double kWindowSeconds = 1.0;
    static constexpr std::size_t kMaxHistorySamples = 600;

    /**
     * Records one transmitted frame. `bus_bitrate` is the bitrate of the bus
     * the frame was sent on (0 → excluded from utilization math).
     */
    void on_frame(const CanFrame& frame, uint32_t bus_bitrate);

    /** Records a rejected frame (validation error). */
    void on_error() noexcept;

    /** Number of ECUs currently attached to the simulation. */
    void set_active_ecu_count(uint32_t count) noexcept;

    /**
     * Appends history samples for every full second that has passed since
     * the last call (samples carry the 1 s window ending at their t).
     * Accurate when the engine is stepped regularly.
     */
    void update_history(uint64_t uptime_ms);

    /** Window statistics as of `uptime_ms` (prunes the sliding window). */
    StatisticsSnapshot snapshot(uint64_t uptime_ms) const;

    /** Clears every counter, the window and the history. */
    void reset() noexcept;

private:
    struct WindowEntry {
        double t;             // frame timestamp in seconds
        uint32_t dlc;
        uint32_t wire_bits;
        uint32_t bus_bitrate;
    };

    void prune_window_locked(double uptime_s);
    void compute_window_locked(double uptime_s, uint64_t& frames, uint64_t& bytes, double& utilization) const;

    mutable std::mutex mutex_;
    uint64_t total_frames_ = 0;
    uint64_t error_frames_ = 0;
    uint32_t active_ecu_count_ = 0;
    std::map<uint32_t, uint64_t> per_id_counts_;
    std::deque<WindowEntry> window_;
    std::deque<StatisticsSnapshot::HistorySample> history_;
    double next_history_s_ = 1.0;
};

} // namespace canforge

#endif // CANFORGE_STATISTICS_ENGINE_HPP
