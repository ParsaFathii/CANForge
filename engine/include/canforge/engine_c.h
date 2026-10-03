/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 *
 * C ABI of the native CANForge simulation engine (libcanforge_engine.so).
 *
 * This library drives a SYNTHETIC, educational CAN bus model. It must never
 * be used to interface with real vehicle hardware.
 *
 * Conventions:
 *   - every function returns 0 (CF_OK) on success or a negative cf_status_t
 *     code from the protocol layer (canforge/frame.h) on error
 *     (duplicate names → CF_ERR_INVALID_ARG)
 *   - cf_engine_step returns the number of frames emitted by the tick
 *     (non-negative) or a negative status code
 *   - the frame callback receives `frame_ptr` as a `const cf_frame_t*` and a
 *     NUL-terminated `bus_name`; both stay valid only for the duration of
 *     the call, so callbacks must copy what they need. The callback runs
 *     synchronously on the engine thread while the engine lock is held —
 *     keep it fast and never call back into the engine from it.
 */

#ifndef CANFORGE_ENGINE_C_H
#define CANFORGE_ENGINE_C_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define CF_ENGINE_ABI_VERSION 1

typedef struct cf_engine cf_engine; /* opaque */

typedef void (*cf_engine_frame_cb)(void *user_data,
                                   const void *frame_ptr /* cf_frame_t* */,
                                   const char *bus_name);

typedef struct cf_engine_stats {
    uint64_t total_frames;
    uint64_t error_frames;
    uint32_t active_ecus;
    double frames_per_second;
    double bytes_per_second;
    double bus_utilization_pct;
    uint64_t uptime_ms;
} cf_engine_stats;

const char *cf_engine_version(void);        /* "1.0.0" */
int32_t     cf_engine_abi_version(void);    /* 1 */
cf_engine  *cf_engine_create(void);         /* NULL on failure */
void        cf_engine_destroy(cf_engine *e);
int32_t     cf_engine_add_bus(cf_engine *e, const char *name, uint32_t bitrate);
int32_t     cf_engine_add_ecu(cf_engine *e, const char *bus_name, const char *ecu_name, uint32_t base_can_id);
int32_t     cf_engine_ecu_add_periodic(cf_engine *e, const char *ecu_name, uint32_t can_id, uint8_t dlc, uint32_t period_ms, const char *pattern);
int32_t     cf_engine_ecu_add_responder(cf_engine *e, const char *ecu_name, uint32_t request_id, uint32_t response_id, uint8_t response_dlc, const uint8_t *response_data /*8 bytes*/);
int32_t     cf_engine_send_frame(cf_engine *e, const char *bus_name, uint32_t can_id, uint8_t dlc, const uint8_t *data /*8 bytes*/);
int32_t     cf_engine_set_callback(cf_engine *e, cf_engine_frame_cb cb, void *user_data);
int32_t     cf_engine_start(cf_engine *e, uint32_t tick_ms);   /* background thread */
int32_t     cf_engine_stop(cf_engine *e);
int32_t     cf_engine_step(cf_engine *e, uint64_t now_ms);     /* deterministic manual tick, returns emitted frame count (tests) */
int32_t     cf_engine_stats_snapshot(const cf_engine *e, cf_engine_stats *out);
int32_t     cf_engine_reset(cf_engine *e);
/* all return 0 = ok, negative cf_status_t on error; duplicate names → CF_ERR_INVALID_ARG */

#ifdef __cplusplus
} /* extern "C" */
#endif

#endif /* CANFORGE_ENGINE_C_H */
