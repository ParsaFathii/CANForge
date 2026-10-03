/* CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0 */
#include "canforge/frame.h"

const char *cf_status_string(cf_status_t status)
{
    switch (status) {
    case CF_OK:
        return "ok";
    case CF_ERR_INVALID_ID:
        return "invalid CAN identifier";
    case CF_ERR_INVALID_DLC:
        return "invalid DLC";
    case CF_ERR_INVALID_ARG:
        return "invalid argument";
    case CF_ERR_OVERFLOW:
        return "buffer overflow";
    case CF_ERR_FORMAT:
        return "format error";
    case CF_ERR_UNSUPPORTED:
        return "unsupported operation";
    case CF_ERR_NOMEM:
        return "out of memory";
    }
    return "unknown status";
}

bool cf_id_is_valid(uint32_t id, bool extended)
{
    if (extended) {
        return id <= CANFORGE_EXT_ID_MAX;
    }
    return id <= CANFORGE_STD_ID_MAX;
}

cf_status_t cf_frame_validate(const cf_frame_t *frame)
{
    if (frame == NULL) {
        return CF_ERR_INVALID_ARG;
    }
    bool extended = (frame->flags & CANFORGE_FLAG_EXT) != 0u;
    if (!cf_id_is_valid(frame->id, extended)) {
        return CF_ERR_INVALID_ID;
    }
    if (frame->dlc > CANFORGE_MAX_DLC) {
        return CF_ERR_INVALID_DLC;
    }
    if (frame->direction != (uint8_t)CF_DIR_RX && frame->direction != (uint8_t)CF_DIR_TX) {
        return CF_ERR_INVALID_ARG;
    }
    if ((frame->flags & ~((uint32_t)CANFORGE_FLAG_KNOWN_MASK)) != 0u) {
        return CF_ERR_INVALID_ARG;
    }
    return CF_OK;
}

void cf_frame_init(cf_frame_t *frame,
                   uint32_t id,
                   uint8_t dlc,
                   const uint8_t *data,
                   uint64_t timestamp_ns,
                   uint16_t channel,
                   uint8_t direction,
                   uint8_t flags)
{
    if (frame == NULL) {
        return;
    }
    frame->id = id;
    frame->dlc = dlc;
    frame->timestamp_ns = timestamp_ns;
    frame->channel = channel;
    frame->direction = direction;
    frame->flags = flags;
    for (size_t i = 0; i < CANFORGE_MAX_DATA; ++i) {
        frame->data[i] = (data != NULL && i < dlc) ? data[i] : 0u;
    }
}

uint32_t cf_frame_wire_bits(const cf_frame_t *frame)
{
    if (frame == NULL) {
        return 0u;
    }
    uint32_t payload_bytes = (frame->dlc > CANFORGE_MAX_DLC) ? (uint32_t)CANFORGE_MAX_DLC
                                                             : (uint32_t)frame->dlc;
    bool extended = (frame->flags & CANFORGE_FLAG_EXT) != 0u;
    /* Standard: 1(SOF)+11(ID)+1(RTR)+1(IDE)+1(r0)+4(DLC)+15(CRC)+1(CRC delim)
     *           +2(ACK)+7(EOF)+3(IFS) = 47 bits before payload.
     * Extended adds SRR(1)+IDE(1)+18(ID) = 67 bits. Bit stuffing excluded. */
    return (extended ? 67u : 47u) + payload_bytes * 8u;
}
