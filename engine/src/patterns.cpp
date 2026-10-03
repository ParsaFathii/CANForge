// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// Implementation of the deterministic payload pattern generators
// (see patterns.hpp for the exact formulas and operation order).

#include "canforge/patterns.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace canforge {

namespace {

// Double-precision pi (identical to Python's math.pi and C's M_PI).
constexpr double kPi = 3.14159265358979323846;

/** Half-away-from-zero rounding for non-negative values (std::round). */
inline uint64_t round_nonneg(double x) {
    return static_cast<uint64_t>(std::round(x));
}

} // namespace

bool cf_pattern_is_known(const std::string& pattern) noexcept {
    return pattern == "counter" || pattern == "rpm_sweep" || pattern == "toggle" ||
           pattern == "speed_profile";
}

std::array<uint8_t, 8> cf_pattern_generate(const std::string& pattern, double t, uint64_t seq) {
    std::array<uint8_t, 8> data{};

    if (pattern == "counter") {
        // data[0] = seq & 0xFF; data[1] = (seq >> 8) & 0xFF; rest zero
        data[0] = static_cast<uint8_t>(seq & 0xFFu);
        data[1] = static_cast<uint8_t>((seq >> 8) & 0xFFu);
        return data;
    }

    if (pattern == "rpm_sweep") {
        // EngineRPM: raw = round((800 + 700*sin(2*pi*t/10)) / 0.25), u16 intel bytes 0-1
        const double wave10 = std::sin(2.0 * kPi * t / 10.0);
        const double rpm = 800.0 + 700.0 * wave10;
        const uint64_t rpm_raw = round_nonneg(rpm / 0.25);
        data[0] = static_cast<uint8_t>(rpm_raw & 0xFFu);
        data[1] = static_cast<uint8_t>((rpm_raw >> 8) & 0xFFu);

        // CoolantTempC: byte 2 = 90 + round(5*sin(2*pi*t/10)) (s8)
        const int coolant = 90 + static_cast<int>(std::round(5.0 * wave10));
        data[2] = static_cast<uint8_t>(coolant);

        // ThrottlePositionPct: byte 3 = 20 + round(15*sin(2*pi*t/3)) (u8)
        const double wave3 = std::sin(2.0 * kPi * t / 3.0);
        const int throttle = 20 + static_cast<int>(std::round(15.0 * wave3));
        data[3] = static_cast<uint8_t>(throttle);
        return data;
    }

    if (pattern == "toggle") {
        // all 0x00, then all 0xFF, alternating each emission
        data.fill((seq % 2 == 0) ? 0x00 : 0xFF);
        return data;
    }

    if (pattern == "speed_profile") {
        // VehicleSpeed: raw u16 intel bytes 0-1 = round(speed / 0.01),
        // speed = 50 + 50*sin(2*pi*t/30)
        const double speed_kmh = 50.0 + 50.0 * std::sin(2.0 * kPi * t / 30.0);
        const uint64_t speed_raw = round_nonneg(speed_kmh / 0.01);
        data[0] = static_cast<uint8_t>(speed_raw & 0xFFu);
        data[1] = static_cast<uint8_t>((speed_raw >> 8) & 0xFFu);

        // OdometerKm: raw u32 intel bytes 2-5 = round(odo / 0.1),
        // odo = 12345.6 + t*0.05
        const double odo_km = 12345.6 + t * 0.05;
        const uint64_t odo_raw = round_nonneg(odo_km / 0.1);
        data[2] = static_cast<uint8_t>(odo_raw & 0xFFu);
        data[3] = static_cast<uint8_t>((odo_raw >> 8) & 0xFFu);
        data[4] = static_cast<uint8_t>((odo_raw >> 16) & 0xFFu);
        data[5] = static_cast<uint8_t>((odo_raw >> 24) & 0xFFu);

        // FuelLevelPct: byte 6 = round(max(0, 75 - t*0.01)); byte 7 = 0
        const double fuel = std::max(0.0, 75.0 - t * 0.01);
        data[6] = static_cast<uint8_t>(round_nonneg(fuel));
        data[7] = 0x00;
        return data;
    }

    throw std::invalid_argument("canforge: unknown payload pattern '" + pattern +
                                "' (known: " + kPatternNames + ")");
}

} // namespace canforge
