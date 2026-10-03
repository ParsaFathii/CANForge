// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// CanRecorder: bounded, thread-safe buffer of recorded simulation frames.
// Frames are captured from the buses by the Engine; the buffer keeps the
// newest `capacity` entries (default 10000) and can export the whole buffer
// as JSON, CSV or TXT text.
//
// SIMULATION ONLY: recorded frames belong to the educational CANForge model.

#ifndef CANFORGE_CAN_RECORDER_HPP
#define CANFORGE_CAN_RECORDER_HPP

#include "canforge/can_frame.hpp"

#include <cstddef>
#include <deque>
#include <mutex>
#include <stdexcept>
#include <string>
#include <vector>

namespace canforge {

class CanRecorder {
public:
    /** A recorded frame plus the name of the bus (or channel) it came from. */
    struct Entry {
        CanFrame frame;
        std::string source;
    };

    static constexpr std::size_t kDefaultCapacity = 10000;

    /** @throw std::invalid_argument when capacity == 0. */
    explicit CanRecorder(std::size_t capacity = kDefaultCapacity) : capacity_(capacity) {
        if (capacity_ == 0) {
            throw std::invalid_argument("canforge: recorder capacity must be > 0");
        }
    }

    /** Appends a frame; drops the oldest entry when the buffer is full. Thread-safe. */
    void record(const CanFrame& frame, const std::string& source) {
        std::lock_guard<std::mutex> lock(mutex_);
        if (entries_.size() >= capacity_) {
            entries_.pop_front();
        }
        entries_.push_back({frame, source});
    }

    std::size_t size() const noexcept {
        std::lock_guard<std::mutex> lock(mutex_);
        return entries_.size();
    }

    std::size_t capacity() const noexcept { return capacity_; }

    void clear() noexcept {
        std::lock_guard<std::mutex> lock(mutex_);
        entries_.clear();
    }

    /** Copy of the recorded frames, oldest first. Thread-safe. */
    std::vector<Entry> snapshot() const {
        std::lock_guard<std::mutex> lock(mutex_);
        return {entries_.begin(), entries_.end()};
    }

    /**
     * Exports the buffer as a JSON array of frame objects:
     *   {"can_id":256,"can_id_hex":"0x100","extended":false,"dlc":8,
     *    "data":[16,39,...],"data_hex":"10 27 ...","timestamp":1.5,
     *    "channel":0,"direction":"tx","flags":{"rtr":false,"error":false}}
     * timestamp is fractional seconds with nanosecond formatting.
     */
    std::string to_json() const;

    /**
     * Exports the buffer as CSV with the header
     *   timestamp,channel,direction,can_id,dlc,data_hex
     * (channel column carries the source bus name; data_hex is space
     * separated and never contains commas).
     */
    std::string to_csv() const;

    /**
     * Exports the buffer as plain text, one frame per line:
     *   <ts> <bus-or-channel> <RX|TX> 0x<ID> [8] 10 27 00 ...
     */
    std::string to_txt() const;

private:
    mutable std::mutex mutex_;
    std::deque<Entry> entries_;
    std::size_t capacity_;
};

} // namespace canforge

#endif // CANFORGE_CAN_RECORDER_HPP
