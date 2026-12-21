#include "c/exewiz_sdk.h"
#include <stdio.h>

int main(int argc, char **argv) {
    ewiz_char slot[4096];
    if (argc != 3 || !ewiz_save_path("tally", slot, 4096) ||
        ewiz_save_path("../escape", slot, 4096)) return 2;
    int count = atoi(argv[1]);
    if (!strcmp(argv[2], "add")) count += count < 999;
    else if (!strcmp(argv[2], "undo")) count -= count > 0;
    else if (!strcmp(argv[2], "reset")) count = 0;
    else return 2;
    printf("%d\n", count);
    return 0;
}
