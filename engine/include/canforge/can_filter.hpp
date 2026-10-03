// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0
//
// CanFilter: fluent C++ wrapper around cf_filter_set_t from the C protocol
// layer. A filter set combines up to 16 id/mask acceptance filters using
// ALL (conjunction) or ANY (disjunction) mode. It is typically attached to a
// CanChannel to restrict which bus frames the channel delivers.

#ifndef CANFORGE_CAN_FILTER_HPP
#define CANFORGE_CAN_FILTER_HPP

#include "canforge/can_frame.hpp"
#include "canforge/filter.h"

#include <cstddef>
#include <cstdint>
#include <stdexcept>

namespace canforge {

class CanFilter {
public:
    /** Empty set in ALL mode; an empty ALL-mode set matches every frame. */
    CanFilter() noexcept { cf_filter_set_init(&set_, CF_FILTER_MODE_ALL); }

    /** Empty set with an explicit mode (CF_FILTER_MODE_ALL / CF_FILTER_MODE_ANY). */
    explicit CanFilter(int mode) noexcept { cf_filter_set_init(&set_, mode); }

    /**
     * Adds an id/mask filter: a frame matches when
     * (frame.id & mask) == (id & mask) and the width matches.
     * @throw std::length_error when the set already holds 16 filters
     */
    CanFilter& add(uint32_t id, uint32_t mask, bool extended = false, bool rtr = false) {
        const cf_filter_t f{id, mask, extended, rtr};
        const cf_status_t st = cf_filter_set_add(&set_, &f);
        if (st != CF_OK) {
            throw std::length_error("canforge: filter set overflow (max 16 filters)");
        }
        return *this;
    }

    /** Adds an exact-match filter for a full identifier (mask = full width). */
    CanFilter& add_exact(uint32_t id, bool extended = false) {
        const uint32_t mask = extended ? CANFORGE_EXT_ID_MAX : CANFORGE_STD_ID_MAX;
        return add(id, mask, extended, false);
    }

    /** Replaces the combination mode (CF_FILTER_MODE_ALL / CF_FILTER_MODE_ANY). */
    CanFilter& set_mode(int mode) noexcept {
        set_.mode = static_cast<uint8_t>(mode);
        return *this;
    }

    int mode() const noexcept { return set_.mode; }
    std::size_t size() const noexcept { return set_.count; }
    bool empty() const noexcept { return set_.count == 0; }

    /** Applies the whole set to a frame (delegates to cf_filter_set_matches). */
    bool matches(const CanFrame& frame) const noexcept {
        return cf_filter_set_matches(&set_, &frame.raw());
    }

    /** Read-only access to the wrapped C filter set. */
    const cf_filter_set_t& raw() const noexcept { return set_; }

private:
    cf_filter_set_t set_{};
};

} // namespace canforge

#endif // CANFORGE_CAN_FILTER_HPP
