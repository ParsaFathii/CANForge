# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0
add_executable(test_protocol test_protocol.c)
target_link_libraries(test_protocol PRIVATE canforge::protocol)
if(CMAKE_C_COMPILER_ID MATCHES "GNU|Clang")
    target_compile_options(test_protocol PRIVATE -Wall -Wextra)
endif()
add_test(NAME protocol_tests COMMAND test_protocol)
