#include "graphics.hpp"
#include "diagnostics.hpp"
#include "geometry.hpp"
#include "dashboard.hpp"
#include "profile.hpp"
#include "presses.hpp"
#include <sstream>
#include <iomanip>
#include <algorithm>
#include <chrono>
#include <stdexcept>
#include "images.hpp"
#include <cmath>
#include <iostream>
#include <raylib.h>
#include <rlgl.h>
#include <vector>

namespace {
using orbit::Motion;
using orbit::Pixels;
constexpr Color bg{12,16,30,255}, tile{26,32,55,255}, active{152,208,255,255},
                text{239,243,255,255}, dim{174,185,217,255};

struct Window {
    Window() {
        SetConfigFlags(FLAG_WINDOW_RESIZABLE);
        InitWindow(1120,760,"Orbit Lab - C++");
        if (!IsWindowReady()) throw std::runtime_error("Cannot create OpenGL window");
        SetTargetFPS(0);  // Measure frame throughput without an application timer.
        SetWindowMinSize(1000,720);
    }
    ~Window() { CloseWindow(); }
};

Texture2D loadPlanet(const std::filesystem::path &asset) {
    if (std::filesystem::file_size(asset) > orbit::images::maxBytes)
        throw std::runtime_error("Planet image too large");
    const auto data = readAsset(asset);
    auto info = orbit::images::inspect(orbit::images::Format::png,
        reinterpret_cast<const unsigned char*>(data.data()), data.size());
    if (info.width != 64 || info.height != 64)
        throw std::runtime_error("Expected a 64 by 64 planet texture");
    Image image = LoadImageFromMemory(".png", reinterpret_cast<const unsigned char *>(data.data()),
                                      static_cast<int>(data.size()));
    if (!IsImageValid(image)) throw std::runtime_error("Invalid planet.png");
    Texture2D texture = LoadTextureFromImage(image);
    UnloadImage(image);
    return texture;
}

struct Scene {
    Texture2D planet;
    Shape shape;
    explicit Scene(const std::filesystem::path &assets)
        : planet(loadPlanet(assets/"planet.png")), shape(assets) {
        if (!IsTextureValid(planet) || planet.width != 64 || planet.height != 64)
            throw std::runtime_error("Invalid planet texture");
    }
    ~Scene() { UnloadTexture(planet); }

    void draw(Motion pose, Rectangle bounds, Rectangle track) {
        shape.draw(pose,bounds,GetScreenWidth(),GetScreenHeight());
        DrawTexture(planet,track.x+(track.width-64)*pose.x,track.y+(track.height-64)*pose.y,WHITE);
    }
};

bool button(Vector2 press, float x, float y, float width, const char *label, int key, bool primary=false) {
    Rectangle area{x,y,width,46};
    bool hover = CheckCollisionPointRec(GetMousePosition(),area);
    Color fill = primary ? active : Color{51,61,97,255};
    DrawRectangleRounded(area,0.35f,6,hover ? ColorBrightness(fill,0.2f) : fill);
    DrawText(label,x+(width-MeasureText(label,20))/2,y+13,20,primary ? bg : text);
    return IsKeyPressed(key) || CheckCollisionPointRec(press,area);
}

Pixels capture(Rectangle bounds, Rectangle track) {
    rlDrawRenderBatchActive();
    auto image = LoadImageFromScreen();
    if (!IsImageValid(image)) return {};
    auto signature = [image](Rectangle area) {
        unsigned long long sum = 0;
        for (int y=area.y; y<area.y+area.height; y+=4)
            for (int x=area.x; x<area.x+area.width; x+=4) {
                auto p = GetImageColor(image,x*image.width/GetScreenWidth(),y*image.height/GetScreenHeight());
                if (p.b > 100) sum += (x+4096*y)*static_cast<unsigned long long>(p.b);
            }
        return sum;
    };
    Pixels sample{signature(bounds),signature(track)};
    UnloadImage(image);
    return sample;
}

std::string glString(unsigned key) {
    using Function = const char *(*)(unsigned);
    auto getString = reinterpret_cast<Function>(rlGetProcAddress("glGetString"));
    const char *value = getString ? getString(key) : nullptr;
    return value ? value : "Unknown";
}
void recordFrames(orbit::Suite &suite, const Result &result, bool reference) {
    const auto &t = result.trial;
    suite.captureGraphics(t, result.renderer, result.glVersion);
    std::ostringstream metrics, shape, image;
    metrics << std::fixed << std::setprecision(2) << t.intervals.size() << " frames / "
            << t.last-t.start << " s, " << t.fps << " FPS, median " << t.median
            << " ms, p95 " << t.p95 << " ms, " << t.slowFrames() << " over 16.67 ms";
    shape << (reference ? "Cube and sphere matched, damaged seam rejected" : "Render reference failed")
          << ", " << t.samples.size() << " live readbacks";
    image << "64 x 64 PNG, " << t.samples.size() << " live readbacks";
    if (t.samples.size() == 3)
        image << ", positions " << (t.checks[3] ? "changed" : "unchanged");
    suite.record({"G02",t.checks[2] ? "pass" : "fail",
                  "Correct silhouette, normals and changing shape",shape.str()});
    suite.record({"G03",t.checks[3] ? "pass" : "fail",
                  "Decoded PNG changes position in the image panel",image.str()});
    suite.record({"G04",t.checks[1] ? "pass" : "fail",
                  "Valid intervals over at least six seconds",metrics.str()});
    std::cout << "C++ native | " << result.renderer << " | " << metrics.str()
              << " | " << t.passed << "/4 passed" << std::endl;
}
}

int run(const std::filesystem::path &assets, orbit::Tally tally, const Options &options,
        orbit::Suite &suite, Result &result) {
    using Clock = std::chrono::steady_clock;
    const auto setup = Clock::now();
    Window window;
    Presses presses;
    Scene scene(assets);
    const bool reference = scene.shape.verify(options.evidence);
    result.renderer = glString(0x1F01);
    result.glVersion = glString(0x1F02);
    for (auto part : {"llvmpipe", "softpipe", "SwiftShader", "GDI Generic", "Software Rasterizer"})
        if (result.renderer.find(part) != std::string::npos) result.software = true;
    auto &trial = result.trial;
    Dashboard dashboard;
    const auto ready = Clock::now();
    result.setupMs = std::chrono::duration<double, std::milli>(ready - setup).count();
    const bool automatic = options.smoke || options.full;
    Profile profile(tally, !automatic);
    int focus = -1;
    bool started = false, cancelled = false, diagnose = false, finalFrame = false;
    while (!WindowShouldClose()) {
        double now = std::chrono::duration<double>(Clock::now()-ready).count();
        float w=GetScreenWidth(), h=GetScreenHeight(), x=w-400;
        const int panelY = std::clamp(int(h*.57f),410,620);
        const Rectangle shape{28,84,x-48,panelY-100.f};
        const Rectangle track{x+20,295,332,panelY-328.f};
        const bool activeRun = trial.running || suite.running();
        const auto press = presses.next();
        BeginDrawing();
        ClearBackground(bg);
        DrawText("Orbit Lab",28,24,40,text);
        DrawText("C++   /   NATIVE",246,37,18,active);
        const auto schedule = suite.schedule();
        if (schedule.workers)
            DrawText(TextFormat("%u WORKER%s / %u CPU%s", schedule.workers, schedule.workers == 1 ? "" : "S",
                     schedule.cpus, schedule.cpus == 1 ? "" : "S"),422,38,16,dim);
        if (IsKeyPressed(KEY_TAB)) {
            const bool backwards = IsKeyDown(KEY_LEFT_SHIFT) || IsKeyDown(KEY_RIGHT_SHIFT);
            focus = focus < 0 ? (backwards ? 4 : 0) : (focus + (backwards ? 4 : 1)) % 5;
        }
        const auto control = [&](int id, float left, float y, float width,
                                 const char *label, int shortcut, bool primary=false) {
            const bool pressed = button(press,left,y,width,label,shortcut,primary);
            if (pressed) focus = id;
            if (focus != id || !IsWindowFocused()) return false;
            DrawRectangleLinesEx({left-3,y-3,width+6,52},2,Color{255,209,111,255});
            return pressed || IsKeyPressed(KEY_ENTER) || IsKeyPressed(KEY_SPACE);
        };
        if (control(3,w-372,22,126,"Export",KEY_E)) dashboard.exportReport(suite.json(trial.running),now);
        const bool pressed = control(4,w-226,22,198,activeRun ? "Cancel" : "Run all tests",KEY_T,true);
        if (activeRun && (pressed || IsKeyPressed(KEY_C))) {
            suite.cancel();
            trial = {};
            cancelled = true;
            diagnose = false;
        } else if (!activeRun && !finalFrame && (pressed || ((automatic || options.watch) && !started && now>.3))) {
            if (!options.smoke) suite.start(options.seed, options.selection, options.jobs);
            suite.record({"G01","pass","Vertex and fragment shaders compile and link",
                          result.renderer + " / " + result.glVersion});
            trial.begin(now);
            diagnose = !options.smoke;
            started = true;
            cancelled = false;
        }
        DrawRectangleRounded(shape,.05f,8,tile);
        DrawRectangleRounded({x,84,372,148},.12f,8,tile);
        DrawRectangleRounded({x,248,372,panelY-264.f},.12f,8,tile);
        DrawText("TALLY",x+20,105,18,dim);
        DrawText(TextFormat("%d / %d",tally.count,tally.limit),x+118,99,36,text);
        if (!automatic && !profile.canSave())
            DrawText("Unsaved",x+20,127,15,Color{255,209,111,255});
        const int before = tally.count;
        if (control(0,x+20,151,102,"Add",KEY_RIGHT)) tally.change(1);
        if (control(1,x+135,151,102,"Undo",KEY_LEFT)) tally.change(-1);
        if (control(2,x+250,151,102,"Reset",KEY_R)) tally.change(0);
        if (before != tally.count) profile.store(tally.count);
        DrawText("Right",x+48,203,15,dim);
        DrawText("Left",x+170,203,15,dim);
        DrawText("R",x+296,203,15,dim);
        DrawText("MOTION",x+20,264,17,dim);
        const Motion pose = Motion::at(now);
        scene.draw(pose,shape,track);
        if (trial.needsSample(now)) trial.samples.push_back(capture(shape,track));
        const bool measuring = trial.running;
        trial.update(now);
        if (measuring && trial.done) {
            if (!reference && trial.checks[2]) {
                trial.checks[2] = false;
                --trial.passed;
            }
            recordFrames(suite,result,reference);
        }
        DrawText(TextFormat("MORPH   %.0f%%",pose.morph*100),48,104,17,active);
        DrawText(TextFormat("%.1f s   /   %d FPS   /   UNCAPPED",now,GetFPS()),48,panelY-55,17,dim);
        dashboard.draw(suite,panelY,result,now,cancelled,press);
        if (finalFrame && !options.evidence.empty()) {
            // Capture only this application's framebuffer after diagnostics have updated the rows.
            rlDrawRenderBatchActive();
            auto image = LoadImageFromScreen();
            if (!IsImageValid(image)) throw std::runtime_error("Cannot read the results frame");
            try { savePng(image,options.evidence/"results.png"); }
            catch (...) { UnloadImage(image); throw; }
            UnloadImage(image);
        }
        EndDrawing();
        if (finalFrame) return suiteStatus(suite);
        if (diagnose && trial.done && !suite.running()) {
            diagnose = false;
            const auto check = [&](const char *id, auto fn) {
                if (!options.selection.empty() && options.selection != id) return;
                try {
                    suite.record(fn());
                } catch (const std::exception &e) {
                    suite.record({id,"fail",std::string(orbit::title(id)),e.what()});
                }
            };
            check("G06",checkPng);
            check("G07",[&]{ return checkPipeline(reference,result.software,options.evidence); });
            check("G09",checkFormats);
            check("G10",[&]{ return checkContext(scene.planet.id); });
            dashboard.focusResult(suite);
            if (automatic) {
                finalFrame = true;
                continue;
            }
        }
        if (automatic && cancelled) return 4;
        if (options.smoke && trial.done) return trial.passed == 4 ? 0 : 1;
        if (automatic && now > 90) {
            suite.cancel();
            return 5;
        }
    }
    if (trial.running || suite.running()) suite.cancel();
    return automatic ? 4 : 0;
}
