// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// VirtualECU: a SIMULATED electronic control unit. It exists purely inside
// the CANForge educational simulator — it never represents or controls any
// real vehicle component.
//
// A VirtualECU sits on one named bus and can
//   - transmit periodic messages (deterministic payload patterns, schedule
//     driven by the engine clock through tick()), and
//   - answer requests through responder rules (first matching rule wins).

#ifndef CANFORGE_VIRTUAL_ECU_HPP
#define CANFORGE_VIRTUAL_ECU_HPP

#include "canforge/can_frame.hpp"
#include "canforge/patterns.hpp"

#include <array>
#include <atomic>
#include <cstdint>
#include <string>
#include <vector>

namespace canforge {

/** Periodic transmission specification (SIMULATION ONLY). */
struct PeriodicMessageSpec {
    uint32_t can_id = 0;         // standard 11-bit id of the periodic frame
    uint8_t dlc = 0;             // 0..8
    uint32_t period_ms = 0;      // emission period in engine milliseconds
    std::string pattern;         // one of canforge::kPatternNames
    uint64_t next_due_ms = 0;    // scheduling state (engine clock)
    uint64_t sequence = 0;       // per-spec emission counter fed to patterns
};

/** Responder rule: request id -> canned response (SIMULATION ONLY). */
struct ResponderRule {
    uint32_t request_id = 0;     // standard 11-bit id that triggers the rule
    uint32_t response_id = 0;    // standard 11-bit id of the response frame
    uint8_t response_dlc = 0;    // 0..8
    std::array<uint8_t, 8> response_data{};
};

class VirtualECU {
public:
    VirtualECU(std::string name, std::string bus_name, uint32_t base_can_id) noexcept;

    const std::string& name() const noexcept { return name_; }
    const std::string& bus_name() const noexcept { return bus_name_; }
    uint32_t base_can_id() const noexcept { return base_can_id_; }

    std::uint64_t tx_count() const noexcept { return tx_count_.load(std::memory_order_relaxed); }
    std::uint64_t rx_count() const noexcept { return rx_count_.load(std::memory_order_relaxed); }

    const std::vector<PeriodicMessageSpec>& periodic_messages() const noexcept { return periodic_; }
    const std::vector<ResponderRule>& responders() const noexcept { return responders_; }

    /**
     * Adds a periodic transmission spec.
     * @param now_ms current engine time; the first emission is due at the
     *               first tick with tick_time >= now_ms.
     * Errors: CF_ERR_INVALID_ID (can_id > 0x7FF), CF_ERR_INVALID_DLC (dlc > 8),
     *         CF_ERR_INVALID_ARG (period 0, unknown pattern, empty name).
     */
    cf_status_t add_periodic(uint32_t can_id,
                             uint8_t dlc,
                             uint32_t period_ms,
                             const std::string& pattern,
                             uint64_t now_ms);

    /**
     * Adds a responder rule (first matching rule answers a request).
     * @param response_data 8 bytes; only the first response_dlc are used.
     * Errors: CF_ERR_INVALID_ID (ids > 0x7FF), CF_ERR_INVALID_DLC,
     *         CF_ERR_INVALID_ARG (null data with dlc > 0).
     */
    cf_status_t add_responder(uint32_t request_id,
                              uint32_t response_id,
                              uint8_t response_dlc,
                              const uint8_t* response_data);

    /**
     * Emits every periodic spec that is due at `now_ms` (at most one frame
     * per spec per tick — no catch-up bursts; the schedule advances past
     * now_ms so the phase is preserved). Pattern time is `uptime_s`.
     * Deterministic: frame timestamps are exactly now_ms * 1'000'000 ns.
     */
    std::vector<CanFrame> tick(uint64_t now_ms, double uptime_s);

    /**
     * Handles a frame received from the bus: increments rx_count and returns
     * the responder frame for the first rule whose request_id matches
     * (the response carries the triggering frame's timestamp and channel).
     */
    std::vector<CanFrame> on_receive(const CanFrame& frame);

    /** Resets counters and scheduling state; keeps specs and responders. */
    void reset_counters() noexcept;

private:
    std::string name_;
    std::string bus_name_;
    uint32_t base_can_id_ = 0;
    std::vector<PeriodicMessageSpec> periodic_;
    std::vector<ResponderRule> responders_;
    std::atomic<uint64_t> tx_count_{0};
    std::atomic<uint64_t> rx_count_{0};
};

} // namespace canforge

#endif // CANFORGE_VIRTUAL_ECU_HPP
