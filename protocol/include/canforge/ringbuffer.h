/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 *
 * Single-producer / single-consumer lock-free ring buffer of CAN frames.
 *
 * Thread-safety contract:
 *   - exactly one producer thread may call cf_ring_buffer_push()
 *   - exactly one consumer thread may call cf_ring_buffer_pop()
 *   - size/empty/full queries are approximate snapshots
 *   - cf_ring_buffer_reset() must not race with push/pop
 * Capacity must be a power of two.
 */
#ifndef CANFORGE_RINGBUFFER_H
#define CANFORGE_RINGBUFFER_H

#include <stdbool.h>
#include <stddef.h>

#if !defined(__cplusplus)
#include <stdatomic.h>
#endif

#include "canforge/frame.h"

#ifdef __cplusplus
extern "C" {
#endif

#if defined(__cplusplus)
/* C++ consumers get a layout-compatible declaration; the implementation is C. */
typedef volatile size_t cf_atomic_size_t;
#else
typedef _Atomic size_t cf_atomic_size_t;
#endif

/** SPSC ring buffer state. Treat fields as private. */
typedef struct cf_ring_buffer {
    cf_frame_t *slots;      /* storage of `capacity` frames */
    size_t capacity;        /* power of two */
    size_t mask;            /* capacity - 1 */
    cf_atomic_size_t head;  /* producer index (monotonic) */
    cf_atomic_size_t tail;  /* consumer index (monotonic) */
    uint8_t owned;          /* non-zero when storage was allocated by this library */
} cf_ring_buffer_t;

/**
 * Initializes the ring buffer over caller-provided storage.
 * @param storage  memory for `capacity` frames (must stay valid)
 * @param capacity number of slots, must be a power of two
 */
cf_status_t cf_ring_buffer_init(cf_ring_buffer_t *rb, cf_frame_t *storage, size_t capacity);

/** Initializes the ring buffer with freshly allocated storage (rounds capacity up to a power of two). */
cf_status_t cf_ring_buffer_init_alloc(cf_ring_buffer_t *rb, size_t capacity);

/** Frees storage when it was allocated by cf_ring_buffer_init_alloc. NULL-safe. */
void cf_ring_buffer_free(cf_ring_buffer_t *rb);

/** Pushes one frame. Returns false when the buffer is full or an argument is NULL. */
bool cf_ring_buffer_push(cf_ring_buffer_t *rb, const cf_frame_t *frame);

/** Pops the oldest frame. Returns false when the buffer is empty or an argument is NULL. */
bool cf_ring_buffer_pop(cf_ring_buffer_t *rb, cf_frame_t *out);

/** Approximate number of frames currently stored. */
size_t cf_ring_buffer_size(const cf_ring_buffer_t *rb);

/** Capacity in frames. */
size_t cf_ring_buffer_capacity(const cf_ring_buffer_t *rb);

/** True when no frame is stored (snapshot). */
bool cf_ring_buffer_empty(const cf_ring_buffer_t *rb);

/** True when no slot is free (snapshot). */
bool cf_ring_buffer_full(const cf_ring_buffer_t *rb);

/** Drops all frames. Must not race with push/pop. */
void cf_ring_buffer_reset(cf_ring_buffer_t *rb);

#ifdef __cplusplus
} /* extern "C" */
#endif

#endif /* CANFORGE_RINGBUFFER_H */
