#include "images.hpp"
#include "graphics.hpp"
#include "suite.hpp"
#include <memory>
#include <cstdlib>
#include <android/asset_manager_jni.h>
#include <android/log.h>
#include <jni.h>
#include <chrono>
#include <cstdio>
#include <stdexcept>

namespace orbit {
Check checkAndroidPng();
Check checkGlesDrawing(GLuint planet);
}

namespace {
using Clock = std::chrono::steady_clock;
struct App {
    orbit::Scene scene;
    orbit::Tally tally;
    orbit::Trial trial;
    Clock::time_point opened;
    std::string renderer, glVersion;
    unsigned jobs = 0;
    double nextUpdate = 0, lastUpdate = 0, fps = 0;
    int frames = 0;
    bool request = false, cancelled = false;
    std::unique_ptr<orbit::Suite> suite;
    std::uint32_t seed = 42;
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
                                                  jint texture, jint saved, jboolean start, jint seed, jint jobs, jstring cache) {
    try {
        app = App{};
        app.suite = std::make_unique<orbit::Suite>();
        app.seed = std::uint32_t(seed);
        if (jobs < 0 || unsigned(jobs) > orbit::Suite::maxWorkers)
            throw std::invalid_argument("Invalid worker limit");
        app.jobs = unsigned(jobs);
        const char *path = env->GetStringUTFChars(cache, nullptr);
        if (!path) return;
        setenv("TMPDIR", path, 1);
        env->ReleaseStringUTFChars(cache, path);
        auto *assets = AAssetManager_fromJava(env, manager);
        if (!assets) throw std::runtime_error("Asset manager unavailable");
        app.tally.limit = orbit::parseLimit(orbit::readAsset(assets, "limit.txt"));
        if (!app.tally.limit) throw std::runtime_error("Invalid limit.txt");
        if (saved >= 0 && saved <= app.tally.limit) app.tally.count = saved;
        app.scene.load(assets, GLuint(texture));
        const auto *name = glGetString(GL_RENDERER);
        app.renderer = name ? reinterpret_cast<const char *>(name) : "Unknown driver";
        const auto *version = glGetString(GL_VERSION);
        app.glVersion = version ? reinterpret_cast<const char *>(version) : "Unknown version";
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
        if (app.trial.running || app.suite->running() || app.request) {
            app.suite->cancel();
            app.request = false;
            app.trial = {};
            app.cancelled = true;
        } else app.request = true;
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
            app.cancelled = false;
            app.suite->start(app.seed, {}, app.jobs);
            test.begin(now);
        }
        app.scene.draw(width, height, orbit::Motion::at(now), test, now);
        const bool running = test.running;
        test.update(now);
        const bool finished = running && test.done;
        if (finished) {
            app.suite->captureGraphics(test, app.renderer, app.glVersion);
            app.suite->record({"G01", "pass", "Compile and link GLES programs", app.renderer + " / " + app.glVersion});
            app.suite->record(orbit::checkAndroidPng());
            app.suite->record(orbit::images::checkFormats());
            app.suite->record(orbit::checkGlesDrawing(app.scene.planetProgram()));
            app.suite->record({"G02", test.checks[2] ? "pass" : "fail",
                "Three nonblank samples and changing shape", "GLES pixel readback from the shape panel"});
            app.suite->record({"G03", test.checks[3] ? "pass" : "fail",
                "Three nonblank samples and changing image", "GLES pixel readback from the image panel"});
            app.suite->record({"G04", test.checks[1] ? "pass" : "fail",
                "Measure a complete cycle", std::to_string(test.intervals.size()) + " intervals, " +
                std::to_string(test.fps) + " fps, median " + std::to_string(test.median) +
                " ms, p95 " + std::to_string(test.p95) + " ms, " + std::to_string(test.slowFrames()) + " over 16.67 ms"});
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
        char metrics[256] = {};
        unsigned good = 0, failed = 0, blocked = 0;
        for (const auto &row : app.suite->snapshot()) {
            good += row.status == "pass";
            failed += row.status == "fail";
            blocked += row.status == "blocked";
        }
        const bool busy = test.running || app.suite->running();
        if (test.done) {
            std::snprintf(metrics, sizeof(metrics),
                "%u passed   %u failed   %u blocked   %u pending\n%.1f FPS   Median %.2f ms   p95 %.2f ms",
                good, failed, blocked, 83-good-failed-blocked, test.fps, test.median, test.p95);
        } else {
            std::snprintf(metrics, sizeof(metrics), "%u / 83 decided   %u failed\n%s %.1f s    %.1f FPS",
                good+failed+blocked, failed, app.cancelled ? "Cancelled" : (busy ? "Measuring" : "Elapsed"),
                test.running ? now-test.start : now, app.fps);
        }
        const auto schedule = app.suite->schedule();
        const auto workers = schedule.workers ? std::to_string(schedule.workers) + " workers  /  " : "";
        std::string display = std::to_string(app.tally.count) + " / " + std::to_string(app.tally.limit)
            + "\n" + metrics + "\n" + workers + app.renderer + "\n" +
            (app.cancelled ? "cancelled" : busy ? "running" : test.done ? "done" : "idle");
        return env->NewStringUTF(display.c_str());
    } catch (const std::exception &error) { fail(env, error); return nullptr; }
}

extern "C" JNIEXPORT jbyteArray JNICALL
Java_org_orbitlab_android_MainActivity_results(JNIEnv *env, jclass) {
    if (!app.suite) return nullptr;
    try {
        const auto text = app.suite->json(app.trial.running || app.request);
        auto data = env->NewByteArray(jsize(text.size()));
        if (data) env->SetByteArrayRegion(data, 0, jsize(text.size()),
            reinterpret_cast<const jbyte *>(text.data()));
        return data;
    } catch (const std::exception &error) { fail(env, error); return nullptr; }
}
