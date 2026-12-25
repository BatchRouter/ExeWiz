#ifndef NOMINMAX
#define NOMINMAX
#endif
#include "http_probe.h"
#include "cpp/exewiz_sdk.hpp"
#include <cstdio>
#include <algorithm>
#include <iostream>
#include <string>

#include "app/counter.h"
#include "app/media.h"

int main(int argc, char **argv) {
    if (argc != 3 || exewiz::save_path("tally").filename() != "slot-tally.txt") return 2;
    try { exewiz::save_path("../escape"); return 2; }
    catch (const std::runtime_error &) {}
    int count = std::stoi(argv[1]);
    std::string action(argv[2]);
    if (action == "http") return http_probe(count);
    if (action == "media") return media();
    count = counter_next(count, argv[2]);
    if (count < 0) return 2;
    printf("%d\n", count);
    return 0;
}
