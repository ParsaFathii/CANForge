/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 *
 * Self-contained test suite for the C protocol layer (no external framework).
 * Exits with 0 when every assertion passes.
 */
#include "canforge/canforge.h"

#include <stdio.h>
#include <string.h>

static int g_pass = 0;
static int g_fail = 0;

#define CHECK(cond)                                                          \
    do {                                                                     \
        if (cond) {                                                          \
            g_pass++;                                                        \
        } else {                                                             \
            g_fail++;                                                        \
            fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
        }                                                                    \
    } while (0)

static void test_frame_validation(void)
{
    cf_frame_t f;
    uint8_t payload[3] = {0x11, 0x22, 0x33};

    cf_frame_init(&f, 0x123, 3, payload, 1000, 2, (uint8_t)CF_DIR_TX, 0);
    CHECK(cf_frame_validate(&f) == CF_OK);
    CHECK(f.data[0] == 0x11 && f.data[2] == 0x33 && f.data[3] == 0x00);

    /* standard identifier out of 11-bit range */
    f.id = 0x800;
    CHECK(cf_frame_validate(&f) == CF_ERR_INVALID_ID);

    /* same value is fine when flagged extended */
    f.flags = CANFORGE_FLAG_EXT;
    CHECK(cf_frame_validate(&f) == CF_OK);

    /* extended identifier out of 29-bit range */
    f.id = 0x20000000u;
    CHECK(cf_frame_validate(&f) == CF_ERR_INVALID_ID);

    /* DLC bounds */
    f.id = 0x123;
    f.flags = 0;
    f.dlc = 9;
    CHECK(cf_frame_validate(&f) == CF_ERR_INVALID_DLC);

    /* direction must be RX or TX */
    f.dlc = 3;
    f.direction = 2;
    CHECK(cf_frame_validate(&f) == CF_ERR_INVALID_ARG);

    /* unknown flags rejected */
    f.direction = (uint8_t)CF_DIR_TX;
    f.flags = 0x80;
    CHECK(cf_frame_validate(&f) == CF_ERR_INVALID_ARG);

    CHECK(cf_frame_validate(NULL) == CF_ERR_INVALID_ARG);
    CHECK(cf_id_is_valid(0x7FF, false));
    CHECK(!cf_id_is_valid(0x800, false));
    CHECK(cf_id_is_valid(0x1FFFFFFFu, true));
    CHECK(!cf_id_is_valid(0x20000000u, true));
}

static void test_codec_roundtrip(void)
{
    cf_frame_t in;
    cf_frame_t out;
    uint8_t wire[CANFORGE_WIRE_SIZE];
    uint8_t payload[5] = {0xDE, 0xAD, 0xBE, 0xEF, 0x42};
    size_t encoded = 0;

    cf_frame_init(&in, 0x1ABCDE, 5, payload, 1234567890123456789ull, 7,
                  (uint8_t)CF_DIR_RX, CANFORGE_FLAG_EXT | CANFORGE_FLAG_RTR);

    CHECK(cf_encode_frame(&in, wire, sizeof(wire), &encoded) == CF_OK);
    CHECK(encoded == CANFORGE_WIRE_SIZE);
    CHECK(wire[0] == 'C' && wire[1] == 'F' && wire[2] == 'W');
    CHECK(wire[3] == CANFORGE_WIRE_VERSION);

    CHECK(cf_decode_frame(wire, sizeof(wire), &out) == CF_OK);
    CHECK(out.id == in.id);
    CHECK(out.dlc == in.dlc);
    CHECK(out.flags == in.flags);
    CHECK(out.channel == in.channel);
    CHECK(out.direction == in.direction);
    CHECK(memcmp(out.data, payload, 5) == 0);
    CHECK(out.data[5] == 0 && out.data[6] == 0 && out.data[7] == 0);
}

static void test_codec_rejects_malformed(void)
{
    cf_frame_t f;
    cf_frame_t out;
    uint8_t wire[CANFORGE_WIRE_SIZE];
    uint8_t payload[2] = {0x01, 0x02};

    cf_frame_init(&f, 0x100, 2, payload, 5, 0, (uint8_t)CF_DIR_TX, 0);
    CHECK(cf_encode_frame(&f, wire, sizeof(wire), NULL) == CF_OK);

    /* truncated input */
    CHECK(cf_decode_frame(wire, CANFORGE_WIRE_SIZE - 1, &out) == CF_ERR_INVALID_ARG);

    /* bad magic */
    wire[1] = 'X';
    CHECK(cf_decode_frame(wire, sizeof(wire), &out) == CF_ERR_FORMAT);
    wire[1] = 'F';

    /* unsupported version */
    wire[3] = 0x02;
    CHECK(cf_decode_frame(wire, sizeof(wire), &out) == CF_ERR_UNSUPPORTED);
    wire[3] = CANFORGE_WIRE_VERSION;

    /* corrupted checksum */
    wire[10] = (uint8_t)(wire[10] ^ 0xFFu);
    CHECK(cf_decode_frame(wire, sizeof(wire), &out) == CF_ERR_FORMAT);

    /* re-encode to restore a valid record, then break the DLC field */
    CHECK(cf_encode_frame(&f, wire, sizeof(wire), NULL) == CF_OK);
    wire[9] = 9;
    /* recompute checksum so only the DLC is invalid */
    {
        uint8_t x = 0;
        for (int i = 0; i < 22; ++i) {
            x = (uint8_t)(x ^ wire[i]);
        }
        wire[22] = x;
    }
    CHECK(cf_decode_frame(wire, sizeof(wire), &out) == CF_ERR_INVALID_DLC);

    /* invalid identifier encoded with wrong width flags */
    CHECK(cf_encode_frame(&f, wire, sizeof(wire), NULL) == CF_OK);
    {
        /* manually patch id to 0x800 while keeping standard flag */
        wire[4] = 0x00;
        wire[5] = 0x08;
        uint8_t x = 0;
        for (int i = 0; i < 22; ++i) {
            x = (uint8_t)(x ^ wire[i]);
        }
        wire[22] = x;
    }
    CHECK(cf_decode_frame(wire, sizeof(wire), &out) == CF_ERR_INVALID_ID);

    /* encoding with too small output buffer */
    CHECK(cf_encode_frame(&f, wire, 4, NULL) == CF_ERR_OVERFLOW);
    CHECK(cf_encode_frame(NULL, wire, sizeof(wire), NULL) == CF_ERR_INVALID_ARG);
    CHECK(cf_decode_frame(NULL, sizeof(wire), &out) == CF_ERR_INVALID_ARG);
}

static void make_frame(cf_frame_t *f, uint32_t id, uint8_t flags)
{
    cf_frame_init(f, id, 1, (const uint8_t[]){0xAA}, 0, 0, (uint8_t)CF_DIR_TX, flags);
}

static void test_filter_single(void)
{
    cf_frame_t f;
    cf_filter_t filter;

    /* exact match, standard */
    filter.id = 0x100;
    filter.mask = 0x7FF;
    filter.extended = false;
    filter.rtr = false;
    make_frame(&f, 0x100, 0);
    CHECK(cf_filter_matches(&filter, &f));
    make_frame(&f, 0x101, 0);
    CHECK(!cf_filter_matches(&filter, &f));

    /* mask: match upper 3 bits of the standard id */
    filter.id = 0x100;
    filter.mask = 0x700;
    make_frame(&f, 0x1FF, 0);
    CHECK(cf_filter_matches(&filter, &f));
    make_frame(&f, 0x2FF, 0);
    CHECK(!cf_filter_matches(&filter, &f));

    /* identifier width mismatch */
    make_frame(&f, 0x100, CANFORGE_FLAG_EXT);
    CHECK(!cf_filter_matches(&filter, &f));

    /* extended matching */
    filter.extended = true;
    filter.mask = 0x1FFFFFFFu;
    CHECK(cf_filter_matches(&filter, &f));
    make_frame(&f, 0x101, CANFORGE_FLAG_EXT);
    CHECK(!cf_filter_matches(&filter, &f));

    /* RTR-only filter */
    filter.rtr = true;
    make_frame(&f, 0x100, CANFORGE_FLAG_EXT);
    CHECK(!cf_filter_matches(&filter, &f));
    make_frame(&f, 0x100, CANFORGE_FLAG_EXT | CANFORGE_FLAG_RTR);
    CHECK(cf_filter_matches(&filter, &f));

    CHECK(!cf_filter_matches(NULL, &f));
    CHECK(!cf_filter_matches(&filter, NULL));
}

static void test_filter_set(void)
{
    cf_filter_set_t set;
    cf_frame_t f;
    cf_filter_t a;
    cf_filter_t b;

    a.id = 0x100;
    a.mask = 0x7FF;
    a.extended = false;
    a.rtr = false;
    b.id = 0x200;
    b.mask = 0x7FF;
    b.extended = false;
    b.rtr = false;

    /* empty ALL set matches everything, empty ANY set nothing */
    cf_filter_set_init(&set, (int)CF_FILTER_MODE_ALL);
    make_frame(&f, 0x777, 0);
    CHECK(cf_filter_set_matches(&set, &f));
    cf_filter_set_init(&set, (int)CF_FILTER_MODE_ANY);
    CHECK(!cf_filter_set_matches(&set, &f));

    /* ALL: frame must match every filter */
    cf_filter_set_init(&set, (int)CF_FILTER_MODE_ALL);
    CHECK(cf_filter_set_add(&set, &a) == CF_OK);
    CHECK(cf_filter_set_add(&set, &b) == CF_OK);
    make_frame(&f, 0x100, 0);
    CHECK(!cf_filter_set_matches(&set, &f)); /* matches a, not b */

    /* ANY: matching one filter is enough */
    cf_filter_set_init(&set, (int)CF_FILTER_MODE_ANY);
    CHECK(cf_filter_set_add(&set, &a) == CF_OK);
    CHECK(cf_filter_set_add(&set, &b) == CF_OK);
    make_frame(&f, 0x100, 0);
    CHECK(cf_filter_set_matches(&set, &f));
    make_frame(&f, 0x300, 0);
    CHECK(!cf_filter_set_matches(&set, &f));

    /* clear restores empty-set semantics */
    cf_filter_set_clear(&set);
    make_frame(&f, 0x100, 0);
    CHECK(!cf_filter_set_matches(&set, &f));

    /* capacity limit */
    cf_filter_set_init(&set, (int)CF_FILTER_MODE_ANY);
    for (int i = 0; i < CANFORGE_MAX_FILTERS; ++i) {
        CHECK(cf_filter_set_add(&set, &a) == CF_OK);
    }
    CHECK(cf_filter_set_add(&set, &a) == CF_ERR_OVERFLOW);
    CHECK(cf_filter_set_add(NULL, &a) == CF_ERR_INVALID_ARG);
}

static void test_ring_buffer_basic(void)
{
    cf_ring_buffer_t rb;
    cf_frame_t in;
    cf_frame_t out;
    uint8_t payload[2] = {0x01, 0x02};

    CHECK(cf_ring_buffer_init_alloc(&rb, 4) == CF_OK);
    CHECK(cf_ring_buffer_capacity(&rb) == 4);
    CHECK(cf_ring_buffer_empty(&rb));
    CHECK(!cf_ring_buffer_full(&rb));

    /* FIFO order */
    for (uint32_t id = 1; id <= 3; ++id) {
        cf_frame_init(&in, id, 2, payload, id * 100, 0, (uint8_t)CF_DIR_TX, 0);
        CHECK(cf_ring_buffer_push(&rb, &in));
    }
    CHECK(cf_ring_buffer_size(&rb) == 3);
    CHECK(!cf_ring_buffer_full(&rb));

    for (uint32_t id = 1; id <= 3; ++id) {
        CHECK(cf_ring_buffer_pop(&rb, &out));
        CHECK(out.id == id);
        CHECK(out.timestamp_ns == id * 100);
    }
    CHECK(cf_ring_buffer_empty(&rb));
    CHECK(!cf_ring_buffer_pop(&rb, &out));

    cf_ring_buffer_free(&rb);
}

static void test_ring_buffer_full_and_reuse(void)
{
    cf_ring_buffer_t rb;
    cf_frame_t in;
    cf_frame_t out;
    cf_frame_t storage[4];

    /* user-provided storage must be a power of two */
    CHECK(cf_ring_buffer_init(&rb, storage, 3) == CF_ERR_INVALID_ARG);
    CHECK(cf_ring_buffer_init(&rb, storage, 4) == CF_OK);

    for (int i = 0; i < 4; ++i) {
        cf_frame_init(&in, (uint32_t)i, 0, NULL, 0, 0, (uint8_t)CF_DIR_TX, 0);
        CHECK(cf_ring_buffer_push(&rb, &in));
    }
    CHECK(cf_ring_buffer_full(&rb));
    CHECK(!cf_ring_buffer_push(&rb, &in)); /* dropped when full */

    CHECK(cf_ring_buffer_pop(&rb, &out));
    CHECK(out.id == 0);
    CHECK(!cf_ring_buffer_full(&rb));
    CHECK(cf_ring_buffer_push(&rb, &in)); /* slot reused */

    cf_ring_buffer_reset(&rb);
    CHECK(cf_ring_buffer_empty(&rb));
    CHECK(cf_ring_buffer_capacity(&rb) == 4);

    /* NULL safety */
    CHECK(!cf_ring_buffer_push(NULL, &in));
    CHECK(!cf_ring_buffer_pop(&rb, NULL));
    CHECK(cf_ring_buffer_size(NULL) == 0);
    cf_ring_buffer_free(NULL);
    /* storage was caller-provided: free must not touch it */
    (void)storage;
}

static void test_wire_bits(void)
{
    cf_frame_t f;

    cf_frame_init(&f, 0x100, 8, NULL, 0, 0, (uint8_t)CF_DIR_TX, 0);
    CHECK(cf_frame_wire_bits(&f) == 47u + 64u);
    cf_frame_init(&f, 0x100, 0, NULL, 0, 0, (uint8_t)CF_DIR_TX, CANFORGE_FLAG_EXT);
    CHECK(cf_frame_wire_bits(&f) == 67u);
    cf_frame_init(&f, 0x100, 8, NULL, 0, 0, (uint8_t)CF_DIR_TX, CANFORGE_FLAG_EXT);
    CHECK(cf_frame_wire_bits(&f) == 67u + 64u);
    CHECK(cf_frame_wire_bits(NULL) == 0u);
}

static void test_status_strings(void)
{
    CHECK(strcmp(cf_status_string(CF_OK), "ok") == 0);
    CHECK(strcmp(cf_status_string(CF_ERR_INVALID_ID), "invalid CAN identifier") == 0);
    CHECK(cf_status_string((cf_status_t)999) != NULL);
}

int main(void)
{
    test_frame_validation();
    test_codec_roundtrip();
    test_codec_rejects_malformed();
    test_filter_single();
    test_filter_set();
    test_ring_buffer_basic();
    test_ring_buffer_full_and_reuse();
    test_wire_bits();
    test_status_strings();

    printf("canforge protocol tests: %d passed, %d failed\n", g_pass, g_fail);
    return (g_fail == 0) ? 0 : 1;
}
