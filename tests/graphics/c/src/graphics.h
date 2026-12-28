#pragma once
#include "model.h"
#include <raylib.h>

typedef struct {
    Shader shader;
    Texture2D image;
    int viewport, motion;
    const char *renderer;
} Scene;

typedef struct {
    double start, last;
    float samples[2048], median, p95, fps;
    int frames, passed;
    unsigned shape, planet;
    bool running, done;
} Trial;

bool load_scene(Scene *scene);
void draw_scene(Scene *scene, Tally *state, Trial *trial, double elapsed);
