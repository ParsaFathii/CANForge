// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// Implementation of the Engine facade (see engine.hpp). The engine drives a
// purely SYNTHETIC CAN model for education — no real vehicle is involved.

#include "canforge/engine.hpp"

#include <algorithm>
#include <chrono>
#include <stdexcept>
#include <utility>

namespace canforge {

Engine::~Engine() {
    stop();
}

// ---- topology ------------------------------------------------------------

cf_status_t Engine::add_bus(const std::string& name, uint32_t bitrate) {
    if (name.empty() || bitrate == 0) {
        return CF_ERR_INVALID_ARG;
    }
    std::lock_guard<std::mutex> lock(mutex_);
    if (buses_.count(name) != 0) {
        return CF_ERR_INVALID_ARG; // duplicate bus name
    }
    const auto index = static_cast<uint16_t>(buses_.size());
    auto bus = std::make_shared<CanBus>(name, bitrate, index);
    bus->set_frame_hook([this](const CanFrame& frame, const CanBus& source) {
        on_bus_frame_hook(frame, source);
    });
    buses_.emplace(name, std::move(bus));
    return CF_OK;
}

cf_status_t Engine::add_ecu(const std::string& bus_name, const std::string& ecu_name,
                            uint32_t base_can_id) {
    if (ecu_name.empty()) {
        return CF_ERR_INVALID_ARG;
    }
    if (!cf_id_is_valid(base_can_id, false)) {
        return CF_ERR_INVALID_ID;
    }
    std::lock_guard<std::mutex> lock(mutex_);
    const auto bus_it = buses_.find(bus_name);
    if (bus_it == buses_.end()) {
        return CF_ERR_INVALID_ARG; // unknown bus
    }
    if (ecus_.count(ecu_name) != 0) {
        return CF_ERR_INVALID_ARG; // duplicate ECU name (engine-wide unique)
    }
    auto ecu = std::make_shared<VirtualECU>(ecu_name, bus_name, base_can_id);
    bus_it->second->attach_ecu(ecu); // throws only on duplicates, checked above
    ecus_.emplace(ecu_name, std::move(ecu));
    stats_.set_active_ecu_count(static_cast<uint32_t>(ecus_.size()));
    return CF_OK;
}

cf_status_t Engine::ecu_add_periodic(const std::string& ecu_name, uint32_t can_id, uint8_t dlc,
                                     uint32_t period_ms, const std::string& pattern) {
    std::lock_guard<std::mutex> lock(mutex_);
    const auto it = ecus_.find(ecu_name);
    if (it == ecus_.end()) {
        return CF_ERR_INVALID_ARG; // unknown ECU
    }
    return it->second->add_periodic(can_id, dlc, period_ms, pattern, uptime_ms_);
}

cf_status_t Engine::ecu_add_responder(const std::string& ecu_name, uint32_t request_id,
                                      uint32_t response_id, uint8_t response_dlc,
                                      const uint8_t* response_data) {
    std::lock_guard<std::mutex> lock(mutex_);
    const auto it = ecus_.find(ecu_name);
    if (it == ecus_.end()) {
        return CF_ERR_INVALID_ARG; // unknown ECU
    }
    return it->second->add_responder(request_id, response_id, response_dlc, response_data);
}

cf_status_t Engine::send_frame(const std::string& bus_name, uint32_t can_id, uint8_t dlc,
                               const uint8_t* data, bool extended, uint8_t flags) {
    std::lock_guard<std::mutex> lock(mutex_);
    const auto bus_it = buses_.find(bus_name);
    if (bus_it == buses_.end()) {
        return CF_ERR_INVALID_ARG; // unknown bus
    }
    if (dlc > 0 && data == nullptr) {
        return CF_ERR_INVALID_ARG; // payload required for dlc > 0
    }

    const uint64_t now_ns = current_uptime_ms_locked() * 1000000ull;
    const uint8_t effective_flags = static_cast<uint8_t>(flags | (extended ? CANFORGE_FLAG_EXT : 0u));
    CanFrame frame(can_id, dlc, data, now_ns, bus_it->second->channel_index(),
                   static_cast<uint8_t>(CF_DIR_TX), effective_flags);

    const cf_status_t valid = frame.validate();
    if (valid != CF_OK) {
        stats_.on_error(); // rejected frames count as error frames
        return valid;
    }

    bus_it->second->transmit(frame, std::string()); // externally injected: every ECU receives it
    return CF_OK;
}

// ---- frame callback ------------------------------------------------------

void Engine::set_frame_callback(FrameCallback callback) noexcept {
    std::lock_guard<std::mutex> lock(mutex_);
    frame_callback_ = std::move(callback);
}

// ---- clocking ------------------------------------------------------------

cf_status_t Engine::start(uint32_t tick_ms) {
    if (tick_ms == 0) {
        return CF_ERR_INVALID_ARG;
    }
    std::lock_guard<std::mutex> lock(mutex_);
    if (thread_running_) {
        return CF_ERR_INVALID_ARG; // already running
    }
    start_base_ms_ = uptime_ms_;
    start_epoch_ = std::chrono::steady_clock::now();
    thread_running_ = true;
    worker_ = std::jthread([this, tick_ms](std::stop_token token) {
        run_loop(std::move(token), tick_ms);
    });
    return CF_OK;
}

cf_status_t Engine::stop() noexcept {
    std::jthread worker_to_join;
    {
        std::lock_guard<std::mutex> lock(mutex_);
        if (!thread_running_ && !worker_.joinable()) {
            return CF_OK; // idempotent
        }
        thread_running_ = false;
    }
    worker_.request_stop();
    tick_cv_.notify_all();
    if (worker_.joinable()) {
        worker_.join();
    }
    return CF_OK;
}

uint64_t Engine::step(uint64_t now_ms) {
    std::lock_guard<std::mutex> lock(mutex_);
    if (thread_running_) {
        return 0; // background clock owns the simulation
    }
    return do_tick_locked(now_ms);
}

bool Engine::is_running() const noexcept {
    std::lock_guard<std::mutex> lock(mutex_);
    return thread_running_;
}

uint64_t Engine::uptime_ms() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return current_uptime_ms_locked();
}

// ---- results -------------------------------------------------------------

StatisticsSnapshot Engine::stats_snapshot() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return stats_.snapshot(current_uptime_ms_locked());
}

cf_status_t Engine::reset() {
    stop();
    std::lock_guard<std::mutex> lock(mutex_);
    uptime_ms_ = 0;
    start_base_ms_ = 0;
    thread_running_ = false;
    stats_.reset();
    stats_.set_active_ecu_count(static_cast<uint32_t>(ecus_.size()));
    recorder_.clear();
    for (auto& [name, bus] : buses_) {
        bus->reset_frame_count();
    }
    for (auto& [name, ecu] : ecus_) {
        ecu->reset_counters();
    }
    return CF_OK;
}

std::vector<BusInfo> Engine::buses() const {
    std::lock_guard<std::mutex> lock(mutex_);
    std::vector<BusInfo> out;
    out.reserve(buses_.size());
    for (const auto& [name, bus] : buses_) {
        BusInfo info;
        info.name = bus->name();
        info.bitrate = bus->bitrate();
        info.channel_index = bus->channel_index();
        info.frame_count = bus->frame_count();
        info.ecu_count = bus->ecus().size();
        out.push_back(std::move(info));
    }
    return out;
}

std::vector<EcuInfo> Engine::ecus() const {
    std::lock_guard<std::mutex> lock(mutex_);
    std::vector<EcuInfo> out;
    out.reserve(ecus_.size());
    for (const auto& [name, ecu] : ecus_) {
        EcuInfo info;
        info.name = ecu->name();
        info.bus = ecu->bus_name();
        info.base_can_id = ecu->base_can_id();
        info.tx_count = ecu->tx_count();
        info.rx_count = ecu->rx_count();
        info.periodic = ecu->periodic_messages();
        out.push_back(std::move(info));
    }
    return out;
}

std::shared_ptr<CanBus> Engine::find_bus(const std::string& name) const {
    std::lock_guard<std::mutex> lock(mutex_);
    const auto it = buses_.find(name);
    return it == buses_.end() ? nullptr : it->second;
}

std::shared_ptr<VirtualECU> Engine::find_ecu(const std::string& name) const {
    std::lock_guard<std::mutex> lock(mutex_);
    const auto it = ecus_.find(name);
    return it == ecus_.end() ? nullptr : it->second;
}

// ---- recorder access -----------------------------------------------------

std::size_t Engine::recorded_count() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return recorder_.size();
}

std::vector<CanRecorder::Entry> Engine::recorded_frames() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return recorder_.snapshot();
}

std::string Engine::recorder_to_json() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return recorder_.to_json();
}

std::string Engine::recorder_to_csv() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return recorder_.to_csv();
}

std::string Engine::recorder_to_txt() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return recorder_.to_txt();
}

// ---- internals -----------------------------------------------------------

void Engine::on_bus_frame_hook(const CanFrame& frame, const CanBus& bus) {
    // Called with the engine mutex held (every transmit path locks first).
    recorder_.record(frame, bus.name());
    stats_.on_frame(frame, bus.bitrate());
    if (frame_callback_) {
        frame_callback_(frame, bus.name());
    }
}

uint64_t Engine::current_uptime_ms_locked() const {
    if (thread_running_) {
        const auto elapsed =
            std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - start_epoch_);
        return start_base_ms_ + static_cast<uint64_t>(elapsed.count());
    }
    return uptime_ms_;
}

uint64_t Engine::do_tick_locked(uint64_t now_ms) {
    const uint64_t effective_now = std::max<uint64_t>(now_ms, uptime_ms_); // monotonic clamp
    const double uptime_s = static_cast<double>(effective_now) / 1000.0;

    uint64_t emitted = 0;
    for (auto& [name, bus] : buses_) {
        const uint16_t channel = bus->channel_index();
        for (const auto& ecu : bus->ecus()) {
            auto frames = ecu->tick(effective_now, uptime_s);
            for (auto& frame : frames) {
                frame.set_channel(channel);
                emitted += bus->transmit(frame, ecu->name());
            }
        }
    }
    uptime_ms_ = effective_now;
    stats_.update_history(effective_now);
    return emitted;
}

void Engine::run_loop(std::stop_token token, uint32_t tick_ms) {
    const auto period = std::chrono::milliseconds(tick_ms);
    while (!token.stop_requested()) {
        {
            std::lock_guard<std::mutex> lock(mutex_);
            if (token.stop_requested()) {
                break;
            }
            do_tick_locked(current_uptime_ms_locked());
        }
        // Interruptible sleep until the next tick boundary.
        std::unique_lock<std::mutex> lock(mutex_);
        tick_cv_.wait_for(lock, token, period, [&token] { return token.stop_requested(); });
    }
}

} // namespace canforge
