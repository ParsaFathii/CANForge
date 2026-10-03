// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// pattern_dump: writes the cross-language payload pattern vectors to stdout
// as JSON (canforge-pattern-vectors format, version 1). The output is saved
// to examples/fixtures/pattern_vectors.json and the Python fallback engine
// tests must reproduce these bytes exactly.
//
// Usage: pattern_dump > examples/fixtures/pattern_vectors.json

#include "canforge/patterns.hpp"

#include <cstdio>
#include <string>

namespace {

/** Minimal JSON number rendering with at least one decimal ("0.0", "2.25"). */
std::string format_t(double t) {
    char buffer[32];
    std::snprintf(buffer, sizeof(buffer), "%g", t);
    std::string value = buffer;
    const bool has_dot = value.find('.') != std::string::npos;
    const bool has_exp = value.find('e') != std::string::npos ||
                         value.find('E') != std::string::npos;
    if (!has_dot && !has_exp) {
        value += ".0";
    }
    return value;
}

void dump_pattern(const char* pattern) {
    static const double kTimes[] = {0.0, 0.5, 1.0, 2.25, 5.0};
    static const uint64_t kSeqs[] = {0, 1};

    std::printf("    {\n      \"pattern\": \"%s\",\n      \"samples\": [", pattern);
    bool first_sample = true;
    for (const double t : kTimes) {
        for (const uint64_t seq : kSeqs) {
            const auto data = canforge::cf_pattern_generate(pattern, t, seq);
            std::printf("%s\n        {\"t\": %s, \"seq\": %llu, \"data\": [%u, %u, %u, %u, %u, %u, %u, %u]}",
                        first_sample ? "" : ",",
                        format_t(t).c_str(),
                        static_cast<unsigned long long>(seq),
                        static_cast<unsigned>(data[0]), static_cast<unsigned>(data[1]),
                        static_cast<unsigned>(data[2]), static_cast<unsigned>(data[3]),
                        static_cast<unsigned>(data[4]), static_cast<unsigned>(data[5]),
                        static_cast<unsigned>(data[6]), static_cast<unsigned>(data[7]));
            first_sample = false;
        }
    }
    std::printf("\n      ]\n    }");
}

} // namespace

int main() {
    std::printf("{\n  \"format\": \"canforge-pattern-vectors\",\n  \"version\": 1,\n  \"vectors\": [\n");
    dump_pattern("counter");
    std::printf(",\n");
    dump_pattern("rpm_sweep");
    std::printf(",\n");
    dump_pattern("toggle");
    std::printf(",\n");
    dump_pattern("speed_profile");
    std::printf("\n  ]\n}\n");
    return 0;
}
