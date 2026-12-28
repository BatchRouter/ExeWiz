#include "OrbitBridge.h"
#include "../../core/model.hpp"
#include <chrono>
#include <new>

using Clock = std::chrono::steady_clock;

struct OLSession {
    orbit::Tally tally;
    orbit::Trial trial;
    Clock::time_point opened = Clock::now();
    double now = 0, lastDisplay = 0, fps = 0;
    int frames = 0;

    double elapsed() const {
        return std::chrono::duration<double>(Clock::now() - opened).count();
    }
};

OLSession *OLCreate(const void *setting, size_t length) {
    if (!setting || !length) return nullptr;
    const auto limit = orbit::parseLimit({static_cast<const char *>(setting), length});
    if (!limit) return nullptr;
    auto *session = new (std::nothrow) OLSession;
    if (session) session->tally.limit = limit;
    return session;
}

void OLDestroy(OLSession *session) {
    delete session;
}

int OLChange(OLSession *session, int step) {
    session->tally.change(step);
    return session->tally.count;
}

bool OLBegin(OLSession *session) {
    if (session->trial.running) return false;
    session->trial.begin(session->elapsed());
    return true;
}

OLFrame OLNextFrame(OLSession *session) {
    const auto now = session->now = session->elapsed();
    ++session->frames;
    if (now - session->lastDisplay >= 0.5) {
        session->fps = session->frames / (now - session->lastDisplay);
        session->lastDisplay = now;
        session->frames = 0;
    }
    const auto pose = orbit::Motion::at(now);
    return {pose.angle, pose.morph, pose.x, pose.y, now, session->fps,
            session->trial.needsSample(now)};
}

void OLReadPixels(OLSession *session, const void *bgra, size_t width, size_t height, size_t stride) {
    auto &trial = session->trial;
    if (!bgra || !trial.needsSample(session->now) || width > stride / 4) return;
    // Match the Metal shader's top and bottom regions. Ignore dark background pixels.
    const auto split = static_cast<size_t>(float(height) * 0.71f);
    orbit::Pixels sums{};
    for (size_t y = 0; y < height; ++y) {
        const auto *row = static_cast<const uint8_t *>(bgra) + y * stride;
        auto &sum = sums[y < split ? 0 : 1];
        for (size_t x = 0; x < width; ++x) {
            const auto *pixel = row + x * 4;
            if (pixel[2] > 120 || pixel[1] > 100)
                sum += (y * width + x + 1) * uint64_t(pixel[1] + pixel[0]);
        }
    }
    trial.samples.push_back(sums);
}

OLResult OLFinishFrame(OLSession *session) {
    auto &trial = session->trial;
    if (!trial.running) return {};
    trial.update(session->now);
    if (!trial.done) return {};
    const auto &checks = trial.checks;
    return {true, checks[0], checks[1], checks[2], checks[3], trial.passed,
            trial.last - trial.start, trial.fps, trial.median, trial.p95, trial.intervals.size()};
}

double OLInterval(const OLSession *session, size_t index) {
    return session->trial.intervals[index];
}
