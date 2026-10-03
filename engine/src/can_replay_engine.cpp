// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// Implementation of CanReplayEngine (see can_replay_engine.hpp).

#include "canforge/can_replay_engine.hpp"

#include <algorithm>
#include <stdexcept>
#include <utility>

namespace canforge {

CanReplayEngine::CanReplayEngine(std::vector<CanFrame> frames, double speed)
    : frames_(std::move(frames)), speed_(speed) {
    if (!(speed_ > 0.0)) {
        throw std::invalid_argument("canforge: replay speed must be > 0");
    }
    // stable sort keeps the original order of frames with equal timestamps
    std::stable_sort(frames_.begin(), frames_.end(),
                     [](const CanFrame& a, const CanFrame& b) {
                         return a.timestamp_seconds() < b.timestamp_seconds();
                     });
}

CanReplayEngine::~CanReplayEngine() {
    stop();
}

void CanReplayEngine::set_callback(Callback callback) noexcept {
    std::lock_guard<std::mutex> lock(state_mutex_);
    callback_ = std::move(callback);
}

void CanReplayEngine::set_speed(double speed) {
    if (!(speed > 0.0)) {
        throw std::invalid_argument("canforge: replay speed must be > 0");
    }
    std::lock_guard<std::mutex> lock(state_mutex_);
    speed_ = speed;
    state_cv_.notify_all();
}

double CanReplayEngine::speed() const noexcept {
    std::lock_guard<std::mutex> lock(state_mutex_);
    return speed_;
}

void CanReplayEngine::start() {
    stop_worker();
    std::lock_guard<std::mutex> lock(state_mutex_);
    position_ = 0;
    emitted_ = 0;
    paused_ = false;
    stop_requested_ = false;
    async_ = false;
    state_ = State::Running;
}

void CanReplayEngine::start_async() {
    stop_worker();
    std::lock_guard<std::mutex> lock(state_mutex_);
    position_ = 0;
    emitted_ = 0;
    paused_ = false;
    stop_requested_ = false;
    async_ = true;
    state_ = State::Running;
    worker_ = std::jthread([this](std::stop_token token) { run(token); });
}

void CanReplayEngine::pause() {
    std::lock_guard<std::mutex> lock(state_mutex_);
    if (state_ == State::Running) {
        paused_ = true;
        state_ = State::Paused;
    }
    state_cv_.notify_all();
}

void CanReplayEngine::resume() {
    std::lock_guard<std::mutex> lock(state_mutex_);
    if (state_ == State::Paused) {
        paused_ = false;
        state_ = State::Running;
    }
    state_cv_.notify_all();
}

void CanReplayEngine::stop() {
    {
        std::lock_guard<std::mutex> lock(state_mutex_);
        stop_requested_ = true;
        paused_ = false;
        state_ = State::Stopped;
    }
    state_cv_.notify_all();
    stop_worker();
}

CanReplayEngine::State CanReplayEngine::state() const noexcept {
    std::lock_guard<std::mutex> lock(state_mutex_);
    return state_;
}

std::size_t CanReplayEngine::frame_count() const noexcept {
    return frames_.size();
}

std::size_t CanReplayEngine::emitted_count() const noexcept {
    std::lock_guard<std::mutex> lock(state_mutex_);
    return emitted_;
}

std::size_t CanReplayEngine::step(double now_s) {
    std::vector<CanFrame> due;
    {
        std::lock_guard<std::mutex> lock(state_mutex_);
        if (async_ || state_ != State::Running) {
            return 0;
        }
        while (position_ < frames_.size() &&
               frames_[position_].timestamp_seconds() / speed_ <= now_s) {
            due.push_back(frames_[position_]);
            ++position_;
            ++emitted_;
        }
    }
    for (const auto& frame : due) {
        if (callback_) {
            callback_(frame);
        }
    }
    return due.size();
}

std::size_t CanReplayEngine::step_ms(uint64_t now_ms) {
    return step(static_cast<double>(now_ms) / 1000.0);
}

void CanReplayEngine::run(std::stop_token token) {
    double played_s = 0.0; // active playback time (excludes pauses)
    auto last = std::chrono::steady_clock::now();

    while (!token.stop_requested()) {
        CanFrame to_emit;
        bool have_frame = false;
        {
            std::unique_lock<std::mutex> lock(state_mutex_);
            if (stop_requested_ || position_ >= frames_.size()) {
                break;
            }
            if (paused_) {
                state_cv_.wait(lock, token, [this] { return !paused_ || stop_requested_; });
                if (stop_requested_ || token.stop_requested()) {
                    break;
                }
                last = std::chrono::steady_clock::now(); // resume from a fresh clock base
                continue;
            }
            const double scheduled = frames_[position_].timestamp_seconds() / speed_;
            if (played_s < scheduled) {
                const auto deadline =
                    last + std::chrono::duration_cast<std::chrono::steady_clock::duration>(
                               std::chrono::duration<double>(scheduled - played_s));
                state_cv_.wait_until(lock, token, deadline, [this] { return paused_ || stop_requested_; });
            }
            const auto now = std::chrono::steady_clock::now();
            played_s += std::chrono::duration<double>(now - last).count();
            last = now;
            if (stop_requested_ || token.stop_requested()) {
                break;
            }
            if (!paused_ && position_ < frames_.size()) {
                if (played_s >= frames_[position_].timestamp_seconds() / speed_) {
                    to_emit = frames_[position_];
                    ++position_;
                    ++emitted_;
                    have_frame = true;
                }
            }
        }
        if (have_frame && callback_) {
            callback_(to_emit); // invoked outside state_mutex_
        }
    }

    std::lock_guard<std::mutex> lock(state_mutex_);
    if (!stop_requested_) {
        state_ = State::Stopped; // playback finished on its own
    }
}

void CanReplayEngine::stop_worker() {
    if (worker_.joinable()) {
        worker_.request_stop();
        {
            std::lock_guard<std::mutex> lock(state_mutex_);
            state_cv_.notify_all();
        }
        worker_.join();
    }
}

} // namespace canforge
