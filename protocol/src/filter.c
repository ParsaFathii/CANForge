/* CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0 */
#include "canforge/filter.h"

#include <string.h>

bool cf_filter_matches(const cf_filter_t *filter, const cf_frame_t *frame)
{
    if (filter == NULL || frame == NULL) {
        return false;
    }
    bool frame_extended = (frame->flags & CANFORGE_FLAG_EXT) != 0u;
    if (filter->extended != frame_extended) {
        return false;
    }
    if ((frame->id & filter->mask) != (filter->id & filter->mask)) {
        return false;
    }
    if (filter->rtr && (frame->flags & CANFORGE_FLAG_RTR) == 0u) {
        return false;
    }
    return true;
}

void cf_filter_set_init(cf_filter_set_t *set, int mode)
{
    if (set == NULL) {
        return;
    }
    memset(set, 0, sizeof(*set));
    set->mode = (mode == (int)CF_FILTER_MODE_ANY) ? (uint8_t)CF_FILTER_MODE_ANY
                                                  : (uint8_t)CF_FILTER_MODE_ALL;
}

cf_status_t cf_filter_set_add(cf_filter_set_t *set, const cf_filter_t *filter)
{
    if (set == NULL || filter == NULL) {
        return CF_ERR_INVALID_ARG;
    }
    if (set->count >= CANFORGE_MAX_FILTERS) {
        return CF_ERR_OVERFLOW;
    }
    set->items[set->count] = *filter;
    set->count++;
    return CF_OK;
}

void cf_filter_set_clear(cf_filter_set_t *set)
{
    if (set == NULL) {
        return;
    }
    set->count = 0u;
}

bool cf_filter_set_matches(const cf_filter_set_t *set, const cf_frame_t *frame)
{
    if (set == NULL || frame == NULL) {
        return false;
    }
    if (set->count == 0u) {
        /* Empty ALL set accepts everything; empty ANY set accepts nothing. */
        return set->mode == (uint8_t)CF_FILTER_MODE_ALL;
    }
    for (uint8_t i = 0; i < set->count; ++i) {
        bool match = cf_filter_matches(&set->items[i], frame);
        if (set->mode == (uint8_t)CF_FILTER_MODE_ANY && match) {
            return true;
        }
        if (set->mode == (uint8_t)CF_FILTER_MODE_ALL && !match) {
            return false;
        }
    }
    return set->mode == (uint8_t)CF_FILTER_MODE_ALL;
}
