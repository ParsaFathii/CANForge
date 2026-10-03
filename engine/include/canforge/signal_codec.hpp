// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// DBC-style signal codec for simulated CAN payloads (educational signal
// database, mirroring examples/dbc/canforge_demo_dbc.json).
//
// Bit numbering (identical to the shared worklog contract):
//   intel (little-endian): message bit i lives in byte i/8 at bit position
//     i%8 (bit 0 = LSB of the byte). start_bit is the signal's LSB; the
//     signal occupies the contiguous bits start_bit .. start_bit+bit_length-1
//     and may span byte boundaries.
//   motorola (big-endian): standard DBC numbering where bit number n maps to
//     byte n/8 at bit position n%8 counting from the LSB (so bit 7 is the MSB
//     of byte 0, bit 8 the LSB of byte 1, bit 15 the MSB of byte 1, ...).
//     start_bit is the signal's MSB; the signal descends within a byte and
//     jumps +15 when it crosses a byte boundary. Example: start_bit 7 with
//     bit_length 16 covers byte 0 MSB..LSB then byte 1 MSB..LSB, i.e. the
//     classic big-endian u16 over bytes 0-1 (payload AB CD -> raw 0xABCD).
//
// physical = raw * scale + offset; signed signals are sign-extended from
// bit_length; in_range means minimum <= physical <= maximum (true when a
// bound is absent).
//
// SIMULATION ONLY: definitions describe a synthetic demo vehicle.

#ifndef CANFORGE_SIGNAL_CODEC_HPP
#define CANFORGE_SIGNAL_CODEC_HPP

#include "canforge/can_frame.hpp"

#include <array>
#include <cstdint>
#include <optional>
#include <stdexcept>
#include <string>
#include <vector>

namespace canforge {

/** DBC-like signal definition. */
struct SignalDefinition {
    std::string name;
    uint32_t start_bit = 0;
    uint32_t bit_length = 0;             // 1..64
    std::string byte_order;              // "intel" | "motorola"
    bool is_signed = false;
    double scale = 1.0;                  // must be finite and non-zero
    double offset = 0.0;                 // must be finite
    std::optional<double> minimum;
    std::optional<double> maximum;
    std::string unit;
};

/** Result of decoding one signal from a frame. */
struct DecodedSignal {
    std::string name;
    uint64_t raw_value = 0;              // raw bit pattern (unsigned, not sign-extended)
    double physical_value = 0.0;         // raw * scale + offset (sign-extended)
    std::string unit;
    bool in_range = true;
};

/**
 * Throws std::invalid_argument when a definition is malformed:
 * empty name, bit_length 0 or > 64, unknown byte_order, non-finite or zero
 * scale, non-finite offset, out-of-bounds bit positions (intel: start +
 * length > 64 bits; motorola: any visited bit beyond byte 7).
 */
void validate_signal_definition(const SignalDefinition& def);

/** Validates every definition and additionally rejects duplicate names. */
void validate_signal_definitions(const std::vector<SignalDefinition>& defs);

class SignalDecoder {
public:
    /** Decodes all signals of one message from a frame (validates defs). */
    static std::vector<DecodedSignal> decode(const CanFrame& frame,
                                             const std::vector<SignalDefinition>& defs);

    /** Decodes a single signal (validates the definition). */
    static DecodedSignal decode_one(const CanFrame& frame, const SignalDefinition& def);

    /**
     * Extracts the raw bit pattern of `def` from an 8-byte payload.
     * The payload is the cf_frame_t data field (bytes beyond the DLC are
     * zero padded by the protocol layer).
     */
    static uint64_t extract_raw(const uint8_t data[8], const SignalDefinition& def);
};

class SignalEncoder {
public:
    /** Validates the definitions (throws std::invalid_argument). */
    explicit SignalEncoder(std::vector<SignalDefinition> defs);

    const std::vector<SignalDefinition>& definitions() const noexcept { return defs_; }

    /**
     * Encodes physical values into a zero-initialized 8-byte payload
     * (inverse of SignalDecoder). values.size() must equal defs.size().
     * @throw std::invalid_argument on size mismatch or when a value's raw
     *        encoding does not fit the signal's bit range. Values outside
     *        [minimum, maximum] are accepted (the bounds are advisory).
     */
    std::array<uint8_t, 8> encode(const std::vector<double>& physical_values) const;

    /** Encodes one signal into an existing payload in place (validates def). */
    static void encode_into(std::array<uint8_t, 8>& payload,
                            const SignalDefinition& def,
                            double physical_value);

    /**
     * Converts a physical value to its raw integer encoding
     * (round-half-away-from-zero) and masks it to bit_length bits.
     * @throw std::invalid_argument when the rounded value does not fit.
     */
    static uint64_t raw_from_physical(const SignalDefinition& def, double physical_value);

private:
    std::vector<SignalDefinition> defs_;
};

} // namespace canforge

#endif // CANFORGE_SIGNAL_CODEC_HPP
