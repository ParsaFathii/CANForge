// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// Implementation of CanRecorder and its JSON / CSV / TXT exporters
// (see can_recorder.hpp).

#include "canforge/can_recorder.hpp"

#include <cstdio>
#include <string>
#include <vector>

namespace canforge {

namespace {

// NOTE: the frame JSON contains only numbers and generated hex strings (no
// free-form text), so no JSON string escaping is needed on the export path.

const char* direction_name(uint8_t direction) noexcept {
    return direction == static_cast<uint8_t>(CF_DIR_TX) ? "tx" : "rx";
}

/** Wraps a CSV field in quotes when it contains a comma, quote or newline. */
std::string csv_field(const std::string& in) {
    const bool needs_quotes = in.find_first_of(",\"\n\r") != std::string::npos;
    if (!needs_quotes) {
        return in;
    }
    std::string out = "\"";
    for (const char c : in) {
        if (c == '"') {
            out += "\"\"";
        } else {
            out += c;
        }
    }
    out += "\"";
    return out;
}

} // namespace

std::string CanRecorder::to_json() const {
    std::lock_guard<std::mutex> lock(mutex_);
    std::string out = "[";
    bool first = true;
    for (const auto& entry : entries_) {
        const CanFrame& f = entry.frame;
        if (!first) {
            out += ",";
        }
        first = false;

        char head[128];
        std::snprintf(head, sizeof(head),
                      "{\"can_id\":%u,\"can_id_hex\":\"%s\",\"extended\":%s,\"dlc\":%u,\"data\":[",
                      static_cast<unsigned>(f.id()), f.hex_id().c_str(),
                      f.is_extended() ? "true" : "false", static_cast<unsigned>(f.dlc()));
        out += head;

        for (uint8_t i = 0; i < f.dlc(); ++i) {
            out += (i == 0) ? "" : ",";
            out += std::to_string(static_cast<unsigned>(f.data_at(i)));
        }

        char tail[192];
        std::snprintf(tail, sizeof(tail),
                      "],\"data_hex\":\"%s\",\"timestamp\":%.9f,\"channel\":%u,"
                      "\"direction\":\"%s\",\"flags\":{\"rtr\":%s,\"error\":%s}}",
                      f.hex_data().c_str(), f.timestamp_seconds(),
                      static_cast<unsigned>(f.channel()), direction_name(f.direction()),
                      f.is_rtr() ? "true" : "false", f.is_error() ? "true" : "false");
        out += tail;
    }
    out += "]";
    return out;
}

std::string CanRecorder::to_csv() const {
    std::lock_guard<std::mutex> lock(mutex_);
    std::string out = "timestamp,channel,direction,can_id,dlc,data_hex\n";
    for (const auto& entry : entries_) {
        const CanFrame& f = entry.frame;
        char line[64];
        std::snprintf(line, sizeof(line), "%.9f,", f.timestamp_seconds());
        out += line;
        out += csv_field(entry.source);
        out += ",";
        out += direction_name(f.direction());
        std::snprintf(line, sizeof(line), ",%u,%u,", static_cast<unsigned>(f.id()),
                      static_cast<unsigned>(f.dlc()));
        out += line;
        out += f.hex_data();
        out += "\n";
    }
    return out;
}

std::string CanRecorder::to_txt() const {
    std::lock_guard<std::mutex> lock(mutex_);
    std::string out;
    for (const auto& entry : entries_) {
        const CanFrame& f = entry.frame;
        char line[64];
        std::snprintf(line, sizeof(line), "%.9f %s %s %s [%u]", f.timestamp_seconds(),
                      entry.source.c_str(), f.direction() == static_cast<uint8_t>(CF_DIR_TX) ? "TX" : "RX",
                      f.hex_id().c_str(), static_cast<unsigned>(f.dlc()));
        out += line;
        const std::string hex = f.hex_data();
        if (!hex.empty()) {
            out += " ";
            out += hex;
        }
        out += "\n";
    }
    return out;
}

} // namespace canforge
