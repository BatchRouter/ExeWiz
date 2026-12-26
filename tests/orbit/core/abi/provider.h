// Compile independently in the C library and the C++ application.
#ifndef ORBIT_PROVIDER_H
#define ORBIT_PROVIDER_H
#include "contract.h"
#include <stdlib.h>
#include <string.h>

static Layout measure(void) {
#ifdef __cplusplus
    const size_t alignment = alignof(Record);
#else
    const size_t alignment = _Alignof(Record);
#endif
    Layout result = {sizeof(Record), alignment, offsetof(Record, tag), offsetof(Record, number),
                     offsetof(Record, delta), sizeof(void *), sizeof(long), sizeof(size_t)};
    return result;
}

static Record echo(Record value) { return value; }

static void transfer(const Record *source, Record *out) {
    out->tag = source->tag;
    out->number = source->number;
    out->delta = source->delta;
}

static Quad four(float base) {
    Quad result = {base, base + 1, base + 2, base + 3};
    return result;
}

static Sums sum_positions(int32_t a, double b, int32_t c, double d, int32_t e, double f,
                          int32_t g, double h, int32_t i, double j, int32_t k, double l,
                          int32_t m, double n, int32_t o, double p, int32_t q, double r,
                          int32_t s, double t) {
    const int32_t integers[] = {a,c,e,g,i,k,m,o,q,s};
    const double doubles[] = {b,d,f,h,j,l,n,p,r,t};
    Sums sums = {0, 0};
    for (int pos = 0; pos < 10; ++pos) {
        if (integers[pos] != pos + 1 || doubles[pos] != pos + 0.5) {
            Sums wrong = {-1, -1};
            return wrong;
        }
        sums.integers += integers[pos];
        sums.doubles += doubles[pos];
    }
    return sums;
}

static uint8_t *allocate_bytes(const uint8_t *data, size_t length, Counts *counts) {
    uint8_t *block = (uint8_t *)malloc(length);
    if (block) {
        memcpy(block, data, length);
        ++counts->allocated;
    }
    return block;
}

static int copy_bytes(const uint8_t *data, size_t length, uint8_t *out, size_t capacity, size_t *needed) {
    *needed = length;
    if (capacity < length) return 1;
    memcpy(out, data, length);
    return 0;
}

static void release_bytes(uint8_t *block, Counts *counts) {
    free(block);
    ++counts->released;
}

static int plus_int(int a, int b) { return a + b; }

static void register_callback(Slot *slot, Callback callback, void *context) {
    slot->function = callback;
    slot->context = context;
}

static int dispatch_callback(const Slot *slot, int value) {
    return slot->function ? slot->function(slot->context, value) : -1;
}

static const Operations provider = {
    measure, echo, transfer, four, sum_positions, allocate_bytes, copy_bytes, release_bytes,
    plus_int, register_callback, dispatch_callback
};
#endif
