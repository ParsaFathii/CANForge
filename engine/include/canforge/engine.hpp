// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// Engine: the C++ facade that owns buses, virtual ECUs, the recorder and the
// statistics engine of the CANForge SIMULATION. Nothing in this class talks
// to real hardware — the whole object models an educational CAN laboratory.
//
// Clocking modes (mutually exclusive):
//   - deterministic: step(now_ms) advances the simulation manually; periodic
//     frames get timestamp_ns = now_ms * 1'000'000 exactly. Used by tests
//     and by the C ABI (cf_engine_step returns the emitted frame count).
//   - background: start(tick_ms) spawns a std::jthread that ticks on a
//     steady clock; stop() joins it.
//
// Frame callback: set_frame_callback() installs a sink that is invoked
// synchronously for EVERY frame transmitted on any bus, during tick()/send
// and while the engine lock is held. Keep callbacks fast and never call
// back into the Engine from one (the engine mutex is not recursive).
//
// All public methods are thread-safe (single coarse mutex).

#ifndef CANFORGE_ENGINE_HPP
#define CANFORGE_ENGINE_HPP

#include "canforge/can_bus.hpp"
#include "canforge/can_frame.hpp"
#include "canforge/can_recorder.hpp"
#include "canforge/statistics_engine.hpp"
#include "canforge/virtual_ecu.hpp"

#include <condition_variable>
#include <cstdint>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

namespace canforge {

/** Read-only bus description (for UI / API layers). */
struct BusInfo {
    std::string name;
    uint32_t bitrate = 0;
    uint16_t channel_index = 0;
    uint64_t frame_count = 0;
    std::size_t ecu_count = 0;
};

/** Read-only ECU description (for UI / API layers). */
struct EcuInfo {
    std::string name;
    std::string bus;
    uint32_t base_can_id = 0;
    uint64_t tx_count = 0;
    uint64_t rx_count = 0;
    std::vector<PeriodicMessageSpec> periodic;
};

class Engine {
public:
    using FrameCallback = std::function<void(const CanFrame&, const std::string& bus_name)>;

    Engine() = default;
    ~Engine();

    Engine(const Engine&) = delete;
    Engine& operator=(const Engine&) = delete;

    // ---- topology --------------------------------------------------------
    /** Adds a bus (unique name, bitrate in bit/s). Duplicate → CF_ERR_INVALID_ARG. */
    cf_status_t add_bus(const std::string& name, uint32_t bitrate);

    /** Attaches a new ECU to an existing bus. Unknown bus / duplicate ECU name → error. */
    cf_status_t add_ecu(const std::string& bus_name, const std::string& ecu_name, uint32_t base_can_id);

    /** Adds a periodic transmission spec to an ECU (see VirtualECU::add_periodic). */
    cf_status_t ecu_add_periodic(const std::string& ecu_name,
                                 uint32_t can_id,
                                 uint8_t dlc,
                                 uint32_t period_ms,
                                 const std::string& pattern);

    /** Adds a responder rule to an ECU (see VirtualECU::add_responder). */
    cf_status_t ecu_add_responder(const std::string& ecu_name,
                                  uint32_t request_id,
                                  uint32_t response_id,
                                  uint8_t response_dlc,
                                  const uint8_t* response_data);

    /** Injects a frame on a bus (validated by the C protocol layer first). */
    cf_status_t send_frame(const std::string& bus_name,
                           uint32_t can_id,
                           uint8_t dlc,
                           const uint8_t* data,
                           bool extended = false,
                           uint8_t flags = 0);

    // ---- frame callback --------------------------------------------------
    /** Installs (or replaces / clears with nullptr) the per-frame sink. */
    void set_frame_callback(FrameCallback callback) noexcept;

    // ---- clocking --------------------------------------------------------
    /** Starts the background tick thread. Already running / tick 0 → error. */
    cf_status_t start(uint32_t tick_ms);

    /** Stops and joins the background thread. Idempotent. */
    cf_status_t stop() noexcept;

    /**
     * Deterministic manual tick. Returns the number of frames emitted
     * (periodic frames + responder cascades). Returns 0 while the
     * background thread is running. now_ms is clamped to be monotonic.
     */
    uint64_t step(uint64_t now_ms);

    bool is_running() const noexcept;

    /** Current engine uptime in ms (background clock or last step time). */
    uint64_t uptime_ms() const;

    // ---- results ---------------------------------------------------------
    StatisticsSnapshot stats_snapshot() const;

    /** Clears statistics, recorder, counters and the clock; keeps topology. */
    cf_status_t reset();

    std::vector<BusInfo> buses() const;
    std::vector<EcuInfo> ecus() const;

    std::shared_ptr<CanBus> find_bus(const std::string& name) const;
    std::shared_ptr<VirtualECU> find_ecu(const std::string& name) const;

    // ---- recorder access (locked snapshots / exports) --------------------
    std::size_t recorded_count() const;
    std::vector<CanRecorder::Entry> recorded_frames() const;
    std::string recorder_to_json() const;
    std::string recorder_to_csv() const;
    std::string recorder_to_txt() const;

private:
    uint64_t do_tick_locked(uint64_t now_ms);
    void on_bus_frame_hook(const CanFrame& frame, const CanBus& bus);
    uint64_t current_uptime_ms_locked() const;
    void run_loop(std::stop_token token, uint32_t tick_ms);

    mutable std::mutex mutex_;
    std::condition_variable_any tick_cv_;
    std::map<std::string, std::shared_ptr<CanBus>> buses_;
    std::map<std::string, std::shared_ptr<VirtualECU>> ecus_;
    CanRecorder recorder_;
    StatisticsEngine stats_;
    FrameCallback frame_callback_;
    uint64_t uptime_ms_ = 0;
    bool thread_running_ = false;
    uint64_t start_base_ms_ = 0;
    std::chrono::steady_clock::time_point start_epoch_{};
    std::jthread worker_;
};

} // namespace canforge

#endif // CANFORGE_ENGINE_HPP
