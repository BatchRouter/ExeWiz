#include "graphics.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <iostream>
#include <raylib.h>
#include <rlgl.h>
#include <vector>

namespace {
constexpr Color bg{12,16,30,255}, tile{26,32,55,255}, active{152,208,255,255},
                text{239,243,255,255}, dim{174,185,217,255};

struct Window {
    Window() {
        SetConfigFlags(FLAG_WINDOW_RESIZABLE | FLAG_MSAA_4X_HINT);
        InitWindow(1120,760,"Orbit Lab - C++");
        SetTargetFPS(60);
        SetWindowMinSize(920,660);
    }
    ~Window() { CloseWindow(); }
};

struct Scene {
    Texture2D planet;
    Shader shader;
    Model mesh;
    int layout, motion, highlight;

    explicit Scene(const std::filesystem::path &assets)
        : planet(LoadTexture((assets/"planet.png").string().c_str())),
          shader(LoadShader((assets/"orbit.vs").string().c_str(), (assets/"orbit.fs").string().c_str())),
          mesh(LoadModelFromMesh(GenMeshSphere(1,72,96))),
          layout(GetShaderLocation(shader,"layoutBox")), motion(GetShaderLocation(shader,"motion")),
          highlight(GetShaderLocation(shader,"highlight")) {}
    ~Scene() {
        UnloadModel(mesh);
        UnloadShader(shader);
        UnloadTexture(planet);
    }
    bool ready() const {
        return IsTextureValid(planet) && planet.width == 64 && planet.height == 64 && IsModelValid(mesh)
            && IsShaderValid(shader) && shader.id != rlGetShaderIdDefault() && layout >= 0 && motion >= 0 && highlight >= 0;
    }
    void draw(Motion pose, Rectangle bounds, Rectangle track) {
        float w = GetScreenWidth(), h = GetScreenHeight();
        float size = std::min(bounds.width,bounds.height)*0.55f;
        Vector4 clip{(2*bounds.x+bounds.width)/w-1,1-(2*bounds.y+bounds.height)/h,size/w,size/h};
        Vector2 phase{pose.angle,pose.morph};
        SetShaderValue(shader, layout, &clip, SHADER_UNIFORM_VEC4);
        SetShaderValue(shader, motion, &phase, SHADER_UNIFORM_VEC2);
        const Vector3 color{0.39f,0.90f,1.0f};
        SetShaderValue(shader, highlight, &color, SHADER_UNIFORM_VEC3);
        mesh.materials[0].shader = shader;
        BeginMode3D({{0,0,5},{0,0,0},{0,1,0},45,CAMERA_PERSPECTIVE});
        DrawModel(mesh,{0,0,0},1,WHITE);
        EndMode3D();
        DrawTexture(planet,track.x+(track.width-64)*pose.x,track.y+(track.height-64)*pose.y,WHITE);
    }
};

bool button(float x, float y, float width, const char *label, int key, bool primary=false) {
    Rectangle area{x,y,width,46};
    bool hover = CheckCollisionPointRec(GetMousePosition(),area);
    Color fill = primary ? active : Color{51,61,97,255};
    DrawRectangleRounded(area,0.35f,6,hover ? ColorBrightness(fill,0.2f) : fill);
    DrawText(label,x+(width-MeasureText(label,20))/2,y+13,20,primary ? bg : text);
    return IsKeyPressed(key) || (hover && IsMouseButtonPressed(MOUSE_BUTTON_LEFT));
}

using Sample = std::array<unsigned long long,2>;
Sample capture(Rectangle bounds, Rectangle track) {
    rlDrawRenderBatchActive();
    auto image = LoadImageFromScreen();
    auto signature = [image](Rectangle area) {
        unsigned long long sum = 0;
        for (int y=area.y; y<area.y+area.height; y+=4)
            for (int x=area.x; x<area.x+area.width; x+=4) {
                auto p = GetImageColor(image,x*image.width/GetScreenWidth(),y*image.height/GetScreenHeight());
                if (p.b > 100) sum += (x+4096*y)*static_cast<unsigned long long>(p.b);
            }
        return sum;
    };
    Sample sample{signature(bounds),signature(track)};
    UnloadImage(image);
    return sample;
}

class Trial {
    std::vector<double> intervals;
    std::optional<Sample> first;
    double start=0, last=0;
public:
    bool running=false, done=false;
    int passed=0;
    double fps=0, median=0, p95=0;
    void begin(double now) {
        *this = Trial{};
        start = last = now;
        running = true;
    }
    void update(double now, Rectangle bounds, Rectangle track) {
        if (!running) return;
        if (now > last) intervals.push_back((now-last)*1000);
        if (!first) first = capture(bounds,track);
        else if (last-start < 2.5 && now-start >= 2.5) {
            auto next = capture(bounds,track);
            for (int i=0; i<2; ++i)
                if (next[i] && (*first)[i] && next[i] != (*first)[i]) ++passed;
        }
        last = now;
        if (now-start < 6 || intervals.empty()) return;
        std::sort(intervals.begin(),intervals.end());
        auto n = intervals.size();
        fps = n/(now-start);
        median = intervals[(n-1)/2];
        p95 = intervals[(95*n-1)/100];
        passed += verify_model() + (n>1 && median>0 && p95>=median);
        running = false;
        done = true;
        std::cout << "C++ native | " << now-start << " s | " << n << " frames | " << fps
                  << " FPS | median " << median << " ms | p95 " << p95 << " ms | " << passed << "/4 passed\n";
    }
};
}

int run(const std::filesystem::path &assets, Tally &tally, bool check) {
    Window window;
    if (!IsWindowReady()) return 2;
    Scene scene(assets);
    if (!scene.ready()) {
        std::cerr << "Orbit shader, mesh or image failed to load\n";
        return 2;
    }
    auto getString = reinterpret_cast<const char *(*)(unsigned)>(rlGetProcAddress("glGetString"));
    std::string renderer = getString ? getString(0x1F01) : "Unknown driver";
    if (renderer.find("llvmpipe") != std::string::npos || renderer.find("softpipe") != std::string::npos)
        renderer += " (software)";
    Trial trial;
    const double ready = GetTime();
    while (!WindowShouldClose()) {
        double now = GetTime()-ready;
        float w=GetScreenWidth(), h=GetScreenHeight(), x=w-400;
        Rectangle shape{32,92,x-52,h-194}, track{x+16,350,352,h-470};
        BeginDrawing();
        ClearBackground(bg);
        DrawText("Orbit Lab",32,26,40,text);
        DrawText("C++   /   NATIVE",246,39,18,active);
        bool clicked = button(w-226,24,194,trial.running ? "Measuring..." : "Run all tests",KEY_T,true);
        if (!trial.running && (clicked || (check && !trial.done && now>0.3))) trial.begin(now);
        DrawRectangleRounded(shape,0.05f,8,tile);
        DrawRectangleRounded({x,92,368,180},0.12f,8,tile);
        DrawRectangleRounded({x,292,368,h-394},0.09f,8,tile);
        DrawText("TALLY",x+20,112,18,dim);
        DrawText(TextFormat("%d / %d",tally.value(),tally.limit()),x+20,142,42,text);
        if (button(x+20,205,102,"Add",KEY_RIGHT)) tally.add();
        if (button(x+133,205,102,"Undo",KEY_LEFT)) tally.undo();
        if (button(x+246,205,102,"Reset",KEY_R)) tally.reset();
        DrawText("MOTION",x+20,314,18,dim);
        Motion pose(now);
        scene.draw(pose,shape,track);
        trial.update(now,shape,track);
        DrawText(TextFormat("MORPH   %.0f%%",pose.morph*100),52,114,18,active);
        DrawText(TextFormat("%.1f s   /   %d FPS",now,GetFPS()),52,h-146,20,dim);
        DrawText(TextFormat("OpenGL    %s",renderer.c_str()),32,h-76,18,dim);
        DrawText(trial.done ? TextFormat("%.1f FPS   Median %.2f ms   p95 %.2f ms",trial.fps,trial.median,trial.p95)
                            : "Right to add    Left to undo    R to reset    T to test",32,h-43,20,text);
        DrawText(TextFormat("%d passed   %d failed   %d untested",trial.done ? trial.passed : 0,
                            trial.done ? 4-trial.passed : 0,trial.done ? 0 : 4),x,h-43,20,
                 trial.done && trial.passed != 4 ? ORANGE : active);
        EndDrawing();
        if (check && trial.done) break;
    }
    return check && (!trial.done || trial.passed != 4);
}
