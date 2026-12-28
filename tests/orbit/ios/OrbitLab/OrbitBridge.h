#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct OLSession OLSession;

typedef struct {
    float angle, morph, x, y;
    double seconds, fps;
    bool capture;
} OLFrame;

typedef struct {
    bool finished, model, timing, shape, image;
    int passed;
    double seconds, fps, medianMs, p95Ms;
    size_t frames;
} OLResult;

OLSession *OLCreate(const void *setting, size_t length);
void OLDestroy(OLSession *session);
int OLChange(OLSession *session, int step);
bool OLBegin(OLSession *session);
OLFrame OLNextFrame(OLSession *session);
void OLReadPixels(OLSession *session, const void *bgra, size_t width, size_t height, size_t stride);
OLResult OLFinishFrame(OLSession *session);
double OLInterval(const OLSession *session, size_t index);

#ifdef __cplusplus
}
#endif
