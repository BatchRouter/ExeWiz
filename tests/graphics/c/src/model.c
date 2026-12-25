#include "model.h"
#include <math.h>

int parse_limit(const char *data, size_t size) {
    if (!data) return 0;
    if (size && data[size-1] == '\n') {
        size--;
        if (size && data[size-1] == '\r') size--;
    }
    int result = 0;
    for (size_t i = 0; i < size; i++) {
        if (data[i] < '0' || data[i] > '9') return 0;
        result = result * 10 + data[i] - '0';
        if (result > 999) return 0;
    }
    return result;
}

void apply(Tally *state, Action action) {
    if (action == ADD && state->count < state->limit) state->count++;
    if (action == UNDO && state->count > 0) state->count--;
    if (action == RESET) state->count = 0;
}

static double triangle(double seconds, double period) {
    return 1.0 - fabs(2.0 * fmod(seconds, period) / period - 1.0);
}

Pose pose(double seconds) {
    double phase = fmod(seconds, 6) / 6;
    return (Pose){phase * 6.28318530718, 0.5 - 0.5*cos(phase * 6.28318530718),
                  triangle(seconds, 4), triangle(seconds, 3)};
}

bool check_model(void) {
    Tally test = {0, parse_limit("7\r\n", 3)};
    for (int i = 0; i < 9; i++) apply(&test, ADD);
    if (test.count != 7) return false;
    apply(&test, UNDO);
    if (test.count != 6) return false;
    apply(&test, RESET);
    apply(&test, UNDO);
    return test.count == 0 && !parse_limit("7x", 2) && !parse_limit("1000", 4)
        && pose(3).morph == 1 && pose(6).morph == 0 && pose(2).x == 1
        && pose(1.5).y == 1 && pose(86400).angle == 0;
}
