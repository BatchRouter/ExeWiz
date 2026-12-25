#include "http_probe.h"
#include "c/exewiz_sdk.h"
#include <stdio.h>

#include "app/counter.h"
#include "app/media.h"

int main(int argc, char **argv) {
    ewiz_char slot[4096];
    if (argc != 3 || !ewiz_save_path("tally", slot, 4096) ||
        ewiz_save_path("../escape", slot, 4096)) return 2;
    int count = atoi(argv[1]);
    if (!strcmp(argv[2], "http")) return http_probe(count);
    if (!strcmp(argv[2], "media")) return media();
    count = counter_next(count, argv[2]);
    if (count < 0) return 2;
    printf("%d\n", count);
    return 0;
}
