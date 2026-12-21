#include "http_probe.h"
#include "c/exewiz_sdk.h"
#include <stdio.h>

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
    ewiz_char slot[4096];
    if (argc != 3 || !ewiz_save_path("tally", slot, 4096) ||
        ewiz_save_path("../escape", slot, 4096)) return 2;
    int count = atoi(argv[1]);
    if (!strcmp(argv[2], "http")) return http_probe(count);
    if (!strcmp(argv[2], "media")) return media();
    if (!strcmp(argv[2], "add")) count += count < 999;
    else if (!strcmp(argv[2], "undo")) count -= count > 0;
    else if (!strcmp(argv[2], "reset")) count = 0;
    else return 2;
    printf("%d\n", count);
    return 0;
}
