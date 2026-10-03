# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0
#
# Tests use the C++ classes from the core library and the C ABI functions
# from the canforge_engine library (libcanforge_engine.so when shared).

add_executable(test_engine test_engine.cpp)
target_link_libraries(test_engine PRIVATE canforge_engine_core canforge_engine)
add_test(NAME engine_tests COMMAND test_engine)

add_executable(test_signals test_signals.cpp)
target_link_libraries(test_signals PRIVATE canforge_engine_core canforge_engine)
add_test(NAME signal_tests COMMAND test_signals)

add_executable(test_replay test_replay.cpp)
target_link_libraries(test_replay PRIVATE canforge_engine_core canforge_engine)
add_test(NAME replay_tests COMMAND test_replay)
