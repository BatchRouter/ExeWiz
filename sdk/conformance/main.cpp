#ifndef NOMINMAX
#define NOMINMAX
#endif
#include "http_probe.h"
#include "cpp/exewiz_sdk.hpp"
#include <cstdio>
#include <algorithm>
#include <iostream>
#include <string>

static int media(void) {
    unsigned char b[2001];
    FILE *in = fopen("input.bin", "rb");
    if (!in) return 2;
    size_t size = fread(b, 1, sizeof b, in);
    if (ferror(in) || fclose(in) || size != 2000) return 2;
    for (int i = 16; i < 1040; i += 4)
        for (int j = i; j < i + 3; ++j)
            b[j] = (unsigned char)((b[j] * b[i + 3] + 127) / 255);
    for (int i = 1040; i < 2000; i += 2) {
        int sample = b[i] + 256 * b[i + 1];
        if (sample >= 32768) sample -= 65536;
        unsigned value = (unsigned)(int)(sample * 0.5);
        b[i] = (unsigned char)value;
        b[i + 1] = (unsigned char)(value >> 8);
    }
    FILE *out = fopen("output.bin", "wb");
    if (!out) return 2;
    size_t written = fwrite(b, 1, size, out);
    return fclose(out) || written != size ? 2 : 0;
}

int main(int argc, char **argv) {
    if (argc != 3 || exewiz::save_path("tally").filename() != "slot-tally.txt") return 2;
    try { exewiz::save_path("../escape"); return 2; }
    catch (const std::runtime_error &) {}
    int count = std::stoi(argv[1]);
    std::string action(argv[2]);
    if (action == "http") return http_probe(count);
    if (action == "media") return media();
    if (action == "add") count = std::min(count + 1, 999);
    else if (action == "undo") count = std::max(count - 1, 0);
    else if (action == "reset") count = 0;
    else return 2;
    std::cout << count << '\n';
}
