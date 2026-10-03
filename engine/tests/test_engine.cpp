// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// Self-contained test suite for the native engine: bus routing, periodic
// ECU transmissions, responders, statistics, recorder exports, the
// background thread and the C ABI smoke test. No external framework.

#include "canforge/can_bus.hpp"
#include "canforge/can_channel.hpp"
#include "canforge/can_frame.hpp"
#include "canforge/can_recorder.hpp"
#include "canforge/engine.hpp"
#include "canforge/engine_c.h"
#include "canforge/patterns.hpp"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>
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

// ---------------------------------------------------------------------------
// CanFrame helpers
// ---------------------------------------------------------------------------
static void test_can_frame() {
    const uint8_t payload[8] = {0x10, 0x27, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00};
    CanFrame frame(0x100, 8, payload, 1500000000ull, 0, static_cast<uint8_t>(CF_DIR_TX), 0);

    CHECK(frame.validate() == CF_OK);
    CHECK(frame.is_valid());
    CHECK(frame.hex_id() == "0x100");
    CHECK(frame.hex_data() == "10 27 00 00 00 00 00 00");
    CHECK(frame.wire_bits() == 47 + 8 * 8); // standard frame, dlc 8
    CHECK_NEAR(frame.timestamp_seconds(), 1.5, 1e-12);

    CanFrame extended(0x1ABCDE, 0, nullptr, 0, 0, static_cast<uint8_t>(CF_DIR_RX),
                      CANFORGE_FLAG_EXT);
    CHECK(extended.validate() == CF_OK);
    CHECK(extended.hex_id() == "0x001ABCDE");
    CHECK(extended.wire_bits() == 67); // extended frame, dlc 0
    CHECK(extended.hex_data().empty());

    // invalid variants
    CanFrame bad = frame;
    bad.raw().id = 0x800; // standard id out of 11-bit range
    CHECK(bad.validate() == CF_ERR_INVALID_ID);
    bad = frame;
    bad.raw().dlc = 9;
    CHECK(bad.validate() == CF_ERR_INVALID_DLC);

    // CFW round trip through the C protocol layer (the 24-byte wire format
    // carries no timestamp, so it decodes as 0 — the simulator clock owns it)
    std::array<uint8_t, CANFORGE_WIRE_SIZE> wire{};
    CHECK(frame.encode(wire) == CF_OK);
    CanFrame decoded;
    CHECK(CanFrame::decode(wire.data(), wire.size(), decoded) == CF_OK);
    CHECK(decoded.id() == frame.id());
    CHECK(decoded.dlc() == frame.dlc());
    CHECK(decoded.timestamp_ns() == 0ull);
    CHECK(std::memcmp(decoded.data(), frame.data(), 8) == 0);
}

// ---------------------------------------------------------------------------
// Payload patterns (reference values verified independently with Python's
// identical IEEE-754 / libm arithmetic; see examples/fixtures/pattern_vectors.json)
// ---------------------------------------------------------------------------
static void test_patterns() {
    auto eq = [](const std::array<uint8_t, 8>& a, std::initializer_list<uint8_t> b) {
        return std::vector<uint8_t>(a.begin(), a.end()) == std::vector<uint8_t>(b);
    };

    CHECK(eq(cf_pattern_generate("counter", 0.0, 0), {0, 0, 0, 0, 0, 0, 0, 0}));
    CHECK(eq(cf_pattern_generate("counter", 123.4, 1), {1, 0, 0, 0, 0, 0, 0, 0}));
    CHECK(eq(cf_pattern_generate("counter", 0.0, 258), {2, 1, 0, 0, 0, 0, 0, 0}));

    CHECK(eq(cf_pattern_generate("toggle", 0.0, 0), {0, 0, 0, 0, 0, 0, 0, 0}));
    CHECK(eq(cf_pattern_generate("toggle", 7.7, 1), {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF}));
    CHECK(eq(cf_pattern_generate("toggle", 0.0, 2), {0, 0, 0, 0, 0, 0, 0, 0}));

    // rpm_sweep: t=0 -> rpm raw 3200 (0x0C80 LE), coolant 90, throttle 20
    CHECK(eq(cf_pattern_generate("rpm_sweep", 0.0, 0), {128, 12, 90, 20, 0, 0, 0, 0}));
    // t=0.5 -> raw 4065 (0x0FE1), coolant 92, throttle 33
    CHECK(eq(cf_pattern_generate("rpm_sweep", 0.5, 0), {225, 15, 92, 33, 0, 0, 0, 0}));
    // t=5.0 -> rpm back to 3200, throttle 20 + round(15*sin(10*pi/3)) = 7
    CHECK(eq(cf_pattern_generate("rpm_sweep", 5.0, 0), {128, 12, 90, 7, 0, 0, 0, 0}));

    // speed_profile: t=0 -> speed raw 5000 (0x1388), odo raw 123456 (0x0001E240), fuel 75
    CHECK(eq(cf_pattern_generate("speed_profile", 0.0, 0), {136, 19, 64, 226, 1, 0, 75, 0}));
    // t=2.25 -> speed raw 7270 (0x1C66), odo raw 123457 (0x0001E241)
    CHECK(eq(cf_pattern_generate("speed_profile", 2.25, 0), {102, 28, 65, 226, 1, 0, 75, 0}));
    // t=5.0 -> speed raw 9330 (0x2472), odo raw round(12345.85/0.1) = 123459
    CHECK(eq(cf_pattern_generate("speed_profile", 5.0, 0), {114, 36, 67, 226, 1, 0, 75, 0}));

    CHECK(cf_pattern_is_known("counter"));
    CHECK(cf_pattern_is_known("rpm_sweep"));
    CHECK(cf_pattern_is_known("toggle"));
    CHECK(cf_pattern_is_known("speed_profile"));
    CHECK(!cf_pattern_is_known("random"));

    bool threw = false;
    try {
        (void)cf_pattern_generate("random", 1.0, 0);
    } catch (const std::invalid_argument&) {
        threw = true;
    }
    CHECK(threw);
}

// ---------------------------------------------------------------------------
// Bus routing: periodic frame reaches channels + other ECUs (rx counters)
// ---------------------------------------------------------------------------
static void test_bus_routing() {
    Engine engine;
    CHECK(engine.add_bus("sim_bus_1", 500000) == CF_OK);
    CHECK(engine.add_bus("sim_bus_1", 250000) == CF_ERR_INVALID_ARG); // duplicate

    CHECK(engine.add_ecu("sim_bus_1", "EngineECU", 0x100) == CF_OK);
    CHECK(engine.add_ecu("sim_bus_1", "OtherECU", 0x200) == CF_OK);
    CHECK(engine.add_ecu("sim_bus_1", "EngineECU", 0x101) == CF_ERR_INVALID_ARG); // duplicate
    CHECK(engine.add_ecu("nope", "GhostECU", 0x100) == CF_ERR_INVALID_ARG);       // unknown bus

    CHECK(engine.ecu_add_periodic("EngineECU", 0x100, 8, 100, "counter") == CF_OK);
    CHECK(engine.ecu_add_periodic("EngineECU", 0x800, 8, 100, "counter") == CF_ERR_INVALID_ID);
    CHECK(engine.ecu_add_periodic("EngineECU", 0x101, 9, 100, "counter") == CF_ERR_INVALID_DLC);
    CHECK(engine.ecu_add_periodic("EngineECU", 0x101, 8, 0, "counter") == CF_ERR_INVALID_ARG);
    CHECK(engine.ecu_add_periodic("EngineECU", 0x101, 8, 100, "bogus") == CF_ERR_INVALID_ARG);
    CHECK(engine.ecu_add_periodic("GhostECU", 0x101, 8, 100, "counter") == CF_ERR_INVALID_ARG);

    auto bus = engine.find_bus("sim_bus_1");
    CHECK(bus != nullptr);
    auto tap = bus->create_channel("tap");
    CHECK(tap != nullptr);

    unsigned tap_frames = 0;
    CanFrame last_frame;
    const uint64_t sub_id = tap->subscribe([&](const CanFrame& f) {
        tap_frames++;
        last_frame = f;
    });
    CHECK(sub_id != 0);
    CHECK(tap->subscriber_count() == 1);
    CHECK(tap->unsubscribe(sub_id + 999) == false); // unknown id
    CHECK(tap->subscriber_count() == 1);

    const auto ecu_a = engine.find_ecu("EngineECU");
    const auto ecu_b = engine.find_ecu("OtherECU");
    CHECK(ecu_a != nullptr);
    CHECK(ecu_b != nullptr);

    CHECK(engine.step(0) == 1); // first emission due immediately
    CHECK(tap_frames == 1);
    CHECK(last_frame.id() == 0x100);
    CHECK(last_frame.dlc() == 8);
    CHECK(last_frame.data_at(0) == 0); // counter seq 0
    CHECK(last_frame.direction() == static_cast<uint8_t>(CF_DIR_TX));
    CHECK(last_frame.timestamp_ns() == 0ull);
    CHECK(ecu_a->rx_count() == 0); // senders do not receive their own frames
    CHECK(ecu_a->tx_count() == 1);
    CHECK(ecu_b->rx_count() == 1); // every other ECU receives it
    CHECK(ecu_b->tx_count() == 0);

    CHECK(engine.step(50) == 0); // not due yet
    CHECK(engine.step(100) == 1);
    CHECK(tap_frames == 2);
    CHECK(last_frame.data_at(0) == 1); // counter seq 1
    CHECK(bus->frame_count() == 2);

    // engine-level callback sees every transmitted frame
    unsigned cb_frames = 0;
    engine.set_frame_callback([&cb_frames](const CanFrame&, const std::string& bus_name) {
        CHECK(bus_name == "sim_bus_1");
        cb_frames++;
    });
    CHECK(engine.step(200) == 1);
    CHECK(cb_frames == 1);
    CHECK(engine.step(300) == 1);
    CHECK(cb_frames == 2);

    const auto stats = engine.stats_snapshot();
    CHECK(stats.total_frames == 4);
    CHECK(stats.uptime_ms == 300);
}

// ---------------------------------------------------------------------------
// Channel acceptance filters
// ---------------------------------------------------------------------------
static void test_channel_filter() {
    Engine engine;
    CHECK(engine.add_bus("sim_bus_1", 500000) == CF_OK);
    CHECK(engine.add_ecu("sim_bus_1", "EngineECU", 0x100) == CF_OK);
    CHECK(engine.ecu_add_periodic("EngineECU", 0x100, 8, 100, "counter") == CF_OK);

    auto bus = engine.find_bus("sim_bus_1");
    auto filtered = bus->create_channel("filtered");
    CanFilter filter; // empty ALL-mode set matches everything
    filter.add_exact(0x123);
    filtered->set_filter(filter);

    unsigned seen = 0;
    filtered->subscribe([&seen](const CanFrame&) { seen++; });

    const uint8_t payload[8] = {1, 2, 3, 4, 5, 6, 7, 8};
    CHECK(engine.send_frame("sim_bus_1", 0x123, 8, payload) == CF_OK);
    CHECK(engine.step(0) == 1); // periodic 0x100 frame

    CHECK(seen == 1); // only the 0x123 frame passed the filter
    CHECK(filtered->has_filter());
    filtered->clear_filter();
    CHECK(!filtered->has_filter());
}

// ---------------------------------------------------------------------------
// Responders: external request triggers a canned response
// ---------------------------------------------------------------------------
static void test_responder() {
    Engine engine;
    CHECK(engine.add_bus("sim_bus_1", 500000) == CF_OK);
    CHECK(engine.add_ecu("sim_bus_1", "DiagECU", 0x600) == CF_OK);
    CHECK(engine.add_ecu("sim_bus_1", "NodeECU", 0x650) == CF_OK);

    const uint8_t response[8] = {0x59, 0x02, 0xC1, 0xF1, 0x90, 0x00, 0x00, 0x00};
    CHECK(engine.ecu_add_responder("DiagECU", 0x700, 0x708, 8, response) == CF_OK);
    CHECK(engine.ecu_add_responder("DiagECU", 0x701, 0x709, 9, response) == CF_ERR_INVALID_DLC);
    CHECK(engine.ecu_add_responder("DiagECU", 0x900, 0x908, 8, response) == CF_ERR_INVALID_ID);
    CHECK(engine.ecu_add_responder("DiagECU", 0x700, 0x800, 8, response) == CF_ERR_INVALID_ID);
    CHECK(engine.ecu_add_responder("GhostECU", 0x700, 0x708, 8, response) == CF_ERR_INVALID_ARG);

    std::vector<uint32_t> callback_ids;
    engine.set_frame_callback([&callback_ids](const CanFrame& f, const std::string&) {
        callback_ids.push_back(f.id());
    });

    const uint8_t request[8] = {0x02, 0x10, 0x00, 0, 0, 0, 0, 0};
    CHECK(engine.send_frame("sim_bus_1", 0x700, 8, request) == CF_OK);

    CHECK(callback_ids.size() == 2); // request + response, in order
    CHECK(callback_ids[0] == 0x700);
    CHECK(callback_ids[1] == 0x708);

    const auto diag = engine.find_ecu("DiagECU");
    const auto node = engine.find_ecu("NodeECU");
    CHECK(diag->rx_count() == 1); // received the request
    CHECK(diag->tx_count() == 1); // emitted the response
    CHECK(node->rx_count() == 2); // saw request and response

    const auto stats = engine.stats_snapshot();
    CHECK(stats.total_frames == 2);
    CHECK(stats.per_id_counts.at(0x700) == 1);
    CHECK(stats.per_id_counts.at(0x708) == 1);
    CHECK(engine.recorded_count() == 2);

    const auto recorded = engine.recorded_frames();
    CHECK(recorded.size() == 2);
    CHECK(recorded[1].frame.id() == 0x708);
    CHECK(recorded[1].frame.data_at(0) == 0x59);
    CHECK(recorded[1].frame.data_at(4) == 0x90);
}

// ---------------------------------------------------------------------------
// send_frame validation + statistics over a 1 s window
// ---------------------------------------------------------------------------
static void test_send_frame_and_statistics() {
    Engine engine;
    CHECK(engine.add_bus("sim_bus_1", 500000) == CF_OK);
    CHECK(engine.add_ecu("sim_bus_1", "EngineECU", 0x100) == CF_OK);
    CHECK(engine.ecu_add_periodic("EngineECU", 0x100, 8, 100, "counter") == CF_OK);

    const uint8_t payload[8] = {0, 0, 0, 0, 0, 0, 0, 0};

    // invalid standard id (11-bit range exceeded)
    CHECK(engine.send_frame("sim_bus_1", 0x800, 8, payload) == CF_ERR_INVALID_ID);
    // invalid dlc
    CHECK(engine.send_frame("sim_bus_1", 0x123, 9, payload) == CF_ERR_INVALID_DLC);
    // payload required for dlc > 0
    CHECK(engine.send_frame("sim_bus_1", 0x123, 1, nullptr) == CF_ERR_INVALID_ARG);
    // unknown bus
    CHECK(engine.send_frame("nope", 0x123, 8, payload) == CF_ERR_INVALID_ARG);
    // valid extended id
    CHECK(engine.send_frame("sim_bus_1", 0x1ABCDE, 3, payload, true) == CF_OK);

    CHECK(engine.stats_snapshot().error_frames == 2);
    CHECK(engine.stats_snapshot().total_frames == 1);

    // step 0..1000 ms with a 100 ms period -> 11 frames, one per step
    for (uint64_t t = 0; t <= 1000; t += 100) {
        engine.step(t);
    }

    const auto stats = engine.stats_snapshot();
    CHECK(stats.total_frames == 12); // 11 periodic + 1 injected
    CHECK(stats.per_id_counts.at(0x100) == 11);
    CHECK(stats.per_id_counts.at(0x1ABCDE) == 1);
    CHECK(stats.active_ecu_count == 1);
    CHECK(stats.uptime_ms == 1000);
    CHECK(stats.history.size() >= 1);
    CHECK_NEAR(stats.history.back().t, 1.0, 1e-9);

    // sliding 1 s window [0 s, 1 s] inclusive: all 12 frames
    CHECK_NEAR(stats.frames_per_second, 12.0, 1e-9);
    CHECK_NEAR(stats.bytes_per_second, 11.0 * 8.0 + 3.0, 1e-9); // 11x dlc 8 + 1x dlc 3
    CHECK(stats.bus_utilization_pct > 0.0);
    CHECK(stats.bus_utilization_pct < 100.0);
    // 11 std frames x 111 bits + 1 ext frame x (67 + 24) bits over 500 kbit/s
    CHECK_NEAR(stats.bus_utilization_pct, (11.0 * 111.0 + 91.0) / 500000.0 * 100.0, 1e-9);

    // reset keeps topology but clears counters and the clock
    CHECK(engine.reset() == CF_OK);
    const auto after_reset = engine.stats_snapshot();
    CHECK(after_reset.total_frames == 0);
    CHECK(after_reset.error_frames == 0);
    CHECK(after_reset.uptime_ms == 0);
    CHECK(after_reset.history.empty());
    CHECK(engine.recorded_count() == 0);
    CHECK(engine.find_ecu("EngineECU") != nullptr);
    CHECK(engine.step(0) == 1); // still ticking after reset
}

// ---------------------------------------------------------------------------
// Recorder exports
// ---------------------------------------------------------------------------
static void test_recorder_exports() {
    const uint8_t payload[8] = {0x10, 0x27, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00};
    CanRecorder recorder(2);
    recorder.record(CanFrame(0x100, 3, payload, 1500000000ull, 0, static_cast<uint8_t>(CF_DIR_TX), 0),
                    "sim_bus_1");
    recorder.record(CanFrame(0x101, 8, payload, 2500000000ull, 0, static_cast<uint8_t>(CF_DIR_RX),
                             CANFORGE_FLAG_RTR),
                    "sim_bus_1");
    recorder.record(CanFrame(0x102, 1, payload, 3500000000ull, 0, static_cast<uint8_t>(CF_DIR_TX), 0),
                    "sim_bus_2"); // capacity 2 -> drops the oldest

    CHECK(recorder.size() == 2);
    CHECK(recorder.capacity() == 2);

    const std::string json = recorder.to_json();
    CHECK(json.find("\"can_id\":257") != std::string::npos);
    CHECK(json.find("\"can_id_hex\":\"0x101\"") != std::string::npos);
    CHECK(json.find("\"dlc\":8") != std::string::npos);
    CHECK(json.find("\"data_hex\":\"10 27 00 00 00 00 00 00\"") != std::string::npos);
    CHECK(json.find("\"timestamp\":2.500000000") != std::string::npos);
    CHECK(json.find("\"channel\":0") != std::string::npos);
    CHECK(json.find("\"direction\":\"rx\"") != std::string::npos);
    CHECK(json.find("\"flags\":{\"rtr\":true,\"error\":false}") != std::string::npos);
    CHECK(json.find("\"can_id\":256") == std::string::npos); // dropped by the cap

    const std::string csv = recorder.to_csv();
    CHECK(csv.find("timestamp,channel,direction,can_id,dlc,data_hex") == 0);
    CHECK(csv.find("sim_bus_1,rx,257,8,10 27 00 00 00 00 00 00") != std::string::npos);
    CHECK(csv.find("sim_bus_2,tx,258,1,10") != std::string::npos);

    const std::string txt = recorder.to_txt();
    CHECK(txt.find("2.500000000 sim_bus_1 RX 0x101 [8] 10 27 00 00 00 00 00 00") != std::string::npos);
    CHECK(txt.find("3.500000000 sim_bus_2 TX 0x102 [1] 10") != std::string::npos);

    recorder.clear();
    CHECK(recorder.size() == 0);
    CHECK(recorder.to_json() == "[]");
}

// ---------------------------------------------------------------------------
// Background thread start/stop
// ---------------------------------------------------------------------------
static void test_background_thread() {
    Engine engine;
    CHECK(engine.add_bus("sim_bus_1", 500000) == CF_OK);
    CHECK(engine.add_ecu("sim_bus_1", "EngineECU", 0x100) == CF_OK);
    CHECK(engine.ecu_add_periodic("EngineECU", 0x100, 8, 10, "rpm_sweep") == CF_OK);

    CHECK(engine.start(0) == CF_ERR_INVALID_ARG);
    CHECK(engine.start(10) == CF_OK);
    CHECK(engine.start(10) == CF_ERR_INVALID_ARG); // already running
    CHECK(engine.is_running());
    CHECK(engine.step(0) == 0); // background clock owns the simulation

    std::this_thread::sleep_for(std::chrono::milliseconds(250));
    CHECK(engine.stop() == CF_OK);
    CHECK(!engine.is_running());
    CHECK(engine.stop() == CF_OK); // idempotent

    const auto stats = engine.stats_snapshot();
    CHECK(stats.total_frames > 0);
    CHECK(stats.uptime_ms > 0);
    CHECK(stats.uptime_ms >= 200); // ~250 ms wall time elapsed
}

// ---------------------------------------------------------------------------
// C ABI smoke test (libcanforge_engine.so)
// ---------------------------------------------------------------------------
namespace {

struct AbiCapture {
    std::vector<cf_frame_t> frames;
    std::vector<std::string> buses;
};

void abi_capture_cb(void* user_data, const void* frame_ptr, const char* bus_name) {
    auto* capture = static_cast<AbiCapture*>(user_data);
    capture->frames.push_back(*static_cast<const cf_frame_t*>(frame_ptr)); // copy: pointer is transient
    capture->buses.push_back(bus_name);
}

} // namespace

static void test_c_abi() {
    CHECK(std::strcmp(cf_engine_version(), "1.0.0") == 0);
    CHECK(cf_engine_abi_version() == CF_ENGINE_ABI_VERSION);
    CHECK(cf_engine_abi_version() == 1);

    // NULL-handle safety
    CHECK(cf_engine_add_bus(nullptr, "b", 500000) == CF_ERR_INVALID_ARG);
    CHECK(cf_engine_step(nullptr, 0) == CF_ERR_INVALID_ARG);
    cf_engine_stats dead_stats{};
    CHECK(cf_engine_stats_snapshot(nullptr, &dead_stats) == CF_ERR_INVALID_ARG);

    cf_engine* e = cf_engine_create();
    CHECK(e != nullptr);
    if (e == nullptr) {
        return;
    }

    CHECK(cf_engine_add_bus(e, "sim_bus_1", 500000) == CF_OK);
    CHECK(cf_engine_add_bus(e, "sim_bus_1", 500000) == CF_ERR_INVALID_ARG); // duplicate bus
    CHECK(cf_engine_add_ecu(e, "sim_bus_1", "EngineECU", 0x100) == CF_OK);
    CHECK(cf_engine_add_ecu(e, "sim_bus_1", "EngineECU", 0x100) == CF_ERR_INVALID_ARG); // duplicate ECU
    CHECK(cf_engine_add_ecu(e, "ghost_bus", "GhostECU", 0x100) == CF_ERR_INVALID_ARG);  // unknown bus
    CHECK(cf_engine_ecu_add_periodic(e, "EngineECU", 0x100, 8, 100, "counter") == CF_OK);
    CHECK(cf_engine_ecu_add_periodic(e, "GhostECU", 0x100, 8, 100, "counter") == CF_ERR_INVALID_ARG);

    AbiCapture capture;
    CHECK(cf_engine_set_callback(e, abi_capture_cb, &capture) == CF_OK);

    CHECK(cf_engine_step(e, 0) == 1);
    CHECK(cf_engine_step(e, 50) == 0);
    CHECK(cf_engine_step(e, 100) == 1);
    CHECK(cf_engine_step(e, 200) == 1);

    CHECK(capture.frames.size() == 3);
    for (const auto& bus : capture.buses) {
        CHECK(bus == "sim_bus_1");
    }
    if (capture.frames.size() == 3) {
        CHECK(capture.frames[0].id == 0x100);
        CHECK(capture.frames[0].data[0] == 0); // counter seq 0
        CHECK(capture.frames[0].dlc == 8);
        CHECK(capture.frames[0].timestamp_ns == 0ull);
        CHECK(capture.frames[1].data[0] == 1); // counter seq 1
        CHECK(capture.frames[1].timestamp_ns == 100000000ull);
        CHECK(capture.frames[2].data[0] == 2); // counter seq 2
        CHECK(capture.frames[2].timestamp_ns == 200000000ull);
    }

    cf_engine_stats stats{};
    CHECK(cf_engine_stats_snapshot(e, &stats) == CF_OK);
    CHECK(stats.total_frames == 3);
    CHECK(stats.error_frames == 0);
    CHECK(stats.active_ecus == 1);
    CHECK_NEAR(stats.frames_per_second, 3.0, 1e-9);
    CHECK_NEAR(stats.bytes_per_second, 24.0, 1e-9);
    CHECK(stats.bus_utilization_pct > 0.0);
    CHECK(stats.uptime_ms == 200);

    // invalid send through the ABI
    const uint8_t payload[8] = {0, 0, 0, 0, 0, 0, 0, 0};
    CHECK(cf_engine_send_frame(e, "sim_bus_1", 0x800, 8, payload) == CF_ERR_INVALID_ID);
    CHECK(cf_engine_stats_snapshot(e, &stats) == CF_OK);
    CHECK(stats.error_frames == 1);

    CHECK(cf_engine_reset(e) == CF_OK);
    CHECK(cf_engine_stats_snapshot(e, &stats) == CF_OK);
    CHECK(stats.total_frames == 0);

    cf_engine_destroy(e);
}

int main() {
    test_can_frame();
    test_patterns();
    test_bus_routing();
    test_channel_filter();
    test_responder();
    test_send_frame_and_statistics();
    test_recorder_exports();
    test_background_thread();
    test_c_abi();

    std::printf("canforge engine tests: %d passed, %d failed\n", g_pass, g_fail);
    return g_fail == 0 ? 0 : 1;
}
