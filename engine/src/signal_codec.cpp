// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// Implementation of the DBC-style signal codec (see signal_codec.hpp for the
// bit-numbering contract). All math is deterministic; nothing is estimated.

#include "canforge/signal_codec.hpp"

#include <cmath>
#include <algorithm>
#include <stdexcept>
#include <utility>

namespace canforge {

namespace {

bool byte_order_is_intel(const SignalDefinition& def) {
    return def.byte_order == "intel";
}

bool byte_order_is_motorola(const SignalDefinition& def) {
    return def.byte_order == "motorola";
}

/**
 * Largest / smallest raw encodings representable by the definition, as
 * doubles. For 64-bit signals the bounds are the largest powers-of-two-step
 * doubles strictly inside the integer range, so the integer cast is always
 * defined.
 */
void raw_bounds(const SignalDefinition& def, double& lo, double& hi) {
    if (def.is_signed) {
        if (def.bit_length >= 64) {
            lo = -9223372036854775808.0; // -2^63 (exact)
            hi = 9223372036854774784.0;  // largest double below 2^63
        } else {
            const uint64_t half = 1ull << (def.bit_length - 1);
            lo = -static_cast<double>(half);
            hi = static_cast<double>(half - 1);
        }
    } else {
        if (def.bit_length >= 64) {
            lo = 0.0;
            hi = 18446744073709549568.0; // largest double below 2^64
        } else {
            lo = 0.0;
            hi = static_cast<double>((1ull << def.bit_length) - 1);
        }
    }
}

/** Sign-extends `raw` from bit_length (for signed signals). */
int64_t signed_raw(const SignalDefinition& def, uint64_t raw) {
    if (def.bit_length >= 64) {
        return static_cast<int64_t>(raw);
    }
    const uint64_t sign_bit = 1ull << (def.bit_length - 1);
    const uint64_t mask = (1ull << def.bit_length) - 1;
    if ((raw & sign_bit) != 0) {
        return static_cast<int64_t>(raw | ~mask); // set all upper bits
    }
    return static_cast<int64_t>(raw & mask);
}

} // namespace

void validate_signal_definition(const SignalDefinition& def) {
    if (def.name.empty()) {
        throw std::invalid_argument("canforge: signal name must not be empty");
    }
    if (def.bit_length == 0 || def.bit_length > 64) {
        throw std::invalid_argument("canforge: signal '" + def.name +
                                    "': bit_length must be 1..64");
    }
    if (!byte_order_is_intel(def) && !byte_order_is_motorola(def)) {
        throw std::invalid_argument("canforge: signal '" + def.name +
                                    "': byte_order must be \"intel\" or \"motorola\"");
    }
    if (!std::isfinite(def.scale) || def.scale == 0.0) {
        throw std::invalid_argument("canforge: signal '" + def.name +
                                    "': scale must be finite and non-zero");
    }
    if (!std::isfinite(def.offset)) {
        throw std::invalid_argument("canforge: signal '" + def.name + "': offset must be finite");
    }

    if (byte_order_is_intel(def)) {
        // contiguous little-endian bits, must fit in the 64-bit payload view
        if (static_cast<uint64_t>(def.start_bit) + def.bit_length > 64) {
            throw std::invalid_argument("canforge: signal '" + def.name +
                                        "': intel bit range exceeds 64 bits");
        }
    } else {
        // walk the DBC sawtooth; every visited bit must stay within 8 bytes
        if (def.start_bit > 63) {
            throw std::invalid_argument("canforge: signal '" + def.name +
                                        "': motorola start_bit must be 0..63");
        }
        uint32_t pos = def.start_bit;
        for (uint32_t i = 0; i < def.bit_length; ++i) {
            if (pos > 63) {
                throw std::invalid_argument("canforge: signal '" + def.name +
                                            "': motorola bit range exceeds 8 bytes");
            }
            pos = (pos % 8 == 0) ? pos + 15 : pos - 1;
        }
    }
}

void validate_signal_definitions(const std::vector<SignalDefinition>& defs) {
    for (const auto& def : defs) {
        validate_signal_definition(def);
    }
    for (std::size_t i = 0; i < defs.size(); ++i) {
        for (std::size_t j = i + 1; j < defs.size(); ++j) {
            if (defs[i].name == defs[j].name) {
                throw std::invalid_argument("canforge: duplicate signal name '" +
                                            defs[i].name + "' in message");
            }
        }
    }
}

uint64_t SignalDecoder::extract_raw(const uint8_t data[8], const SignalDefinition& def) {
    validate_signal_definition(def);

    uint64_t raw = 0;
    if (byte_order_is_intel(def)) {
        // Intel: message bit i is bit (i % 8) of byte (i / 8); start_bit is
        // the LSB; the signal bits are contiguous ascending.
        for (uint32_t i = 0; i < def.bit_length; ++i) {
            const uint32_t bit_index = def.start_bit + i;
            const uint64_t bit = (data[bit_index / 8] >> (bit_index % 8)) & 1u;
            raw |= bit << i;
        }
    } else {
        // Motorola: DBC numbering maps bit number n to byte n/8, bit n%8
        // counting from the LSB (bit 7 = MSB of byte 0). start_bit is the
        // signal MSB; significance descends within a byte and jumps +15 when
        // crossing a byte boundary (e.g. 7..0 then 15..8).
        uint32_t pos = def.start_bit;
        for (uint32_t i = 0; i < def.bit_length; ++i) {
            const uint64_t bit = (data[pos / 8] >> (pos % 8)) & 1u;
            raw = (raw << 1) | bit; // first bit extracted is the MSB
            pos = (pos % 8 == 0) ? pos + 15 : pos - 1;
        }
    }
    return raw;
}

DecodedSignal SignalDecoder::decode_one(const CanFrame& frame, const SignalDefinition& def) {
    DecodedSignal result;
    result.name = def.name;
    result.unit = def.unit;
    result.raw_value = extract_raw(frame.data(), def);

    double physical = 0.0;
    if (def.is_signed) {
        physical = static_cast<double>(signed_raw(def, result.raw_value));
    } else {
        physical = static_cast<double>(result.raw_value);
    }
    result.physical_value = physical * def.scale + def.offset;

    const bool above_min = !def.minimum.has_value() || result.physical_value >= *def.minimum;
    const bool below_max = !def.maximum.has_value() || result.physical_value <= *def.maximum;
    result.in_range = above_min && below_max;
    return result;
}

std::vector<DecodedSignal> SignalDecoder::decode(const CanFrame& frame,
                                                 const std::vector<SignalDefinition>& defs) {
    validate_signal_definitions(defs);
    std::vector<DecodedSignal> signals;
    signals.reserve(defs.size());
    for (const auto& def : defs) {
        signals.push_back(decode_one(frame, def));
    }
    return signals;
}

uint64_t SignalEncoder::raw_from_physical(const SignalDefinition& def, double physical_value) {
    validate_signal_definition(def);
    if (!std::isfinite(physical_value)) {
        throw std::invalid_argument("canforge: signal '" + def.name +
                                    "': physical value must be finite");
    }

    const double scaled = std::round((physical_value - def.offset) / def.scale);
    double lo = 0.0;
    double hi = 0.0;
    raw_bounds(def, lo, hi);
    if (scaled < lo || scaled > hi) {
        throw std::invalid_argument("canforge: signal '" + def.name +
                                    "': value does not fit the raw range of the signal");
    }

    // scaled is an integral double within [lo, hi]; convert without UB:
    // negative values go through int64_t (two's complement), everything else
    // (including -0.0 truncating to 0) converts directly to uint64_t.
    uint64_t raw;
    if (scaled < 0.0) {
        raw = static_cast<uint64_t>(static_cast<int64_t>(scaled));
    } else {
        raw = static_cast<uint64_t>(scaled);
    }
    if (def.bit_length >= 64) {
        return raw;
    }
    return raw & ((1ull << def.bit_length) - 1); // two's complement mask
}

void SignalEncoder::encode_into(std::array<uint8_t, 8>& payload,
                                const SignalDefinition& def,
                                double physical_value) {
    const uint64_t raw = raw_from_physical(def, physical_value);

    if (byte_order_is_intel(def)) {
        for (uint32_t i = 0; i < def.bit_length; ++i) {
            const uint32_t bit_index = def.start_bit + i;
            const uint64_t mask = 1ull << i;
            if ((raw & mask) != 0) {
                payload[bit_index / 8] = static_cast<uint8_t>(payload[bit_index / 8] | (1u << (bit_index % 8)));
            } else {
                payload[bit_index / 8] = static_cast<uint8_t>(payload[bit_index / 8] & ~(1u << (bit_index % 8)));
            }
        }
    } else {
        uint32_t pos = def.start_bit;
        for (uint32_t i = 0; i < def.bit_length; ++i) {
            const uint64_t bit = (raw >> (def.bit_length - 1 - i)) & 1ull; // MSB first
            if (bit != 0) {
                payload[pos / 8] = static_cast<uint8_t>(payload[pos / 8] | (1u << (pos % 8)));
            } else {
                payload[pos / 8] = static_cast<uint8_t>(payload[pos / 8] & ~(1u << (pos % 8)));
            }
            pos = (pos % 8 == 0) ? pos + 15 : pos - 1;
        }
    }
}

SignalEncoder::SignalEncoder(std::vector<SignalDefinition> defs) : defs_(std::move(defs)) {
    validate_signal_definitions(defs_);
}

std::array<uint8_t, 8> SignalEncoder::encode(const std::vector<double>& physical_values) const {
    if (physical_values.size() != defs_.size()) {
        throw std::invalid_argument("canforge: encoder expects " + std::to_string(defs_.size()) +
                                    " values, got " + std::to_string(physical_values.size()));
    }
    std::array<uint8_t, 8> payload{};
    for (std::size_t i = 0; i < defs_.size(); ++i) {
        encode_into(payload, defs_[i], physical_values[i]);
    }
    return payload;
}

} // namespace canforge
