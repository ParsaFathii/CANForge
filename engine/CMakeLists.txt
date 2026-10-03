# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0
cmake_minimum_required(VERSION 3.16)
project(canforge_engine VERSION 1.0.0 LANGUAGES C CXX)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()

if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
    add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# ---- protocol dependency (standalone engine build) ------------------------
if(NOT TARGET canforge_protocol)
    # Suppress the protocol library's own test suite inside engine builds so
    # `ctest --test-dir engine/build` stays focused on engine tests (a repo
    # root build configures the protocol with tests enabled).
    set(CANFORGE_BUILD_TESTS OFF)
    add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../protocol ${CMAKE_CURRENT_BINARY_DIR}/protocol)
    unset(CANFORGE_BUILD_TESTS)
endif()

# ---- core static library ---------------------------------------------------
add_library(canforge_engine_core STATIC
    src/can_bus.cpp
    src/can_channel.cpp
    src/can_frame.cpp
    src/can_recorder.cpp
    src/can_replay_engine.cpp
    src/engine.cpp
    src/patterns.cpp
    src/signal_codec.cpp
    src/statistics_engine.cpp
    src/virtual_ecu.cpp
)
add_library(canforge::engine_core ALIAS canforge_engine_core)
target_include_directories(canforge_engine_core PUBLIC
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:include>
)
target_link_libraries(canforge_engine_core PUBLIC canforge::protocol)
set_target_properties(canforge_engine_core PROPERTIES POSITION_INDEPENDENT_CODE ON)

# ---- shared library with the C ABI ------------------------------------------
option(CANFORGE_BUILD_SHARED "Build the C ABI shared library (libcanforge_engine.so)" ON)
if(CANFORGE_BUILD_SHARED)
    add_library(canforge_engine SHARED src/engine_c.cpp)
    set_target_properties(canforge_engine PROPERTIES POSITION_INDEPENDENT_CODE ON)
else()
    add_library(canforge_engine STATIC src/engine_c.cpp)
    set_target_properties(canforge_engine PROPERTIES POSITION_INDEPENDENT_CODE ON)
endif()
add_library(canforge::engine ALIAS canforge_engine)
target_include_directories(canforge_engine PUBLIC
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:include>
)
# the public headers include protocol headers, so propagate that dependency
target_link_libraries(canforge_engine PUBLIC canforge::protocol)
if(CANFORGE_BUILD_SHARED)
    target_link_libraries(canforge_engine PRIVATE canforge_engine_core)
else()
    # static consumers need the core symbols transitively
    target_link_libraries(canforge_engine PUBLIC canforge_engine_core)
endif()

# ---- pattern vector dump tool -----------------------------------------------
add_executable(pattern_dump tools/pattern_dump.cpp)
target_link_libraries(pattern_dump PRIVATE canforge_engine_core)

# ---- tests --------------------------------------------------------------------
option(CANFORGE_BUILD_TESTS "Build the engine test suite" ON)
if(CANFORGE_BUILD_TESTS)
    enable_testing()
    add_subdirectory(tests)
endif()

install(TARGETS canforge_engine_core canforge_engine
        ARCHIVE DESTINATION lib
        LIBRARY DESTINATION lib)
install(DIRECTORY include/ DESTINATION include)
