/* CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0 */
#include "canforge/ringbuffer.h"

#include <stdlib.h>
#include <string.h>

static bool cf_is_power_of_two(size_t v)
{
    return v != 0u && (v & (v - 1u)) == 0u;
}

cf_status_t cf_ring_buffer_init(cf_ring_buffer_t *rb, cf_frame_t *storage, size_t capacity)
{
    if (rb == NULL || storage == NULL) {
        return CF_ERR_INVALID_ARG;
    }
    if (!cf_is_power_of_two(capacity)) {
        return CF_ERR_INVALID_ARG;
    }
    rb->slots = storage;
    rb->capacity = capacity;
    rb->mask = capacity - 1u;
    atomic_init(&rb->head, (size_t)0);
    atomic_init(&rb->tail, (size_t)0);
    rb->owned = 0u;
    return CF_OK;
}

cf_status_t cf_ring_buffer_init_alloc(cf_ring_buffer_t *rb, size_t capacity)
{
    if (rb == NULL) {
        return CF_ERR_INVALID_ARG;
    }
    if (capacity == 0u) {
        return CF_ERR_INVALID_ARG;
    }
    size_t rounded = 1u;
    while (rounded < capacity) {
        if (rounded > (SIZE_MAX >> 1)) {
            return CF_ERR_OVERFLOW;
        }
        rounded <<= 1;
    }
    cf_frame_t *storage = calloc(rounded, sizeof(cf_frame_t));
    if (storage == NULL) {
        return CF_ERR_NOMEM;
    }
    cf_status_t st = cf_ring_buffer_init(rb, storage, rounded);
    if (st != CF_OK) {
        free(storage);
        return st;
    }
    rb->owned = 1u;
    return CF_OK;
}

void cf_ring_buffer_free(cf_ring_buffer_t *rb)
{
    if (rb == NULL) {
        return;
    }
    if (rb->owned != 0u && rb->slots != NULL) {
        free(rb->slots);
    }
    memset(rb, 0, sizeof(*rb));
}

bool cf_ring_buffer_push(cf_ring_buffer_t *rb, const cf_frame_t *frame)
{
    if (rb == NULL || frame == NULL) {
        return false;
    }
    size_t head = atomic_load_explicit(&rb->head, memory_order_relaxed);
    size_t tail = atomic_load_explicit(&rb->tail, memory_order_acquire);
    if ((head - tail) >= rb->capacity) {
        return false; /* full */
    }
    rb->slots[head & rb->mask] = *frame;
    atomic_store_explicit(&rb->head, head + 1u, memory_order_release);
    return true;
}

bool cf_ring_buffer_pop(cf_ring_buffer_t *rb, cf_frame_t *out)
{
    if (rb == NULL || out == NULL) {
        return false;
    }
    size_t tail = atomic_load_explicit(&rb->tail, memory_order_relaxed);
    size_t head = atomic_load_explicit(&rb->head, memory_order_acquire);
    if (head == tail) {
        return false; /* empty */
    }
    *out = rb->slots[tail & rb->mask];
    atomic_store_explicit(&rb->tail, tail + 1u, memory_order_release);
    return true;
}

size_t cf_ring_buffer_size(const cf_ring_buffer_t *rb)
{
    if (rb == NULL) {
        return 0u;
    }
    size_t head = atomic_load_explicit(&rb->head, memory_order_relaxed);
    size_t tail = atomic_load_explicit(&rb->tail, memory_order_relaxed);
    return head - tail;
}

size_t cf_ring_buffer_capacity(const cf_ring_buffer_t *rb)
{
    return (rb == NULL) ? 0u : rb->capacity;
}

bool cf_ring_buffer_empty(const cf_ring_buffer_t *rb)
{
    return cf_ring_buffer_size(rb) == 0u;
}

bool cf_ring_buffer_full(const cf_ring_buffer_t *rb)
{
    return rb != NULL && cf_ring_buffer_size(rb) >= rb->capacity;
}

void cf_ring_buffer_reset(cf_ring_buffer_t *rb)
{
    if (rb == NULL) {
        return;
    }
    atomic_store_explicit(&rb->head, (size_t)0, memory_order_release);
    atomic_store_explicit(&rb->tail, (size_t)0, memory_order_release);
}
