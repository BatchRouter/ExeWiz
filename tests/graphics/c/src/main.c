#include "graphics.h"
#include <stdio.h>
#include <string.h>

int main(int argc, char **argv) {
    bool automated = argc == 2 && strcmp(argv[1], "--check") == 0;
    const char *path = TextFormat("%sassets/limit.txt", GetApplicationDirectory());
    int bytes = 0;
    unsigned char *data = LoadFileData(path, &bytes);
    Tally tally = {0, parse_limit((const char *)data, bytes)};
    UnloadFileData(data);
    if (!tally.limit) {
        fputs("Missing or invalid assets/limit.txt\n", stderr);
        return 2;
    }
    SetConfigFlags(FLAG_WINDOW_RESIZABLE);
    InitWindow(1120, 760, "Orbit Lab - C");
    if (!IsWindowReady()) return 2;
    SetWindowMinSize(920, 660);
    SetTargetFPS(60);
    Scene scene = {0};
    if (!load_scene(&scene)) {
        fputs("Failed to load the planet or compile the orbit shader\n", stderr);
        CloseWindow();
        return 2;
    }
    double ready = GetTime();
    Trial trial = {0};
    while (!WindowShouldClose()) {
        double elapsed = GetTime() - ready;
        if (automated && !trial.done && !trial.running && elapsed > 0.3)
            trial = (Trial){.running=true, .start=elapsed, .last=elapsed};
        BeginDrawing();
        draw_scene(&scene, &tally, &trial, elapsed);
        EndDrawing();
        if (automated && trial.done) break;
    }
    UnloadShader(scene.shader);
    UnloadTexture(scene.image);
    CloseWindow();
    return automated && (!trial.done || trial.passed != 4);
}
