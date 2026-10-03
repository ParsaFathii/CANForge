// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// Implementation of the C ABI (engine_c.h). The exported functions wrap the
// C++ Engine facade 1:1 so language bindings (Python ctypes) can drive the
// native SIMULATION engine.

#include "canforge/engine.hpp"
#include "canforge/engine_c.h"

#include <new>

struct cf_engine {
    canforge::Engine engine;
};

extern "C" {

const char *cf_engine_version(void) {
    return "1.0.0";
}

int32_t cf_engine_abi_version(void) {
    return CF_ENGINE_ABI_VERSION;
}

cf_engine *cf_engine_create(void) {
    try {
        return new cf_engine();
    } catch (...) {
        return nullptr; // allocation failure
    }
}

void cf_engine_destroy(cf_engine *e) {
    delete e;
}

int32_t cf_engine_add_bus(cf_engine *e, const char *name, uint32_t bitrate) {
    if (e == nullptr || name == nullptr) {
        return CF_ERR_INVALID_ARG;
    }
    return e->engine.add_bus(name, bitrate);
}

int32_t cf_engine_add_ecu(cf_engine *e, const char *bus_name, const char *ecu_name,
                          uint32_t base_can_id) {
    if (e == nullptr || bus_name == nullptr || ecu_name == nullptr) {
        return CF_ERR_INVALID_ARG;
    }
    return e->engine.add_ecu(bus_name, ecu_name, base_can_id);
}

int32_t cf_engine_ecu_add_periodic(cf_engine *e, const char *ecu_name, uint32_t can_id,
                                   uint8_t dlc, uint32_t period_ms, const char *pattern) {
    if (e == nullptr || ecu_name == nullptr || pattern == nullptr) {
        return CF_ERR_INVALID_ARG;
    }
    return e->engine.ecu_add_periodic(ecu_name, can_id, dlc, period_ms, pattern);
}

int32_t cf_engine_ecu_add_responder(cf_engine *e, const char *ecu_name, uint32_t request_id,
                                    uint32_t response_id, uint8_t response_dlc,
                                    const uint8_t *response_data) {
    if (e == nullptr || ecu_name == nullptr) {
        return CF_ERR_INVALID_ARG;
    }
    return e->engine.ecu_add_responder(ecu_name, request_id, response_id, response_dlc,
                                       response_data);
}

int32_t cf_engine_send_frame(cf_engine *e, const char *bus_name, uint32_t can_id, uint8_t dlc,
                             const uint8_t *data) {
    if (e == nullptr || bus_name == nullptr) {
        return CF_ERR_INVALID_ARG;
    }
    return e->engine.send_frame(bus_name, can_id, dlc, data, false, 0);
}

int32_t cf_engine_set_callback(cf_engine *e, cf_engine_frame_cb cb, void *user_data) {
    if (e == nullptr) {
        return CF_ERR_INVALID_ARG;
    }
    e->engine.set_frame_callback([cb, user_data](const canforge::CanFrame &frame,
                                                 const std::string &bus_name) {
        if (cb != nullptr) {
            // frame_ptr is a cf_frame_t*; both pointers are valid for the
            // duration of this synchronous call only.
            cb(user_data, static_cast<const void *>(&frame.raw()), bus_name.c_str());
        }
    });
    return CF_OK;
}

int32_t cf_engine_start(cf_engine *e, uint32_t tick_ms) {
    if (e == nullptr) {
        return CF_ERR_INVALID_ARG;
    }
    return e->engine.start(tick_ms);
}

int32_t cf_engine_stop(cf_engine *e) {
    if (e == nullptr) {
        return CF_ERR_INVALID_ARG;
    }
    return e->engine.stop();
}

int32_t cf_engine_step(cf_engine *e, uint64_t now_ms) {
    if (e == nullptr) {
        return CF_ERR_INVALID_ARG;
    }
    const uint64_t emitted = e->engine.step(now_ms);
    // the ABI is int32_t: clamp (unreachable in practice for one tick)
    if (emitted > static_cast<uint64_t>(2147483647)) {
        return 2147483647;
    }
    return static_cast<int32_t>(emitted);
}

int32_t cf_engine_stats_snapshot(const cf_engine *e, cf_engine_stats *out) {
    if (e == nullptr || out == nullptr) {
        return CF_ERR_INVALID_ARG;
    }
    const canforge::StatisticsSnapshot snapshot = e->engine.stats_snapshot();
    out->total_frames = snapshot.total_frames;
    out->error_frames = snapshot.error_frames;
    out->active_ecus = snapshot.active_ecu_count;
    out->frames_per_second = snapshot.frames_per_second;
    out->bytes_per_second = snapshot.bytes_per_second;
    out->bus_utilization_pct = snapshot.bus_utilization_pct;
    out->uptime_ms = snapshot.uptime_ms;
    return CF_OK;
}

int32_t cf_engine_reset(cf_engine *e) {
    if (e == nullptr) {
        return CF_ERR_INVALID_ARG;
    }
    return e->engine.reset();
}

} // extern "C"
