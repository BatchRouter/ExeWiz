#pragma once
#include <stdio.h>
#include <string.h>

static int counter_next(int count, const char *event) {
    FILE *f = fopen("assets/counter/limit.txt", "rb");
    if (!f) return -1;
    char data[5];
    size_t n = fread(data, 1, sizeof data, f);
    if (fclose(f) || n != 4 || data[3] != '\n') return -1;
    int limit = 0;
    for (int i = 0; i < 3; ++i) {
        if (data[i] < '0' || data[i] > '9') return -1;
        limit = 10 * limit + data[i] - '0';
    }
    if (!strcmp(event, "add")) return count < limit ? count + 1 : limit;
    if (!strcmp(event, "undo")) return count > 0 ? count - 1 : 0;
    if (!strcmp(event, "reset")) return 0;
    return -1;
}
