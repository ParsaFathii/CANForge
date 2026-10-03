// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// Deterministic payload pattern generators for simulated ECU transmissions.
//
// These are pure functions of (pattern, t, seq) with NO randomness, so the
// C++ engine and the Python fallback engine can be validated against each
// other byte for byte (see examples/fixtures/pattern_vectors.json).
//
// `t` is the simulation uptime in seconds (double), `seq` is a per-spec
// emission counter that starts at 0 and increments on every emission.
// All arithmetic is IEEE-754 double, in exactly the operation order spelled
// out below; rounding is half-away-from-zero via std::round.
//
// Patterns (worklog contract "Payload Patterns"):
//   counter       data[0]=seq&0xFF, data[1]=(seq>>8)&0xFF, rest 0x00
//   rpm_sweep     raw=round((800+700*sin(2*pi*t/10))/0.25) as u16 intel bytes 0-1,
//                 coolant byte2 = 90 + round(5*sin(2*pi*t/10)) (s8),
//                 throttle byte3 = 20 + round(15*sin(2*pi*t/3)) (u8), rest 0
//   toggle        all 8 bytes 0x00 / 0xFF alternating each emission (by seq)
//   speed_profile speed=50+50*sin(2*pi*t/30) -> raw u16 intel bytes 0-1 =
//                 round(speed/0.01); odo=12345.6+t*0.05 -> raw u32 intel
//                 bytes 2-5 = round(odo/0.1); fuel byte6 = round(max(0,75-t*0.01)); byte7=0

#ifndef CANFORGE_PATTERNS_HPP
#define CANFORGE_PATTERNS_HPP

#include <array>
#include <cstdint>
#include <string>

namespace canforge {

/** Known pattern names, comma separated (used in error messages and docs). */
inline constexpr const char* kPatternNames = "counter, rpm_sweep, toggle, speed_profile";

/**
 * Generates the 8-byte payload of a simulated pattern frame.
 *
 * @param pattern one of "counter", "rpm_sweep", "toggle", "speed_profile"
 * @param t       simulation uptime in seconds
 * @param seq     per-spec emission counter (0-based)
 * @return        8 payload bytes (callers truncate to their DLC)
 * @throw std::invalid_argument for an unknown pattern name
 */
std::array<uint8_t, 8> cf_pattern_generate(const std::string& pattern, double t, uint64_t seq);

/** Returns true when `pattern` is one of the four supported names. */
bool cf_pattern_is_known(const std::string& pattern) noexcept;

} // namespace canforge

#endif // CANFORGE_PATTERNS_HPP
