// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// Implementation of CanFrame formatting helpers (see can_frame.hpp).

#include "canforge/can_frame.hpp"

#include <cstdio>

namespace canforge {

std::string CanFrame::hex_id() const {
    char buffer[16];
    if (is_extended()) {
        std::snprintf(buffer, sizeof(buffer), "0x%08X", static_cast<unsigned>(raw_.id));
    } else {
        std::snprintf(buffer, sizeof(buffer), "0x%03X", static_cast<unsigned>(raw_.id));
    }
    return buffer;
}

std::string CanFrame::hex_data() const {
    std::string out;
    out.reserve(static_cast<std::size_t>(raw_.dlc) * 3);
    for (uint8_t i = 0; i < raw_.dlc; ++i) {
        if (!out.empty()) {
            out += ' ';
        }
        char byte[4];
        std::snprintf(byte, sizeof(byte), "%02X", static_cast<unsigned>(raw_.data[i]));
        out += byte;
    }
    return out;
}

} // namespace canforge
