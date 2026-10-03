// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// Signal codec tests: intel decode, signed sign extension, motorola decode
// with hand-computed bit math, out-of-range flags, encoder round trips and
// definition validation. All definitions mirror the synthetic demo DBC
// (examples/dbc/canforge_demo_dbc.json).

#include "canforge/can_frame.hpp"
#include "canforge/signal_codec.hpp"

#include <cmath>
#include <cstdio>
#include <stdexcept>
#include <string>
#include <vector>

static int g_pass = 0;
static int g_fail = 0;

#define CHECK(cond)                                                          \
    do {                                                                     \
        if (cond) {                                                          \
            g_pass++;                                                        \
        } else {                                                             \
            g_fail++;                                                        \
            std::fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
        }                                                                    \
    } while (0)

static void check_near(double actual, double expected, double eps, int line) {
    if (std::fabs(actual - expected) <= eps) {
        g_pass++;
    } else {
        g_fail++;
        std::fprintf(stderr, "FAIL %s:%d: %.9f != %.9f (eps %.9f)\n", __FILE__, line, actual,
                     expected, eps);
    }
}
#define CHECK_NEAR(actual, expected, eps) check_near((actual), (expected), (eps), __LINE__)

using namespace canforge;

static SignalDefinition make_def(const std::string& name, uint32_t start, uint32_t len,
                                 const std::string& order, bool is_signed, double scale,
                                 double offset) {
    SignalDefinition def;
    def.name = name;
    def.start_bit = start;
    def.bit_length = len;
    def.byte_order = order;
    def.is_signed = is_signed;
    def.scale = scale;
    def.offset = offset;
    return def;
}

// Demo message 0x100 "EngineStatus" (all intel).
static std::vector<SignalDefinition> engine_status_defs() {
    std::vector<SignalDefinition> defs;

    SignalDefinition rpm = make_def("EngineRPM", 0, 16, "intel", false, 0.25, 0.0);
    rpm.minimum = 0.0;
    rpm.maximum = 8000.0;
    rpm.unit = "rpm";
    defs.push_back(rpm);

    SignalDefinition coolant = make_def("CoolantTempC", 16, 8, "intel", true, 1.0, -40.0);
    coolant.minimum = -40.0;
    coolant.maximum = 150.0;
    coolant.unit = "degC";
    defs.push_back(coolant);

    SignalDefinition throttle = make_def("ThrottlePositionPct", 24, 8, "intel", false, 0.4, 0.0);
    throttle.minimum = 0.0;
    throttle.maximum = 100.0;
    throttle.unit = "%";
    defs.push_back(throttle);

    return defs;
}

static void test_intel_decode() {
    // bytes 0-1 little-endian 0x2710 = 10000 -> EngineRPM raw 10000
    const uint8_t data[8] = {16, 39, 90, 100, 0, 0, 0, 0};
    CanFrame frame(0x100, 8, data, 0, 0, static_cast<uint8_t>(CF_DIR_RX), 0);

    const auto signals = SignalDecoder::decode(frame, engine_status_defs());
    CHECK(signals.size() == 3);

    // EngineRPM: raw = 39*256 + 16 = 10000, physical = 10000 * 0.25 = 2500
    CHECK(signals[0].name == "EngineRPM");
    CHECK(signals[0].raw_value == 10000);
    CHECK_NEAR(signals[0].physical_value, 2500.0, 1e-9);
    CHECK(signals[0].unit == "rpm");
    CHECK(signals[0].in_range);

    // CoolantTempC: raw byte = 90 (signed 8-bit positive) -> 90 - 40 = 50 degC
    CHECK(signals[1].name == "CoolantTempC");
    CHECK(signals[1].raw_value == 90);
    CHECK_NEAR(signals[1].physical_value, 50.0, 1e-9);
    CHECK(signals[1].in_range);

    // ThrottlePositionPct: raw byte = 100 -> 100 * 0.4 = 40 %
    CHECK(signals[2].raw_value == 100);
    CHECK_NEAR(signals[2].physical_value, 40.0, 1e-9);
    CHECK(signals[2].in_range);
}

static void test_intel_signed_and_range() {
    // CoolantTempC byte 2 = 0x80 -> signed 8-bit raw = -128 -> -128 - 40 = -168 degC
    // (outside [-40, 150] -> in_range false); raw_value keeps the bit pattern 128.
    const uint8_t data[8] = {0, 0, 0x80, 0, 0, 0, 0, 0};
    CanFrame frame(0x100, 8, data, 0, 0, static_cast<uint8_t>(CF_DIR_RX), 0);

    auto coolant = make_def("CoolantTempC", 16, 8, "intel", true, 1.0, -40.0);
    coolant.minimum = -40.0;
    coolant.maximum = 150.0;
    const DecodedSignal decoded = SignalDecoder::decode_one(frame, coolant);
    CHECK(decoded.raw_value == 128);
    CHECK_NEAR(decoded.physical_value, -168.0, 1e-9);
    CHECK(!decoded.in_range);

    // OutputTorque: start 8, len 16, signed, scale 1 -> bytes [0x00, 0xFF]
    // raw bits = 0xFF00 = 65280 -> sign-extended to -256
    const uint8_t torque_data[8] = {0xAA, 0x00, 0xFF, 0, 0, 0, 0, 0};
    CanFrame torque_frame(0x200, 8, torque_data, 0, 0, static_cast<uint8_t>(CF_DIR_RX), 0);
    auto torque = make_def("OutputTorque", 8, 16, "intel", true, 1.0, 0.0);
    torque.minimum = -500.0;
    torque.maximum = 2000.0;
    const DecodedSignal torque_decoded = SignalDecoder::decode_one(torque_frame, torque);
    CHECK(torque_decoded.raw_value == 65280);
    CHECK_NEAR(torque_decoded.physical_value, -256.0, 1e-9);
    CHECK(torque_decoded.in_range);

    // unbounded signal (no min/max) is always in range
    const auto unbounded = make_def("Anything", 0, 8, "intel", false, 1.0, 0.0);
    const DecodedSignal unbounded_decoded = SignalDecoder::decode_one(frame, unbounded);
    CHECK(unbounded_decoded.in_range);
}

static void test_motorola_decode() {
    // Motorola DBC numbering (see signal_codec.hpp):
    //   bit number n -> byte n/8, bit n%8 counting from the LSB, so bit 7 is
    //   the MSB of byte 0, bit 8 the LSB of byte 1, bit 15 the MSB of byte 1.
    //
    // Signal start_bit=7, bit_length=16 (MSB at bit 7 = MSB of byte 0):
    //   traversal MSB->LSB: 7,6,5,4,3,2,1,0 then 15,14,13,12,11,10,9,8
    //   i.e. byte 0 MSB..LSB then byte 1 MSB..LSB -> classic big-endian u16.
    //   payload [0xAB, 0xCD] -> raw = 0xABCD = 43981.
    const uint8_t data1[8] = {0xAB, 0xCD, 0, 0, 0, 0, 0, 0};
    CanFrame frame1(0x300, 8, data1, 0, 0, static_cast<uint8_t>(CF_DIR_RX), 0);
    const auto big_endian16 = make_def("MotorolaU16", 7, 16, "motorola", false, 1.0, 0.0);
    const DecodedSignal decoded1 = SignalDecoder::decode_one(frame1, big_endian16);
    CHECK(decoded1.raw_value == 0xABCD);
    CHECK(decoded1.raw_value == 43981);
    CHECK_NEAR(decoded1.physical_value, 43981.0, 1e-9);

    // start_bit=23 (MSB of byte 2), len 16 -> bytes 2-3 big-endian:
    //   traversal: 23,22,...,16 then 31,30,...,24 -> byte 2 then byte 3.
    //   payload bytes [.., .., 0x12, 0x34] -> raw = 0x1234 = 4660.
    const uint8_t data2[8] = {0, 0, 0x12, 0x34, 0, 0, 0, 0};
    CanFrame frame2(0x300, 8, data2, 0, 0, static_cast<uint8_t>(CF_DIR_RX), 0);
    const auto big_endian_shifted = make_def("MotorolaU16At2", 23, 16, "motorola", false, 1.0, 0.0);
    const DecodedSignal decoded2 = SignalDecoder::decode_one(frame2, big_endian_shifted);
    CHECK(decoded2.raw_value == 0x1234);

    // 8-bit motorola entirely inside byte 0: start 7, len 8 -> raw = byte 0.
    const auto motorola8 = make_def("MotorolaU8", 7, 8, "motorola", false, 1.0, 0.0);
    const DecodedSignal decoded3 = SignalDecoder::decode_one(frame1, motorola8);
    CHECK(decoded3.raw_value == 0xAB);

    // signed motorola: start 7, len 16, payload [0xFF, 0x80]
    //   raw bits 0xFF80 -> sign bit set -> -128.
    const uint8_t data4[8] = {0xFF, 0x80, 0, 0, 0, 0, 0, 0};
    CanFrame frame4(0x300, 8, data4, 0, 0, static_cast<uint8_t>(CF_DIR_RX), 0);
    auto motorola_signed = make_def("MotorolaS16", 7, 16, "motorola", true, 1.0, 0.0);
    motorola_signed.minimum = -500.0;
    motorola_signed.maximum = 2000.0;
    const DecodedSignal decoded4 = SignalDecoder::decode_one(frame4, motorola_signed);
    CHECK(decoded4.raw_value == 0xFF80);
    CHECK_NEAR(decoded4.physical_value, -128.0, 1e-9);
    CHECK(decoded4.in_range);
}

static void test_encoder_round_trip() {
    // ---- demo message 0x100 (intel) -------------------------------------
    const uint8_t original[8] = {16, 39, 90, 100, 0, 0, 0, 0};
    CanFrame frame(0x100, 8, original, 0, 0, static_cast<uint8_t>(CF_DIR_RX), 0);
    const auto defs = engine_status_defs();

    const auto decoded = SignalDecoder::decode(frame, defs);
    CHECK_NEAR(decoded[0].physical_value, 2500.0, 1e-9); // EngineRPM
    CHECK_NEAR(decoded[1].physical_value, 50.0, 1e-9);   // CoolantTempC
    CHECK_NEAR(decoded[2].physical_value, 40.0, 1e-9);   // ThrottlePositionPct

    SignalEncoder encoder(defs);
    const auto payload = encoder.encode({2500.0, 50.0, 40.0});
    for (int i = 0; i < 8; ++i) {
        CHECK(payload[static_cast<std::size_t>(i)] == original[static_cast<std::size_t>(i)]);
    }

    // ---- demo message 0x400 "InstrumentCluster" (intel, mixed widths) ----
    std::vector<SignalDefinition> cluster_defs;
    cluster_defs.push_back(make_def("VehicleSpeed", 0, 16, "intel", false, 0.01, 0.0));
    cluster_defs.push_back(make_def("OdometerKm", 16, 32, "intel", false, 0.1, 0.0));
    cluster_defs.push_back(make_def("FuelLevelPct", 48, 8, "intel", false, 0.5, 0.0));

    // payload from the speed_profile pattern at t = 0
    const uint8_t cluster[8] = {136, 19, 64, 226, 1, 0, 75, 0};
    CanFrame cluster_frame(0x400, 8, cluster, 0, 0, static_cast<uint8_t>(CF_DIR_RX), 0);
    const auto cluster_decoded = SignalDecoder::decode(cluster_frame, cluster_defs);
    CHECK(cluster_decoded[0].raw_value == 5000);      // 50.00 km/h
    CHECK_NEAR(cluster_decoded[0].physical_value, 50.0, 1e-9);
    CHECK(cluster_decoded[1].raw_value == 123456);    // 12345.6 km
    CHECK_NEAR(cluster_decoded[1].physical_value, 12345.6, 1e-6);
    CHECK(cluster_decoded[2].raw_value == 75);        // 37.5 %
    CHECK_NEAR(cluster_decoded[2].physical_value, 37.5, 1e-9);

    SignalEncoder cluster_encoder(cluster_defs);
    const auto cluster_payload = cluster_encoder.encode(
        {cluster_decoded[0].physical_value, cluster_decoded[1].physical_value,
         cluster_decoded[2].physical_value});
    for (int i = 0; i < 8; ++i) {
        CHECK(cluster_payload[static_cast<std::size_t>(i)] == cluster[static_cast<std::size_t>(i)]);
    }

    // ---- motorola + signed round trips -----------------------------------
    const auto motorola16 = make_def("MotorolaU16", 7, 16, "motorola", false, 1.0, 0.0);
    std::array<uint8_t, 8> target_payload{};
    SignalEncoder::encode_into(target_payload, motorola16, 43981.0);
    CHECK(target_payload[0] == 0xAB);
    CHECK(target_payload[1] == 0xCD);

    const auto torque = make_def("OutputTorque", 8, 16, "intel", true, 1.0, 0.0);
    std::array<uint8_t, 8> signed_payload{};
    SignalEncoder::encode_into(signed_payload, torque, -256.0);
    CHECK(signed_payload[1] == 0x00); // low byte of the 16-bit little-endian raw
    CHECK(signed_payload[2] == 0xFF); // high byte (two's complement of -256 = 0xFF00)

    // values above maximum but within the raw range encode fine
    // (decode flags them as out of range)
    std::array<uint8_t, 8> over_payload{};
    auto rpm_only = make_def("EngineRPM", 0, 16, "intel", false, 0.25, 0.0);
    rpm_only.maximum = 8000.0;
    SignalEncoder::encode_into(over_payload, rpm_only, 8000.25);
    const CanFrame over_frame(0x100, 8, over_payload.data(), 0, 0, static_cast<uint8_t>(CF_DIR_RX), 0);
    const DecodedSignal over_decoded = SignalDecoder::decode_one(over_frame, rpm_only);
    CHECK_NEAR(over_decoded.physical_value, 8000.25, 1e-9);
    CHECK(!over_decoded.in_range);
}

static void test_invalid_definitions() {
    auto throws_invalid_arg = [](const SignalDefinition& def) {
        try {
            validate_signal_definition(def);
            return false;
        } catch (const std::invalid_argument&) {
            return true;
        }
    };

    SignalDefinition def = make_def("S", 0, 16, "intel", false, 1.0, 0.0);

    def.bit_length = 0;
    CHECK(throws_invalid_arg(def));
    def.bit_length = 65;
    CHECK(throws_invalid_arg(def));
    def.bit_length = 16;

    def.byte_order = "big-endian";
    CHECK(throws_invalid_arg(def));
    def.byte_order = "intel";

    def.scale = 0.0;
    CHECK(throws_invalid_arg(def));
    def.scale = std::nan("");
    CHECK(throws_invalid_arg(def));
    def.scale = 1.0;

    def.offset = std::nan("");
    CHECK(throws_invalid_arg(def));
    def.offset = 0.0;

    def.name.clear();
    CHECK(throws_invalid_arg(def));
    def.name = "S";

    // intel: start 60 + len 8 exceeds 64 bits
    def.start_bit = 60;
    def.bit_length = 8;
    CHECK(throws_invalid_arg(def));

    // motorola: MSB at bit 56 (LSB of byte 7) needs byte 8 for its 2nd bit
    def.byte_order = "motorola";
    def.start_bit = 56;
    def.bit_length = 2;
    CHECK(throws_invalid_arg(def));
    def.start_bit = 64; // beyond the 8-byte frame
    def.bit_length = 1;
    CHECK(throws_invalid_arg(def));
    def.start_bit = 7;
    def.bit_length = 16;

    // duplicate names in one message
    std::vector<SignalDefinition> dup{make_def("Dup", 0, 8, "intel", false, 1.0, 0.0),
                                      make_def("Dup", 8, 8, "intel", false, 1.0, 0.0)};
    bool threw = false;
    try {
        validate_signal_definitions(dup);
    } catch (const std::invalid_argument&) {
        threw = true;
    }
    CHECK(threw);

    // encoder: value count mismatch and raw overflow throw
    SignalEncoder encoder({make_def("A", 0, 8, "intel", false, 1.0, 0.0)});
    threw = false;
    try {
        (void)encoder.encode({1.0, 2.0});
    } catch (const std::invalid_argument&) {
        threw = true;
    }
    CHECK(threw);

    threw = false;
    try {
        (void)encoder.encode({300.0}); // raw 300 does not fit 8 bits
    } catch (const std::invalid_argument&) {
        threw = true;
    }
    CHECK(threw);
}

int main() {
    test_intel_decode();
    test_intel_signed_and_range();
    test_motorola_decode();
    test_encoder_round_trip();
    test_invalid_definitions();

    std::printf("canforge signal tests: %d passed, %d failed\n", g_pass, g_fail);
    return g_fail == 0 ? 0 : 1;
}
