// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// Implementation of CanChannel (see can_channel.hpp).

#include "canforge/can_channel.hpp"

namespace canforge {

CanChannel::CanChannel(std::string name) : name_(std::move(name)) {}

const std::string& CanChannel::name() const noexcept {
    return name_;
}

uint64_t CanChannel::subscribe(Callback callback) {
    std::lock_guard<std::mutex> lock(mutex_);
    const uint64_t id = next_id_++;
    subscribers_.push_back({id, std::move(callback)});
    return id;
}

bool CanChannel::unsubscribe(uint64_t id) {
    std::lock_guard<std::mutex> lock(mutex_);
    for (auto it = subscribers_.begin(); it != subscribers_.end(); ++it) {
        if (it->id == id) {
            subscribers_.erase(it);
            return true;
        }
    }
    return false;
}

std::size_t CanChannel::subscriber_count() {
    std::lock_guard<std::mutex> lock(mutex_);
    return subscribers_.size();
}

void CanChannel::set_filter(const CanFilter& filter) {
    std::lock_guard<std::mutex> lock(mutex_);
    filter_ = filter;
}

void CanChannel::clear_filter() {
    std::lock_guard<std::mutex> lock(mutex_);
    filter_.reset();
}

bool CanChannel::has_filter() {
    std::lock_guard<std::mutex> lock(mutex_);
    return filter_.has_value();
}

void CanChannel::deliver(const CanFrame& frame) {
    std::vector<Callback> to_notify;
    {
        std::lock_guard<std::mutex> lock(mutex_);
        if (filter_.has_value() && !filter_->matches(frame)) {
            return;
        }
        to_notify.reserve(subscribers_.size());
        for (const auto& entry : subscribers_) {
            to_notify.push_back(entry.callback);
        }
    }
    // Callbacks run without the lock so they may (un)subscribe freely.
    for (const auto& callback : to_notify) {
        if (callback) {
            callback(frame);
        }
    }
}

} // namespace canforge
