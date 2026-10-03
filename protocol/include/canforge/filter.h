/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 *
 * CAN identifier acceptance filters, similar in spirit to hardware CAN
 * acceptance filters: a frame matches when (frame->id & mask) == (id & mask)
 * and the identifier width agrees.
 */
#ifndef CANFORGE_FILTER_H
#define CANFORGE_FILTER_H

#include <stdbool.h>

#include "canforge/frame.h"

#ifdef __cplusplus
extern "C" {
#endif

/** Maximum number of filters in a cf_filter_set_t. */
#define CANFORGE_MAX_FILTERS 16

/** A single acceptance filter. */
typedef struct cf_filter {
    uint32_t id;   /* expected identifier bits after masking */
    uint32_t mask; /* bits that must match (0 bits are wildcards) */
    bool extended; /* true: match only extended frames; false: only standard */
    bool rtr;      /* true: additionally require the RTR flag */
} cf_filter_t;

/** Returns true when `frame` passes `filter`. NULL-safe (returns false). */
bool cf_filter_matches(const cf_filter_t *filter, const cf_frame_t *frame);

/** Combination mode for a filter set. */
typedef enum cf_filter_mode {
    CF_FILTER_MODE_ALL = 0, /* frame must match every filter */
    CF_FILTER_MODE_ANY = 1  /* frame must match at least one filter */
} cf_filter_mode_t;

/** A fixed-size set of filters combined by mode. */
typedef struct cf_filter_set {
    cf_filter_t items[CANFORGE_MAX_FILTERS];
    uint8_t count; /* number of valid items */
    uint8_t mode;  /* cf_filter_mode_t */
} cf_filter_set_t;

/** Initializes an empty set with the given mode (cast from cf_filter_mode_t). */
void cf_filter_set_init(cf_filter_set_t *set, int mode);

/** Appends a filter. Returns CF_ERR_OVERFLOW when the set is full. */
cf_status_t cf_filter_set_add(cf_filter_set_t *set, const cf_filter_t *filter);

/** Removes all filters and keeps the current mode. */
void cf_filter_set_clear(cf_filter_set_t *set);

/**
 * Applies the set to a frame.
 * An empty ALL-mode set matches everything; an empty ANY-mode set matches nothing.
 */
bool cf_filter_set_matches(const cf_filter_set_t *set, const cf_frame_t *frame);

#ifdef __cplusplus
} /* extern "C" */
#endif

#endif /* CANFORGE_FILTER_H */
