#include "logic.hpp"

#include <algorithm>
#include <array>
#include <iostream>

namespace {
bool check(bool value, const char* message) {
    if (!value) std::cerr << message << '\n';
    return value;
}
}

int main() {
    using namespace orbit;
    bool ok = true;
    for (auto id : {"L01", "L02", "L03", "L04", "L05", "L06", "L07", "L08", "L09", "G05", "A01"}) {
        const auto row = checkLogic(id, 931047);
        std::cout << row.id << " " << row.status << " " << row.observed << '\n';
        const bool blocked = row.id == "L09" || (row.id == "L06" && row.status == "blocked");
        ok &= check(row.id == id && row.status == (blocked ? "blocked" : "pass") &&
                    !row.observed.empty() && !row.expected.empty(), "Unexpected check result");
    }
    ok &= check(checkLogic("unknown", 1).status == "pending", "Unknown ID was accepted");
    auto fixture = makeMedia(0);
    ok &= check(fixture.size() == 2000, "Media length");
    if (!ok) return 1;
    const auto at = [&](std::size_t offset, std::initializer_list<int> values) {
        return std::equal(values.begin(), values.end(), fixture.begin() + offset);
    };
    ok &= check(at(0, {87,105,122,32,195,133,233,155,170,240,159,167,173,0,0,0}), "UTF-8 header");
    ok &= check(at(528, {0,136,127,128}) && at(1040, {0,128,255,127,255,255,1,0}), "Reference input");
    ok &= check(transformMedia(fixture) && at(16, {0,0,0,0}) && at(528, {0,68,64,128}) &&
                at(1036, {255,255,0,255}) && at(1040, {0,192,255,63,0,0,0,0}), "Reference output");
    for (auto size : {0, 1999, 2001}) {
        auto wrong = fixture;
        wrong.resize(size);
        const auto before = wrong;
        ok &= check(!transformMedia(wrong) && wrong == before, "Wrong size modified or accepted");
    }
    for (std::uint32_t seed : {1u, 42u, UINT32_MAX}) {
        const auto input = makeMedia(seed);
        ok &= check(input == makeMedia(seed) && input != makeMedia(seed - 1), "Nondeterministic or ignored seed");
        for (auto id : {"L03", "A01", "G05"}) ok &= check(checkLogic(id, seed).status == "pass", id);
    }
    return ok ? 0 : 1;
}
