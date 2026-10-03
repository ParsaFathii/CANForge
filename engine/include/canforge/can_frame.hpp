// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// CanFrame: a thin C++ value type around cf_frame_t from the portable C
// protocol layer (protocol/include/canforge/frame.h). The class adds
// formatting helpers (hex_id / hex_data), validation, CFW v1 serialization
// and wire-bit estimation, all delegated to the C library.
//
// SIMULATION NOTICE: frames produced by CANForge describe a synthetic,
// educational vehicle model and are never sent to real vehicle hardware.

#ifndef CANFORGE_CAN_FRAME_HPP
#define CANFORGE_CAN_FRAME_HPP

#include "canforge/codec.h"
#include "canforge/frame.h"

#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <type_traits>

namespace canforge {

class CanFrame {
public:
    /** Zero-initialized frame (id 0, dlc 0, all flags clear). */
    CanFrame() noexcept = default;

    /**
     * Builds a frame via cf_frame_init (payload zero padded beyond dlc).
     * Arguments are NOT validated here; call validate() or is_valid().
     */
    CanFrame(uint32_t id,
             uint8_t dlc,
             const uint8_t* data,
             uint64_t timestamp_ns,
             uint16_t channel,
             uint8_t direction,
             uint8_t flags) noexcept
        : raw_{} {
        cf_frame_init(&raw_, id, dlc, data, timestamp_ns, channel, direction, flags);
    }

    /** Wraps an existing C frame (copies it). */
    explicit CanFrame(const cf_frame_t& raw) noexcept : raw_(raw) {}

    /** Runs all frame invariants through the C protocol layer. */
    cf_status_t validate() const noexcept { return cf_frame_validate(&raw_); }

    /** Convenience wrapper around validate(). */
    bool is_valid() const noexcept { return validate() == CF_OK; }

    /**
     * Identifier as "0x" prefixed uppercase hex.
     * Standard frames are zero padded to 3 digits ("0x100"),
     * extended frames to 8 digits ("0x0001ABCD").
     */
    std::string hex_id() const;

    /**
     * Payload as space separated uppercase hex, one byte per DLC byte
     * ("10 27 00 ..."). Empty string when dlc == 0.
     */
    std::string hex_data() const;

    /** Approximate bits occupied on the wire (delegates to cf_frame_wire_bits). */
    uint32_t wire_bits() const noexcept { return cf_frame_wire_bits(&raw_); }

    /** Timestamp in (fractional) seconds. */
    double timestamp_seconds() const noexcept {
        return static_cast<double>(raw_.timestamp_ns) / 1e9;
    }

    /** Serializes into the 24-byte CFW v1 wire format. */
    cf_status_t encode(std::array<uint8_t, CANFORGE_WIRE_SIZE>& out) const noexcept {
        size_t encoded = 0;
        return cf_encode_frame(&raw_, out.data(), out.size(), &encoded);
    }

    /** Decodes a CFW v1 record; returns CF_OK or a negative error. */
    static cf_status_t decode(const uint8_t* buffer, std::size_t length, CanFrame& out) noexcept {
        return cf_decode_frame(buffer, length, &out.raw_);
    }

    // ---- observers -------------------------------------------------------
    uint32_t id() const noexcept { return raw_.id; }
    uint8_t dlc() const noexcept { return raw_.dlc; }
    const uint8_t* data() const noexcept { return raw_.data; }
    uint8_t data_at(std::size_t index) const noexcept { return raw_.data[index]; }
    uint64_t timestamp_ns() const noexcept { return raw_.timestamp_ns; }
    uint16_t channel() const noexcept { return raw_.channel; }
    uint8_t direction() const noexcept { return raw_.direction; }
    uint8_t flags() const noexcept { return raw_.flags; }
    bool is_extended() const noexcept { return (raw_.flags & CANFORGE_FLAG_EXT) != 0; }
    bool is_rtr() const noexcept { return (raw_.flags & CANFORGE_FLAG_RTR) != 0; }
    bool is_error() const noexcept { return (raw_.flags & CANFORGE_FLAG_ERR) != 0; }

    /** Read-only access to the wrapped C frame. */
    const cf_frame_t& raw() const noexcept { return raw_; }

    // ---- minimal mutators (used by the engine when stamping frames) ------
    void set_channel(uint16_t channel) noexcept { raw_.channel = channel; }
    void set_timestamp_ns(uint64_t ts) noexcept { raw_.timestamp_ns = ts; }

    /** Mutable access to the wrapped C frame (use sparingly). */
    cf_frame_t& raw() noexcept { return raw_; }

private:
    cf_frame_t raw_{};
};

// CanFrame is a transparent wrapper: exactly one cf_frame_t, standard layout,
// so `&frame` can be reinterpret as `cf_frame_t*` for the C ABI callback.
static_assert(sizeof(CanFrame) == sizeof(cf_frame_t), "CanFrame must wrap cf_frame_t exactly");
static_assert(std::is_standard_layout_v<CanFrame>, "CanFrame must be standard layout");

} // namespace canforge

#endif // CANFORGE_CAN_FRAME_HPP
