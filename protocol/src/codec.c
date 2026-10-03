/* CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0 */
#include "canforge/codec.h"

static void cf_put_u16le(uint8_t *p, uint16_t v)
{
    p[0] = (uint8_t)(v & 0xFFu);
    p[1] = (uint8_t)((v >> 8) & 0xFFu);
}

static void cf_put_u32le(uint8_t *p, uint32_t v)
{
    p[0] = (uint8_t)(v & 0xFFu);
    p[1] = (uint8_t)((v >> 8) & 0xFFu);
    p[2] = (uint8_t)((v >> 16) & 0xFFu);
    p[3] = (uint8_t)((v >> 24) & 0xFFu);
}

static uint32_t cf_get_u32le(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static uint16_t cf_get_u16le(const uint8_t *p)
{
    return (uint16_t)((uint16_t)p[0] | ((uint16_t)p[1] << 8));
}

static uint8_t cf_xor_checksum(const uint8_t *p, size_t n)
{
    uint8_t x = 0u;
    for (size_t i = 0; i < n; ++i) {
        x = (uint8_t)(x ^ p[i]);
    }
    return x;
}

cf_status_t cf_encode_frame(const cf_frame_t *frame,
                            uint8_t *out,
                            size_t capacity,
                            size_t *encoded_size)
{
    if (frame == NULL || out == NULL) {
        return CF_ERR_INVALID_ARG;
    }
    cf_status_t st = cf_frame_validate(frame);
    if (st != CF_OK) {
        return st;
    }
    if (capacity < CANFORGE_WIRE_SIZE) {
        return CF_ERR_OVERFLOW;
    }

    out[0] = (uint8_t)CANFORGE_WIRE_MAGIC0;
    out[1] = (uint8_t)CANFORGE_WIRE_MAGIC1;
    out[2] = (uint8_t)CANFORGE_WIRE_MAGIC2;
    out[3] = (uint8_t)CANFORGE_WIRE_VERSION;
    cf_put_u32le(&out[4], frame->id);
    out[8] = frame->flags;
    out[9] = frame->dlc;
    for (size_t i = 0; i < CANFORGE_MAX_DATA; ++i) {
        out[10 + i] = (i < frame->dlc) ? frame->data[i] : 0u;
    }
    cf_put_u16le(&out[18], frame->channel);
    out[20] = frame->direction;
    out[21] = 0u; /* reserved */
    out[22] = cf_xor_checksum(out, 22u);
    out[23] = 0u; /* reserved */

    if (encoded_size != NULL) {
        *encoded_size = CANFORGE_WIRE_SIZE;
    }
    return CF_OK;
}

cf_status_t cf_decode_frame(const uint8_t *buffer, size_t length, cf_frame_t *out_frame)
{
    if (buffer == NULL || out_frame == NULL) {
        return CF_ERR_INVALID_ARG;
    }
    if (length < CANFORGE_WIRE_SIZE) {
        return CF_ERR_INVALID_ARG;
    }
    if (buffer[0] != (uint8_t)CANFORGE_WIRE_MAGIC0 || buffer[1] != (uint8_t)CANFORGE_WIRE_MAGIC1 ||
        buffer[2] != (uint8_t)CANFORGE_WIRE_MAGIC2) {
        return CF_ERR_FORMAT;
    }
    if (buffer[3] != (uint8_t)CANFORGE_WIRE_VERSION) {
        return CF_ERR_UNSUPPORTED;
    }
    if (cf_xor_checksum(buffer, 22u) != buffer[22]) {
        return CF_ERR_FORMAT;
    }

    cf_frame_t tmp;
    tmp.id = cf_get_u32le(&buffer[4]);
    tmp.flags = buffer[8];
    tmp.dlc = buffer[9];
    if (tmp.dlc > CANFORGE_MAX_DLC) {
        return CF_ERR_INVALID_DLC;
    }
    for (size_t i = 0; i < CANFORGE_MAX_DATA; ++i) {
        tmp.data[i] = (i < tmp.dlc) ? buffer[10 + i] : 0u;
    }
    tmp.channel = cf_get_u16le(&buffer[18]);
    tmp.direction = buffer[20];
    tmp.timestamp_ns = 0u; /* timestamps are transport metadata, not wire data */

    cf_status_t st = cf_frame_validate(&tmp);
    if (st != CF_OK) {
        return st;
    }
    *out_frame = tmp;
    return CF_OK;
}
