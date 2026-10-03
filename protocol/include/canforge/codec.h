/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 *
 * Frame serialization / deserialization for the CANForge wire format (CFW v1).
 *
 * Wire format (24 bytes, little-endian, fixed size):
 *
 *   offset  size  field
 *   ------  ----  -----
 *   0       3     magic "CFW"
 *   3       1     format version (0x01)
 *   4       4     CAN identifier (u32)
 *   8       1     frame flags (CANFORGE_FLAG_*)
 *   9       1     DLC (0..8)
 *   10      8     payload data (zero padded)
 *   18      2     channel (u16)
 *   20      1     direction (cf_direction_t)
 *   21      1     reserved (0)
 *   22      1     XOR checksum over bytes 0..21
 *   23      1     reserved (0)
 */
#ifndef CANFORGE_CODEC_H
#define CANFORGE_CODEC_H

#include "canforge/frame.h"

#ifdef __cplusplus
extern "C" {
#endif

/** Total encoded size of one frame. */
#define CANFORGE_WIRE_SIZE 24
/** Magic bytes as integers ('C','F','W'). */
#define CANFORGE_WIRE_MAGIC0 0x43u
#define CANFORGE_WIRE_MAGIC1 0x46u
#define CANFORGE_WIRE_MAGIC2 0x57u
/** Current wire format version. */
#define CANFORGE_WIRE_VERSION 0x01u

/**
 * Encodes `frame` into `out`.
 *
 * @param frame        frame to encode (validated first)
 * @param out          destination buffer
 * @param capacity     size of `out` in bytes (must be >= CANFORGE_WIRE_SIZE)
 * @param encoded_size optional output of the encoded length (may be NULL)
 * @return CF_OK or a negative cf_status_t error
 */
cf_status_t cf_encode_frame(const cf_frame_t *frame,
                            uint8_t *out,
                            size_t capacity,
                            size_t *encoded_size);

/**
 * Decodes a CFW record from `buffer`.
 *
 * @param buffer    input bytes
 * @param length    number of available bytes (must be >= CANFORGE_WIRE_SIZE)
 * @param out_frame decoded frame (payload zero padded)
 * @return CF_OK, CF_ERR_INVALID_ARG, CF_ERR_FORMAT, CF_ERR_UNSUPPORTED,
 *         CF_ERR_INVALID_ID or CF_ERR_INVALID_DLC
 */
cf_status_t cf_decode_frame(const uint8_t *buffer, size_t length, cf_frame_t *out_frame);

#ifdef __cplusplus
} /* extern "C" */
#endif

#endif /* CANFORGE_CODEC_H */
