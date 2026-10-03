// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// CanBus: a simulated CAN bus. Routing model — when a frame is transmitted
// on the bus it is delivered, in order, to
//   (a) every attached ECU except the sender (rx counters + responder
//       matching; responses are cascaded through the same transmit path),
//   (b) every channel (observation taps),
//   (c) the frame hook (recorder / statistics / engine callback).
//
// Thread-safety: structural mutation (attach_ecu / create_channel /
// set_frame_hook) and transmit() are NOT internally serialized — the Engine
// facade serializes all access through its own mutex. Channels carry their
// own lock and may be subscribed to from any thread at any time.
//
// SIMULATION ONLY: this bus is a mathematical model for education.

#ifndef CANFORGE_CAN_BUS_HPP
#define CANFORGE_CAN_BUS_HPP

#include "canforge/can_channel.hpp"
#include "canforge/can_frame.hpp"
#include "canforge/virtual_ecu.hpp"

#include <atomic>
#include <cstdint>
#include <functional>
#include <memory>
#include <string>
#include <vector>

namespace canforge {

class CanBus {
public:
    /** Invoked synchronously for every frame transmitted on the bus. */
    using FrameHook = std::function<void(const CanFrame&, const CanBus&)>;

    /** Safety cap against runaway responder cascades (ping-pong loops). */
    static constexpr uint64_t kMaxCascadedFrames = 1000;

    CanBus(std::string name, uint32_t bitrate, uint16_t channel_index) noexcept;

    const std::string& name() const noexcept;
    uint32_t bitrate() const noexcept;
    uint16_t channel_index() const noexcept;
    uint64_t frame_count() const noexcept;

    /** Clears the transmitted-frame counter (engine reset). */
    void reset_frame_count() noexcept;

    /** Attaches an ECU; throws std::invalid_argument on duplicate names. */
    void attach_ecu(std::shared_ptr<VirtualECU> ecu);

    const std::vector<std::shared_ptr<VirtualECU>>& ecus() const noexcept;

    std::shared_ptr<VirtualECU> find_ecu(const std::string& ecu_name) const noexcept;

    /** Creates a named observation channel; duplicate names throw. */
    std::shared_ptr<CanChannel> create_channel(const std::string& channel_name);

    const std::vector<std::shared_ptr<CanChannel>>& channels() const noexcept;

    void set_frame_hook(FrameHook hook) noexcept;

    /**
     * Transmits `frame` on the bus on behalf of `sender_ecu` (empty string
     * for externally injected frames). Delivery order per frame: other ECUs
     * (which may queue responder responses), channels, frame hook. Queued
     * responses are transmitted the same way until the cascade cap is hit.
     * Returns the number of frames actually transmitted (>= 1 on success).
     */
    uint64_t transmit(const CanFrame& frame, const std::string& sender_ecu);

private:
    std::string name_;
    uint32_t bitrate_ = 0;
    uint16_t channel_index_ = 0;
    std::atomic<uint64_t> frame_count_{0};
    std::vector<std::shared_ptr<VirtualECU>> ecus_;
    std::vector<std::shared_ptr<CanChannel>> channels_;
    FrameHook hook_;
};

} // namespace canforge

#endif // CANFORGE_CAN_BUS_HPP
