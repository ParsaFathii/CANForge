// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// CanChannel: a named observation tap attached to a CanBus. Every frame
// transmitted on the bus is offered to the channel; the channel applies its
// optional CanFilter and then notifies all subscribers. Subscribers see both
// sides of the wire (the frame's `direction` field tells RX/TX).
//
// This is a SIMULATION observation component; nothing here touches real
// vehicle hardware.

#ifndef CANFORGE_CAN_CHANNEL_HPP
#define CANFORGE_CAN_CHANNEL_HPP

#include "canforge/can_filter.hpp"
#include "canforge/can_frame.hpp"

#include <atomic>
#include <cstdint>
#include <functional>
#include <mutex>
#include <optional>
#include <string>
#include <vector>

namespace canforge {

class CanChannel {
public:
    using Callback = std::function<void(const CanFrame&)>;

    explicit CanChannel(std::string name);

    /** Channel name (unique within a bus). */
    const std::string& name() const noexcept;

    /**
     * Registers a subscriber and returns its subscription id (monotonic,
     * starting at 1). Thread-safe.
     */
    uint64_t subscribe(Callback callback);

    /** Removes a subscription; returns false for an unknown id. Thread-safe. */
    bool unsubscribe(uint64_t id);

    /** Number of live subscriptions. Thread-safe. */
    std::size_t subscriber_count();

    /** Installs (or replaces) the acceptance filter applied before delivery. */
    void set_filter(const CanFilter& filter);

    /** Removes the acceptance filter (deliver everything). */
    void clear_filter();

    bool has_filter();

    /**
     * Offers a bus frame to the channel: applies the filter, snapshots the
     * subscriber list, then invokes every callback WITHOUT holding the lock
     * (callbacks may subscribe/unsubscribe freely).
     */
    void deliver(const CanFrame& frame);

private:
    struct Entry {
        uint64_t id;
        Callback callback;
    };

    mutable std::mutex mutex_;
    std::string name_;
    std::vector<Entry> subscribers_;
    std::optional<CanFilter> filter_;
    std::atomic<uint64_t> next_id_{1};
};

} // namespace canforge

#endif // CANFORGE_CAN_CHANNEL_HPP
