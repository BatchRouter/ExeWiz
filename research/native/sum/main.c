#include <stdint.h>
#include <stdio.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

static int separator(int ch) {
    return ch == ' ' || ch == '\t' || ch == '\r' || ch == '\n';
}

static int sum(FILE *in, int64_t *total) {
    unsigned char data[4097];
    size_t n = fread(data, 1, sizeof data, in);
    if (ferror(in) || n > 4096) return 0;
    size_t i = 0;
    int seen = 0;
    while (i < n) {
        while (i < n && separator(data[i])) ++i;
        if (i == n) break;
        int negative = data[i] == '-';
        i += negative;
        if (i == n || data[i] < '0' || data[i] > '9') return 0;
        int64_t value = 0;
        while (i < n && data[i] >= '0' && data[i] <= '9') {
            value = value * 10 + data[i++] - '0';
            if (value > (int64_t)INT32_MAX + negative) return 0;
        }
        if (i < n && !separator(data[i])) return 0;
        *total += negative ? -value : value;
        seen = 1;
    }
    return seen;
}

int main(int argc, char **argv) {
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
    _setmode(_fileno(stderr), _O_BINARY);
#endif
    FILE *in = argc == 1 ? stdin : argc == 2 ? fopen(argv[1], "rb") : NULL;
    int64_t total = 0;
    int ok = in && sum(in, &total);
    if (in && in != stdin) fclose(in);
    if (!ok) {
        fputs("invalid\n", stderr);
        return 2;
    }
    printf("%lld\n", (long long)total);
    return 0;
}
