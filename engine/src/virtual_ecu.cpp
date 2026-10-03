// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// Implementation of VirtualECU — a SIMULATED control unit for the CANForge
// educational model (see virtual_ecu.hpp).

#include "canforge/virtual_ecu.hpp"

#include <utility>

namespace canforge {

VirtualECU::VirtualECU(std::string name, std::string bus_name, uint32_t base_can_id) noexcept
    : name_(std::move(name)), bus_name_(std::move(bus_name)), base_can_id_(base_can_id) {}

cf_status_t VirtualECU::add_periodic(uint32_t can_id,
                                     uint8_t dlc,
                                     uint32_t period_ms,
                                     const std::string& pattern,
                                     uint64_t now_ms) {
    if (!cf_id_is_valid(can_id, false)) {
        return CF_ERR_INVALID_ID;
    }
    if (dlc > CANFORGE_MAX_DLC) {
        return CF_ERR_INVALID_DLC;
    }
    if (period_ms == 0 || pattern.empty()) {
        return CF_ERR_INVALID_ARG;
    }
    if (!cf_pattern_is_known(pattern)) {
        return CF_ERR_INVALID_ARG;
    }

    PeriodicMessageSpec spec;
    spec.can_id = can_id;
    spec.dlc = dlc;
    spec.period_ms = period_ms;
    spec.pattern = pattern;
    spec.next_due_ms = now_ms; // first emission on the first tick >= now_ms
    spec.sequence = 0;
    periodic_.push_back(spec);
    return CF_OK;
}

cf_status_t VirtualECU::add_responder(uint32_t request_id,
                                      uint32_t response_id,
                                      uint8_t response_dlc,
                                      const uint8_t* response_data) {
    if (!cf_id_is_valid(request_id, false) || !cf_id_is_valid(response_id, false)) {
        return CF_ERR_INVALID_ID;
    }
    if (response_dlc > CANFORGE_MAX_DLC) {
        return CF_ERR_INVALID_DLC;
    }
    if (response_data == nullptr && response_dlc > 0) {
        return CF_ERR_INVALID_ARG; // payload required for dlc > 0
    }

    ResponderRule rule;
    rule.request_id = request_id;
    rule.response_id = response_id;
    rule.response_dlc = response_dlc;
    if (response_data != nullptr) {
        for (uint8_t i = 0; i < CANFORGE_MAX_DATA; ++i) {
            rule.response_data[i] = response_data[i]; // zero-padded beyond dlc
        }
    }
    responders_.push_back(rule);
    return CF_OK;
}

std::vector<CanFrame> VirtualECU::tick(uint64_t now_ms, double uptime_s) {
    std::vector<CanFrame> emitted;
    for (auto& spec : periodic_) {
        if (now_ms < spec.next_due_ms) {
            continue;
        }
        const auto payload = cf_pattern_generate(spec.pattern, uptime_s, spec.sequence);
        ++spec.sequence;

        CanFrame frame(spec.can_id, spec.dlc, payload.data(),
                       static_cast<uint64_t>(now_ms) * 1000000ull, 0,
                       static_cast<uint8_t>(CF_DIR_TX), 0);
        emitted.push_back(frame);
        tx_count_.fetch_add(1, std::memory_order_relaxed);

        // Advance the schedule past now_ms without emitting catch-up bursts:
        // at most one frame per spec per tick, phase preserved.
        do {
            spec.next_due_ms += spec.period_ms;
        } while (spec.next_due_ms <= now_ms);
    }
    return emitted;
}

std::vector<CanFrame> VirtualECU::on_receive(const CanFrame& frame) {
    rx_count_.fetch_add(1, std::memory_order_relaxed);

    for (const auto& rule : responders_) {
        if (rule.request_id != frame.id()) {
            continue;
        }
        CanFrame response(rule.response_id, rule.response_dlc, rule.response_data.data(),
                          frame.timestamp_ns(), frame.channel(),
                          static_cast<uint8_t>(CF_DIR_TX), 0);
        tx_count_.fetch_add(1, std::memory_order_relaxed);
        return {response}; // first matching rule wins
    }
    return {};
}

void VirtualECU::reset_counters() noexcept {
    tx_count_.store(0, std::memory_order_relaxed);
    rx_count_.store(0, std::memory_order_relaxed);
    for (auto& spec : periodic_) {
        spec.next_due_ms = 0;
        spec.sequence = 0;
    }
}

} // namespace canforge
