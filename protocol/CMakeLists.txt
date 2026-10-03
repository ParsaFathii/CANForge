# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0
cmake_minimum_required(VERSION 3.16)
project(canforge_protocol VERSION 1.0.0 LANGUAGES C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)

if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()

# MSVC keeps C11 atomics behind an experimental switch (stdatomic.h raises
# error C1189 without it); GCC and Clang enable them as part of C11 itself.
if(MSVC)
    add_compile_options(/experimental:c11atomics)
endif()

add_library(canforge_protocol STATIC
    src/frame.c
    src/codec.c
    src/filter.c
    src/ringbuffer.c
)
add_library(canforge::protocol ALIAS canforge_protocol)

target_include_directories(canforge_protocol PUBLIC
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:include>
)

if(CMAKE_C_COMPILER_ID MATCHES "GNU|Clang")
    target_compile_options(canforge_protocol PRIVATE -Wall -Wextra -Wpedantic)
endif()

option(CANFORGE_BUILD_TESTS "Build the protocol test suite" ON)
if(CANFORGE_BUILD_TESTS)
    enable_testing()
    add_subdirectory(tests)
endif()

install(TARGETS canforge_protocol ARCHIVE DESTINATION lib)
install(DIRECTORY include/ DESTINATION include)
