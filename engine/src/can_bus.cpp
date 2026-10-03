// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// Implementation of CanBus (see can_bus.hpp).

#include "canforge/can_bus.hpp"

#include <stdexcept>
#include <utility>

namespace canforge {

CanBus::CanBus(std::string name, uint32_t bitrate, uint16_t channel_index) noexcept
    : name_(std::move(name)), bitrate_(bitrate), channel_index_(channel_index) {}

const std::string& CanBus::name() const noexcept {
    return name_;
}

uint32_t CanBus::bitrate() const noexcept {
    return bitrate_;
}

uint16_t CanBus::channel_index() const noexcept {
    return channel_index_;
}

uint64_t CanBus::frame_count() const noexcept {
    return frame_count_.load(std::memory_order_relaxed);
}

void CanBus::reset_frame_count() noexcept {
    frame_count_.store(0, std::memory_order_relaxed);
}

void CanBus::attach_ecu(std::shared_ptr<VirtualECU> ecu) {
    if (!ecu) {
        throw std::invalid_argument("canforge: cannot attach a null ECU");
    }
    if (find_ecu(ecu->name())) {
        throw std::invalid_argument("canforge: ECU '" + ecu->name() +
                                    "' already attached to bus '" + name_ + "'");
    }
    ecus_.push_back(std::move(ecu));
}

const std::vector<std::shared_ptr<VirtualECU>>& CanBus::ecus() const noexcept {
    return ecus_;
}

std::shared_ptr<VirtualECU> CanBus::find_ecu(const std::string& ecu_name) const noexcept {
    for (const auto& ecu : ecus_) {
        if (ecu->name() == ecu_name) {
            return ecu;
        }
    }
    return nullptr;
}

std::shared_ptr<CanChannel> CanBus::create_channel(const std::string& channel_name) {
    for (const auto& channel : channels_) {
        if (channel->name() == channel_name) {
            throw std::invalid_argument("canforge: channel '" + channel_name +
                                        "' already exists on bus '" + name_ + "'");
        }
    }
    auto channel = std::make_shared<CanChannel>(channel_name);
    channels_.push_back(channel);
    return channel;
}

const std::vector<std::shared_ptr<CanChannel>>& CanBus::channels() const noexcept {
    return channels_;
}

void CanBus::set_frame_hook(FrameHook hook) noexcept {
    hook_ = std::move(hook);
}

uint64_t CanBus::transmit(const CanFrame& frame, const std::string& sender_ecu) {
    // Work queue: the initial frame plus any responder responses generated
    // while delivering it. Processing breadth-first keeps delivery order
    // deterministic and bounds runaway responder ping-pong.
    std::vector<std::pair<CanFrame, std::string>> queue;
    queue.emplace_back(frame, sender_ecu);

    uint64_t transmitted = 0;
    while (!queue.empty() && transmitted < kMaxCascadedFrames) {
        const auto current = std::move(queue.front());
        queue.erase(queue.begin());
        const std::string& sender = current.second;

        frame_count_.fetch_add(1, std::memory_order_relaxed);
        ++transmitted;

        // (a) deliver to every other ECU; collect responder output
        for (const auto& ecu : ecus_) {
            if (ecu->name() == sender) {
                continue;
            }
            for (auto& response : ecu->on_receive(current.first)) {
                queue.emplace_back(std::move(response), ecu->name());
            }
        }

        // (b) observation channels
        for (const auto& channel : channels_) {
            channel->deliver(current.first);
        }

        // (c) recorder / statistics / engine callback
        if (hook_) {
            hook_(current.first, *this);
        }
    }
    return transmitted;
}

} // namespace canforge
