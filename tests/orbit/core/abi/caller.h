// The same vectors run from C and C++ translation units. Never compare padding.
#ifndef ORBIT_CALLER_H
#define ORBIT_CALLER_H
#include "contract.h"
#include <string.h>

static int matches(Record value) {
    return value.tag == 255 && value.number == UINT64_C(0x100000001) && value.delta == -7;
}

static const char *check_calls(const Operations *api) {
    const Layout layout = api->layout();
#ifdef _WIN32
    const size_t long_width = 4;
#else
    const size_t long_width = 8;
#endif
#ifdef __cplusplus
    const size_t alignment = alignof(Record);
#else
    const size_t alignment = _Alignof(Record);
#endif
    if (alignment != layout.alignment || layout.number != offsetof(Record, number) ||
        layout.delta != offsetof(Record, delta) || layout.tag != offsetof(Record, tag) ||
        layout.bytes != 24 || layout.bytes != sizeof(Record) || layout.alignment != 8 ||
        layout.tag != 0 || layout.number != 8 || layout.delta != 16 ||
        layout.pointer_width != 8 || layout.long_width != long_width || layout.size_width != 8)
        return "unexpected 64-bit record layout or integer widths";

    const Record value = {255, UINT64_C(0x100000001), -7};
    Record pointer = {0, 0, 0};
    api->by_pointer(&value, &pointer);
    if (!matches(api->by_value(value)) || !matches(pointer)) return "record round trip";
    const Quad result = api->quad(0.5f);
    if (result.x != 0.5f || result.y != 1.5f || result.z != 2.5f || result.w != 3.5f)
        return "four-float return";

    const Sums sums = api->mixed(1,0.5,2,1.5,3,2.5,4,3.5,5,4.5,6,5.5,7,6.5,8,7.5,9,8.5,10,9.5);
    if (sums.integers != 55 || sums.doubles != 50) return "mixed arguments";
    const Sums swapped = api->mixed(2,0.5,1,1.5,3,2.5,4,3.5,5,4.5,6,5.5,7,6.5,8,7.5,9,8.5,10,9.5);
    if (swapped.integers != -1 || swapped.doubles != -1) return "undetected argument swap";

    Counts counts = {0, 0};
    const uint8_t source[] = {0x41, 0, 0xff};
    const uint8_t full[] = {0x5a, 0x41, 0, 0xff, 0xa5};
    const uint8_t untouched[] = {0x5a, 1, 2, 3, 0xa5};
    uint8_t guarded[] = {0x5a, 1, 2, 3, 0xa5};
    uint8_t *owned = api->create(source, sizeof source, &counts);
    if (!owned) return "allocation";
    size_t needed = 0;
    int short_ok = api->copy(owned, 3, guarded+1, 2, &needed) == 1 && needed == 3 &&
                   !memcmp(guarded, untouched, sizeof guarded);
    needed = 0;
    int full_ok = api->copy(owned, 3, guarded+1, 3, &needed) == 0 && needed == 3 &&
                  !memcmp(guarded, full, sizeof guarded);
    api->release(owned, &counts);
    if (!short_ok || !full_ok) return "binary buffer or guard bytes";
    if (counts.allocated != 1 || counts.released != 1) return "producer ownership";
    return NULL;
}
#endif
