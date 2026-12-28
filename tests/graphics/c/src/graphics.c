#include "graphics.h"
#include <rlgl.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static const Color ink = {236,242,252,255}, muted = {157,179,210,255};
static const Color panel = {22,34,53,255}, mint = {103,232,213,255}, night = {10,18,32,255};

bool load_scene(Scene *scene) {
    const char *root = GetApplicationDirectory();
    scene->image = LoadTexture(TextFormat("%sassets/planet.png", root));
    scene->shader = LoadShader(NULL, TextFormat("%sassets/orbit.fs", root));
    scene->viewport = GetShaderLocation(scene->shader, "viewport");
    scene->motion = GetShaderLocation(scene->shader, "motion");
    typedef const char *(*GetString)(unsigned);
    GetString get_string = (GetString)rlGetProcAddress("glGetString");
    scene->renderer = get_string ? get_string(0x1F01) : "Unknown OpenGL renderer";
    return IsTextureValid(scene->image) && scene->image.width == 64 && scene->image.height == 64
        && IsShaderValid(scene->shader) && scene->shader.id != rlGetShaderIdDefault()
        && scene->viewport >= 0 && scene->motion >= 0;
}

static bool button(Rectangle rect, const char *label, bool primary) {
    bool hover = CheckCollisionPointRec(GetMousePosition(), rect);
    Color base = primary ? mint : (Color){48,68,97,255};
    DrawRectangleRounded(rect, 0.32f, 6, hover ? ColorBrightness(base, 0.18f) : base);
    DrawText(label, rect.x + (rect.width-MeasureText(label,20))/2, rect.y+12, 20, primary ? night : ink);
    return hover && IsMouseButtonPressed(MOUSE_BUTTON_LEFT);
}

static int compare(const void *a, const void *b) {
    float x = *(const float *)a, y = *(const float *)b;
    return (x > y) - (x < y);
}

// Only sample inside the two animation panels. Text changes cannot satisfy the check.
static unsigned signature(Image image, Rectangle area) {
    unsigned hash = 2166136261u;
    int bright = 0;
    for (int y = area.y; y < area.y + area.height; y += 5) {
        for (int x = area.x; x < area.x + area.width; x += 5) {
            Color p = GetImageColor(image, x*image.width/GetScreenWidth(), y*image.height/GetScreenHeight());
            if (p.g > 100 || p.r > 150) {
                hash = (hash ^ (unsigned)(x + 4096*y + p.g)) * 16777619u;
                bright++;
            }
        }
    }
    return bright > 12 ? hash : 0;
}

static void measure(Trial *t, double now, Rectangle shape, Rectangle planet) {
    if (!t->running) return;
    if (now > t->last && t->frames < 2048) t->samples[t->frames++] = (now - t->last) * 1000;
    double age = now - t->start;
    if (t->last == t->start || (t->last - t->start < 2.8 && age >= 2.8)) {
        rlDrawRenderBatchActive();
        Image image = LoadImageFromScreen();
        unsigned a = signature(image, shape), b = signature(image, planet);
        if (t->last == t->start) {
            t->shape = a;
            t->planet = b;
        } else {
            t->passed += (a && t->shape && a != t->shape) + (b && t->planet && b != t->planet);
        }
        UnloadImage(image);
    }
    t->last = now;
    if (age < 6 || !t->frames) return;
    t->fps = t->frames / age;
    qsort(t->samples, t->frames, sizeof(float), compare);
    t->median = t->samples[(t->frames-1)/2];
    t->p95 = t->samples[(95*t->frames-1)/100];
    t->passed += check_model() + (t->frames > 1 && t->median > 0 && t->p95 >= t->median);
    t->running = false;
    t->done = true;
    printf("C native | %.3f s | %d frames | %.2f fps | median %.2f ms | p95 %.2f ms | %d/4 passed\n",
           age, t->frames, t->fps, t->median, t->p95, t->passed);
}

void draw_scene(Scene *scene, Tally *state, Trial *trial, double elapsed) {
    int w = GetScreenWidth(), h = GetScreenHeight(), right = w - 404;
    ClearBackground(night);
    DrawText("Orbit Lab", 32, 24, 40, ink);
    DrawText("C   /   NATIVE", 254, 39, 18, mint);
    if ((button((Rectangle){w-222,22,190,44}, trial->running ? "Measuring..." : "Run all tests", true)
         || IsKeyPressed(KEY_T)) && !trial->running)
        *trial = (Trial){.running=true, .start=elapsed, .last=elapsed};
    Rectangle shape = {32,94,right-52,h-194}, box = {right,312,372,h-412};
    DrawRectangleRounded(shape, 0.05f, 8, panel);
    DrawRectangleRounded((Rectangle){right,94,372,200}, 0.12f, 8, panel);
    DrawRectangleRounded(box, 0.09f, 8, panel);
    DrawText("TALLY", right+22, 111, 18, muted);
    DrawText(TextFormat("%d", state->count), right+22, 138, 64, ink);
    DrawText(TextFormat("/ %d", state->limit), right+190, 166, 24, muted);
    const char *labels[] = {"Add", "Undo", "Reset"};
    const int keys[] = {KEY_RIGHT, KEY_LEFT, KEY_R};
    for (int i = 0; i < 3; i++)
        if (button((Rectangle){right+20+i*113,216,104,44}, labels[i], false) || IsKeyPressed(keys[i]))
            apply(state, (Action)i);
    DrawText("Right            Left               R", right+52, 267, 16, muted);
    DrawText("MOTION", right+22, 334, 18, muted);
    Rectangle track = {right+16,368,340,box.height-72};
    Pose p = pose(elapsed);
    DrawTexture(scene->image, track.x+(track.width-64)*p.x, track.y+(track.height-64)*p.y, WHITE);
    float scale = (float)GetRenderWidth()/w;
    float viewport[] = {(shape.x+shape.width/2)*scale, (h-shape.y-shape.height/2)*scale,
                        fminf(shape.width,shape.height)*0.27f*scale};
    float motion[] = {p.angle,p.morph};
    SetShaderValue(scene->shader, scene->viewport, viewport, SHADER_UNIFORM_VEC3);
    SetShaderValue(scene->shader, scene->motion, motion, SHADER_UNIFORM_VEC2);
    BeginShaderMode(scene->shader);
    DrawRectangleRec(shape, WHITE);
    EndShaderMode();
    measure(trial, elapsed, shape, track);
    DrawText(TextFormat("MORPH   %03d%%", (int)(100*p.morph)), 54,116,18,mint);
    DrawText(TextFormat("%.1f s    /    %d FPS", elapsed, GetFPS()),54,h-142,20,muted);
    bool software = strstr(scene->renderer, "llvmpipe") || strstr(scene->renderer, "softpipe") || strstr(scene->renderer, "SwiftShader");
    DrawText(TextFormat("OpenGL %s  %s", software ? "(software)" : "", scene->renderer),32,h-75,18,muted);
    if (trial->done) {
        DrawText(TextFormat("%.1f FPS    Median %.2f ms    p95 %.2f ms",trial->fps,trial->median,trial->p95),
                 32,h-43,20,ink);
        DrawText(TextFormat("%d passed   %d failed   0 untested",trial->passed,4-trial->passed),
                 right,h-43,20,trial->passed==4 ? mint : ORANGE);
    } else {
        DrawText(trial->running ? TextFormat("Measuring   %.1f / 6 s",elapsed-trial->start)
                               : "Press T to check the model, geometry, image motion and timing.",32,h-43,20,ink);
        DrawText("0 passed   0 failed   4 untested",right,h-43,20,muted);
    }
}
