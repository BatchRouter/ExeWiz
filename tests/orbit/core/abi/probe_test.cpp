#include "probe.hpp"
#include "caller.h"
#include "provider.h"
#include <iostream>

static int damage(const uint8_t *input, size_t length, uint8_t *out, size_t capacity, size_t *needed) {
    const int status = copy_bytes(input, length, out, capacity, needed);
    if (status) out[0] = 0;
    return status;
}

int main() {
    for (auto id : {"B09", "B10"}) {
        const auto row = orbit::checkExtension(id);
        std::cout << id << " " << row.status << " " << row.observed << '\n';
        if (row.status != "pass") return 1;
    }
    // Keep each negative control independent, including the producer's actual free.
    auto rejected = [](Operations bad, const char *why) {
        const char *error = check_calls(&bad);
        if (!error || std::string_view(error) != why) {
            std::cerr << "Missed control: " << why << '\n';
            return false;
        }
        return true;
    };
    Operations bad = provider;
    bad.layout = [] { auto layout = measure(); ++layout.number; return layout; };
    if (!rejected(bad,"unexpected 64-bit record layout or integer widths")) return 2;
    bad = provider;
    bad.by_value = [](Record value) { value.number &= 0xffffffffu; return value; };
    if (!rejected(bad,"record round trip")) return 3;
    bad = provider;
    bad.quad = [](float input) { Quad result = four(input); result.w = 0; return result; };
    if (!rejected(bad,"four-float return")) return 4;
    bad = provider;
    bad.copy = damage;
    if (!rejected(bad,"binary buffer or guard bytes")) return 5;
    bad = provider;
    bad.release = [](uint8_t *block, Counts *) { free(block); };
    if (!rejected(bad,"producer ownership")) return 6;
    std::cout << "Rejected wrong layout, truncated record, damaged float4, short write and missing release count\n";
}
