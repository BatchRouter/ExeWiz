#pragma once
#include <stdbool.h>
#include <stddef.h>

typedef struct { int count, limit; } Tally;
typedef enum { ADD, UNDO, RESET } Action;
typedef struct { float angle, morph, x, y; } Pose;

int parse_limit(const char *data, size_t size);
void apply(Tally *state, Action action);
Pose pose(double seconds);
bool check_model(void);
