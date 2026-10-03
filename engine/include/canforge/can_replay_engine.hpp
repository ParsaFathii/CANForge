// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// CanReplayEngine: replays a recorded sequence of simulation frames through
// a callback, honoring the original timestamps compressed or expanded by a
// speed multiplier (speed 2.0 plays a 10 s recording in 5 s).
//
// Two modes:
//   - deterministic: start() + step(now_s) — every frame whose scheduled
//     time (original timestamp / speed) is <= now_s is emitted, in order.
//     This is the mode used by tests and the backend.
//   - real time: start_async() — a std::jthread emits frames on a steady
//     clock, honoring pause()/resume()/stop().
//
// SIMULATION ONLY: replays previously captured synthetic traffic.

#ifndef CANFORGE_CAN_REPLAY_ENGINE_HPP
#define CANFORGE_CAN_REPLAY_ENGINE_HPP

#include "canforge/can_frame.hpp"

#include <chrono>
#include <condition_variable>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <mutex>
#include <thread>
#include <vector>

namespace canforge {

class CanReplayEngine {
public:
    enum class State { Idle, Running, Paused, Stopped };

    using Callback = std::function<void(const CanFrame&)>;

    /**
     * @param frames recorded frames; they are stable-sorted by timestamp so
     *               the schedule is monotonic (order preserved for equal ts).
     * @param speed  playback speed multiplier (> 0).
     * @throw std::invalid_argument when speed <= 0.
     */
    explicit CanReplayEngine(std::vector<CanFrame> frames, double speed = 1.0);

    ~CanReplayEngine();

    CanReplayEngine(const CanReplayEngine&) = delete;
    CanReplayEngine& operator=(const CanReplayEngine&) = delete;

    void set_callback(Callback callback) noexcept;

    /** Playback speed multiplier (> 0); takes effect at the next scheduling point. */
    void set_speed(double speed);

    double speed() const noexcept;

    /** (Re)starts playback from the beginning in deterministic step mode. */
    void start();

    /** Starts real-time playback on a background thread (from the beginning). */
    void start_async();

    /** Freezes playback (deterministic step() stops emitting; async holds). */
    void pause();

    /** Continues paused playback. */
    void resume();

    /** Ends playback (final for this run); joins the async worker. */
    void stop();

    State state() const noexcept;

    std::size_t frame_count() const noexcept;

    /** Frames emitted since the last start()/start_async(). */
    std::size_t emitted_count() const noexcept;

    /**
     * Deterministic mode: emits every not-yet-emitted frame whose scheduled
     * time (timestamp / speed) is <= now_s. Returns the number emitted by
     * this call. Only works while running (never in async mode or after
     * stop()); pausing holds the position.
     */
    std::size_t step(double now_s);

    /** Convenience wrapper: step(now_ms / 1000.0). */
    std::size_t step_ms(uint64_t now_ms);

private:
    void run(std::stop_token token);
    void stop_worker();

    std::vector<CanFrame> frames_;
    Callback callback_;
    mutable std::mutex state_mutex_;
    std::condition_variable_any state_cv_; // stop_token overloads required
    double speed_ = 1.0;
    State state_ = State::Idle;
    bool paused_ = false;
    bool stop_requested_ = false;
    bool async_ = false;
    std::size_t position_ = 0;
    std::size_t emitted_ = 0;
    std::jthread worker_;
};

} // namespace canforge

#endif // CANFORGE_CAN_REPLAY_ENGINE_HPP
