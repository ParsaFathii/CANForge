// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// Replay engine tests: deterministic stepping at speed 1 and 2, pause /
// resume / stop semantics, payload and order preservation, and a short
// real-time (async) playback smoke test.

#include "canforge/can_frame.hpp"
#include "canforge/can_replay_engine.hpp"

#include <chrono>
#include <cstdio>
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

using namespace canforge;

namespace {

/** Three frames scheduled at 0.0 s / 0.5 s / 1.0 s with distinct payloads. */
std::vector<CanFrame> make_frames() {
    std::vector<CanFrame> frames;
    const uint8_t payload_a[8] = {0x0A, 0, 0, 0, 0, 0, 0, 0};
    const uint8_t payload_b[8] = {0x0B, 0, 0, 0, 0, 0, 0, 0};
    const uint8_t payload_c[8] = {0x0C, 0, 0, 0, 0, 0, 0, 0};
    frames.emplace_back(0x100, 8, payload_a, 0ull, 0, static_cast<uint8_t>(CF_DIR_TX), 0);
    frames.emplace_back(0x101, 8, payload_b, 500000000ull, 0, static_cast<uint8_t>(CF_DIR_TX), 0);
    frames.emplace_back(0x102, 8, payload_c, 1000000000ull, 0, static_cast<uint8_t>(CF_DIR_TX), 0);
    return frames;
}

} // namespace

static void test_step_speed_1() {
    CanReplayEngine replay(make_frames(), 1.0);
    CHECK(replay.frame_count() == 3);
    CHECK(replay.speed() == 1.0);
    CHECK(replay.state() == CanReplayEngine::State::Idle);

    std::vector<CanFrame> emitted;
    replay.set_callback([&emitted](const CanFrame& frame) { emitted.push_back(frame); });

    replay.start();
    CHECK(replay.state() == CanReplayEngine::State::Running);

    CHECK(replay.step(0.0) == 1);   // frame at t=0.0 is due immediately
    CHECK(replay.step(0.25) == 0);  // nothing scheduled in (0.0, 0.25]
    CHECK(replay.step(0.5) == 1);   // frame scheduled at 0.5 s
    CHECK(replay.step(0.9) == 0);
    CHECK(replay.step(1.0) == 1);   // frame scheduled at 1.0 s
    CHECK(replay.step(5.0) == 0);   // nothing left
    CHECK(replay.emitted_count() == 3);

    // payload and order preserved
    CHECK(emitted.size() == 3);
    CHECK(emitted[0].id() == 0x100);
    CHECK(emitted[1].id() == 0x101);
    CHECK(emitted[2].id() == 0x102);
    CHECK(emitted[0].data_at(0) == 0x0A);
    CHECK(emitted[1].data_at(0) == 0x0B);
    CHECK(emitted[2].data_at(0) == 0x0C);
}

static void test_step_speed_2() {
    // speed 2.0 halves every scheduled time: 0.0 / 0.25 / 0.5 s
    CanReplayEngine replay(make_frames(), 2.0);
    CHECK(replay.speed() == 2.0);

    unsigned emitted = 0;
    replay.set_callback([&emitted](const CanFrame&) { emitted++; });
    replay.start();

    CHECK(replay.step(0.0) == 1);
    CHECK(replay.step(0.24) == 0);
    CHECK(replay.step(0.25) == 1);
    CHECK(replay.step(0.5) == 1);
    CHECK(replay.step(2.0) == 0);
    CHECK(emitted == 3);

    // speed 0.5 doubles the schedule: frames at 0.0 / 1.0 / 2.0 s
    CanReplayEngine slow(make_frames(), 0.5);
    slow.set_callback([&emitted](const CanFrame&) { emitted++; });
    slow.start();
    CHECK(slow.step(0.0) == 1);
    CHECK(slow.step(0.9) == 0);
    CHECK(slow.step(1.0) == 1);
    CHECK(slow.step(2.0) == 1);
}

static void test_pause_resume_stop() {
    CanReplayEngine replay(make_frames(), 1.0);
    std::vector<CanFrame> emitted;
    replay.set_callback([&emitted](const CanFrame& frame) { emitted.push_back(frame); });

    replay.start();
    CHECK(replay.step(0.0) == 1);

    // pause holds the position: due frames are NOT emitted
    replay.pause();
    CHECK(replay.state() == CanReplayEngine::State::Paused);
    CHECK(replay.step(1.0) == 0);
    CHECK(replay.step(2.0) == 0);
    CHECK(replay.emitted_count() == 1);

    // resume continues where playback paused
    replay.resume();
    CHECK(replay.state() == CanReplayEngine::State::Running);
    CHECK(replay.step(0.5) == 1); // still owes the frame scheduled at 0.5 s
    CHECK(replay.step(1.0) == 1);
    CHECK(replay.emitted_count() == 3);

    // stop ends the run for good
    replay.stop();
    CHECK(replay.state() == CanReplayEngine::State::Stopped);
    CHECK(replay.step(10.0) == 0);
    CHECK(replay.emitted_count() == 3);
    CHECK(emitted.size() == 3);

    // start() rewinds to the beginning
    replay.start();
    CHECK(replay.state() == CanReplayEngine::State::Running);
    CHECK(replay.emitted_count() == 0);
    CHECK(replay.step(1.0) == 3); // everything is due at once
}

static void test_invalid_input() {
    bool threw = false;
    try {
        CanReplayEngine replay(make_frames(), 0.0);
        (void)replay;
    } catch (const std::invalid_argument&) {
        threw = true;
    }
    CHECK(threw);

    threw = false;
    try {
        CanReplayEngine replay(make_frames(), -1.0);
        (void)replay;
    } catch (const std::invalid_argument&) {
        threw = true;
    }
    CHECK(threw);
}

static void test_async_playback() {
    // real-time playback: frames at 0.0 / 0.3 / 0.6 s, speed 1
    std::vector<CanFrame> frames;
    const uint8_t payload[8] = {1, 2, 3, 4, 5, 6, 7, 8};
    frames.emplace_back(0x10, 8, payload, 0ull, 0, static_cast<uint8_t>(CF_DIR_TX), 0);
    frames.emplace_back(0x11, 8, payload, 300000000ull, 0, static_cast<uint8_t>(CF_DIR_TX), 0);
    frames.emplace_back(0x12, 8, payload, 600000000ull, 0, static_cast<uint8_t>(CF_DIR_TX), 0);

    CanReplayEngine replay(std::move(frames), 1.0);
    std::vector<uint32_t> emitted;
    replay.set_callback([&emitted](const CanFrame& frame) { emitted.push_back(frame.id()); });

    replay.start_async();
    CHECK(replay.state() == CanReplayEngine::State::Running);
    CHECK(replay.step(100.0) == 0); // async mode disables deterministic stepping

    // pause almost immediately: only the t=0 frame has been emitted
    std::this_thread::sleep_for(std::chrono::milliseconds(100));
    replay.pause();
    CHECK(replay.state() == CanReplayEngine::State::Paused);
    CHECK(emitted.size() == 1);

    std::this_thread::sleep_for(std::chrono::milliseconds(400));
    CHECK(emitted.size() == 1); // still paused

    replay.resume();
    // wait (with margin) for natural completion
    for (int i = 0; i < 250 && replay.state() != CanReplayEngine::State::Stopped; ++i) {
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
    }
    CHECK(replay.state() == CanReplayEngine::State::Stopped);
    CHECK(emitted.size() == 3);
    CHECK(emitted[0] == 0x10);
    CHECK(emitted[1] == 0x11);
    CHECK(emitted[2] == 0x12);
}

int main() {
    test_step_speed_1();
    test_step_speed_2();
    test_pause_resume_stop();
    test_invalid_input();
    test_async_playback();

    std::printf("canforge replay tests: %d passed, %d failed\n", g_pass, g_fail);
    return g_fail == 0 ? 0 : 1;
}
