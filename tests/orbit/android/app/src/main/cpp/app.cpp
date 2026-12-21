#include "graphics.hpp"
#include <android/asset_manager_jni.h>
#include <android/log.h>
#include <jni.h>
#include <chrono>
#include <cstdio>
#include <stdexcept>

namespace {
using Clock = std::chrono::steady_clock;
struct App {
    orbit::Scene scene;
    orbit::Tally tally;
    orbit::Trial trial;
    Clock::time_point opened;
    std::string renderer;
    double nextUpdate = 0, lastUpdate = 0, fps = 0;
    int frames = 0;
    bool request = false;
};

// Each GLSurfaceView renderer runs on its own thread. Android owns the EGL
// context and releases its GL objects when the surface is destroyed.
thread_local App app;

void fail(JNIEnv *env, const std::exception &error) {
    env->ThrowNew(env->FindClass("java/lang/IllegalStateException"), error.what());
}
}

extern "C" JNIEXPORT void JNICALL
Java_org_orbitlab_android_MainActivity_initialize(JNIEnv *env, jclass, jobject manager,
                                                  jint texture, jint saved, jboolean start) {
    try {
        app = App{};
        auto *assets = AAssetManager_fromJava(env, manager);
        if (!assets) throw std::runtime_error("Asset manager unavailable");
        app.tally.limit = orbit::parseLimit(orbit::readAsset(assets, "limit.txt"));
        if (!app.tally.limit) throw std::runtime_error("Invalid limit.txt");
        if (saved >= 0 && saved <= app.tally.limit) app.tally.count = saved;
        app.scene.load(assets, GLuint(texture));
        const auto *name = glGetString(GL_RENDERER);
        app.renderer = name ? reinterpret_cast<const char *>(name) : "Unknown driver";
        for (auto part : {"llvmpipe", "SwiftShader", "softpipe"}) {
            if (app.renderer.find(part) != std::string::npos) {
                app.renderer += " (software)";
                break;
            }
        }
        __android_log_print(ANDROID_LOG_INFO, "OrbitLab", "ORBIT_LAB_READY renderer=%s limit=%d",
                            app.renderer.c_str(), app.tally.limit);
        app.opened = Clock::now();
        app.request = start;
    } catch (const std::exception &error) { fail(env, error); }
}

extern "C" JNIEXPORT jint JNICALL
Java_org_orbitlab_android_MainActivity_action(JNIEnv *, jclass, jint event) {
    if (event == 2) {
        if (!app.trial.running) app.request = true;
    } else app.tally.change(event);
    app.nextUpdate = 0;
    return app.tally.count;
}

extern "C" JNIEXPORT jstring JNICALL
Java_org_orbitlab_android_MainActivity_render(JNIEnv *env, jclass, jint width, jint height) {
    try {
        const auto now = std::chrono::duration<double>(Clock::now()-app.opened).count();
        auto &test = app.trial;
        if (app.request && now >= 0.4) {
            app.request = false;
            test.begin(now);
        }
        app.scene.draw(width, height, orbit::Motion::at(now), test, now);
        const bool running = test.running;
        test.update(now);
        const bool finished = running && test.done;
        if (finished) {
            __android_log_print(ANDROID_LOG_INFO, "OrbitLab",
                "ORBIT_LAB_RESULT status=%s passed=%d failed=%d untested=0 frames=%zu fps=%.2f medianMs=%.2f p95Ms=%.2f elapsed=%.3f model=%d timing=%d shape=%d image=%d",
                test.passed == 4 ? "PASS" : "FAIL", test.passed, 4-test.passed, test.intervals.size(),
                test.fps, test.median, test.p95, now-test.start,
                test.checks[0], test.checks[1], test.checks[2], test.checks[3]);
        }
        ++app.frames;
        if (now < app.nextUpdate && !finished) return nullptr;
        if (now-app.lastUpdate >= .25) {
            app.fps = app.frames / (now-app.lastUpdate);
            app.lastUpdate = now;
            app.frames = 0;
        }
        app.nextUpdate = now + .15;
        char metrics[192] = {};
        if (test.done) {
            std::snprintf(metrics, sizeof(metrics),
                "%d passed   %d failed   0 untested\n%.1f FPS   Median %.2f ms   p95 %.2f ms",
                test.passed, 4-test.passed, test.fps, test.median, test.p95);
        } else {
            std::snprintf(metrics, sizeof(metrics), "0 passed   0 failed   4 untested\n%s %.1f s    %.1f FPS",
                test.running ? "Measuring" : "Elapsed", test.running ? now-test.start : now, app.fps);
        }
        std::string display = std::to_string(app.tally.count) + " / " + std::to_string(app.tally.limit)
            + "\n" + metrics + "\n" + app.renderer;
        return env->NewStringUTF(display.c_str());
    } catch (const std::exception &error) { fail(env, error); return nullptr; }
}
