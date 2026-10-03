/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 *
 * Core CAN frame representation shared across the CANForge stack.
 * This header is portable C11 and has no dependencies beyond the C standard library.
 */
#ifndef CANFORGE_FRAME_H
#define CANFORGE_FRAME_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/** Maximum data length code for classic CAN frames. */
#define CANFORGE_MAX_DLC 8
/** Maximum payload size in bytes (classic CAN). */
#define CANFORGE_MAX_DATA CANFORGE_MAX_DLC
/** Highest standard (11-bit) CAN identifier. */
#define CANFORGE_STD_ID_MAX 0x7FFu
/** Highest extended (29-bit) CAN identifier. */
#define CANFORGE_EXT_ID_MAX 0x1FFFFFFFu

/** Frame flags (bitmask). */
#define CANFORGE_FLAG_RTR 0x01u /* remote transmission request */
#define CANFORGE_FLAG_EXT 0x02u /* extended (29-bit) identifier */
#define CANFORGE_FLAG_ERR 0x04u /* error frame */
#define CANFORGE_FLAG_KNOWN_MASK (CANFORGE_FLAG_RTR | CANFORGE_FLAG_EXT | CANFORGE_FLAG_ERR)

/** Frame direction. */
typedef enum cf_direction {
    CF_DIR_RX = 0, /* received */
    CF_DIR_TX = 1  /* transmitted */
} cf_direction_t;

/** Library status codes. Zero means success, negative values are errors. */
typedef enum cf_status {
    CF_OK = 0,
    CF_ERR_INVALID_ID = -1,   /* identifier out of range for its width */
    CF_ERR_INVALID_DLC = -2,  /* data length code out of range */
    CF_ERR_INVALID_ARG = -3,  /* NULL pointer or semantically wrong argument */
    CF_ERR_OVERFLOW = -4,     /* buffer/capacity exhausted */
    CF_ERR_FORMAT = -5,       /* malformed wire data */
    CF_ERR_UNSUPPORTED = -6,  /* unsupported version or operation */
    CF_ERR_NOMEM = -7         /* allocation failure */
} cf_status_t;

/**
 * A single CAN frame.
 *
 * `data` always has CANFORGE_MAX_DATA bytes of storage; bytes beyond `dlc`
 * are zero-padded by the helpers in this library.
 */
typedef struct cf_frame {
    uint32_t id;                        /* 11-bit or 29-bit identifier */
    uint8_t dlc;                        /* 0..CANFORGE_MAX_DLC */
    uint8_t data[CANFORGE_MAX_DATA];    /* payload, zero padded */
    uint64_t timestamp_ns;              /* timestamp in nanoseconds */
    uint16_t channel;                   /* virtual channel / bus index */
    uint8_t direction;                  /* cf_direction_t */
    uint8_t flags;                      /* CANFORGE_FLAG_* bitmask */
} cf_frame_t;

/** Human readable string for a status code. Never returns NULL. */
const char *cf_status_string(cf_status_t status);

/** Returns true when `id` fits the addressed identifier width. */
bool cf_id_is_valid(uint32_t id, bool extended);

/** Validates all invariants of a frame. Returns CF_OK or a negative error. */
cf_status_t cf_frame_validate(const cf_frame_t *frame);

/** Convenience initializer. Zero-pads payload beyond `dlc`. NULL-safe. */
void cf_frame_init(cf_frame_t *frame,
                   uint32_t id,
                   uint8_t dlc,
                   const uint8_t *data,
                   uint64_t timestamp_ns,
                   uint16_t channel,
                   uint8_t direction,
                   uint8_t flags);

/**
 * Approximate number of bits a frame occupies on the wire, excluding bit
 * stuffing. Standard frame: 47 + 8*dlc bits; extended frame: 67 + 8*dlc bits.
 * Used for bus utilization estimates.
 */
uint32_t cf_frame_wire_bits(const cf_frame_t *frame);

#ifdef __cplusplus
} /* extern "C" */
#endif

#endif /* CANFORGE_FRAME_H */
