#include "diagnostics.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <fstream>
#include <raylib.h>
#include <stdexcept>

namespace {
constexpr Color clearColor{15,25,40,255}, farColor{35,70,120,255}, nearColor{195,80,40,255};
constexpr std::array<Color,4> pattern{{{240,45,20,255},{32,207,80,128},{60,97,240,64},{185,15,250,0}}};

Color blend(Color src, Color dst) {
    const auto channel = [a=src.a](int x,int y) {
        return static_cast<unsigned char>((x*a+y*(255-a)+127)/255);
    };
    return {channel(src.r,dst.r),channel(src.g,dst.g),channel(src.b,dst.b),channel(src.a,dst.a)};
}

bool close(Color actual, Color expected) {
    return std::abs(actual.r-expected.r)<=2 && std::abs(actual.g-expected.g)<=2
        && std::abs(actual.b-expected.b)<=2 && std::abs(actual.a-expected.a)<=2;
}

// Compare the whole target rather than isolated samples. Draw the far box last
// so missing depth testing would replace the near box even beneath the texture.
int targetErrors(int w, int h, bool disableClip, const std::filesystem::path &evidence) {
    auto target = LoadRenderTexture(w,h);
    if (!IsRenderTextureValid(target)) throw std::runtime_error("Render target allocation failed");
    auto pixels = pattern;
    Texture2D texture = LoadTextureFromImage({pixels.data(),2,2,1,PIXELFORMAT_UNCOMPRESSED_R8G8B8A8});
    if (!IsTextureValid(texture)) {
        UnloadRenderTexture(target);
        throw std::runtime_error("Texture upload failed");
    }
    SetTextureFilter(texture,TEXTURE_FILTER_POINT);
    BeginTextureMode(target);
    ClearBackground(clearColor);
    BeginMode3D({{0,0,8},{0,0,0},{0,1,0},float(h),CAMERA_ORTHOGRAPHIC});
    DrawCube({0,0,2},w/2.f,h/2.f,1,nearColor);
    DrawCube({0,0,0},3*w/4.f,3*h/4.f,1,farColor);
    EndMode3D();
    DrawRectangle(w/8,5*h/8,w/4,h/8,BLACK);
    DrawRectangle(w/8,3*h/4,w/4,h/8,WHITE);
    if (!disableClip) BeginScissorMode(w/8,h/8,5*w/8,3*h/4);
    DrawTexturePro(texture,{0,0,2,2},{0,0,float(w),float(h)},{0,0},0,WHITE);
    if (!disableClip) EndScissorMode();
    EndTextureMode();
    auto image = LoadImageFromTexture(target.texture);
    UnloadTexture(texture);
    UnloadRenderTexture(target);
    if (!IsImageValid(image)) throw std::runtime_error("Readback unavailable");
    ImageFlipVertical(&image);
    int errors = 0;
    for (int y=0; y<h; ++y) {
        for (int x=0; x<w; ++x) {
            Color expected = clearColor;
            if (x>=w/8 && x<7*w/8 && y>=h/8 && y<7*h/8) expected = farColor;
            if (x>=w/4 && x<3*w/4 && y>=h/4 && y<3*h/4) expected = nearColor;
            if (x>=w/8 && x<3*w/8 && y>=5*h/8 && y<7*h/8)
                expected = y<3*h/4 ? BLACK : WHITE;
            if (x>=w/8 && x<3*w/4 && y>=h/8 && y<7*h/8)
                expected = blend(pattern[(y>=h/2)*2+(x>=w/2)],expected);
            if (!close(GetImageColor(image,x,y),expected)) ++errors;
        }
    }
    if (!evidence.empty()) {
        auto path = evidence / ((disableClip ? "unclipped-" : "pipeline-") + std::to_string(w) + ".png");
        int length = 0;
        auto data = ExportImageToMemory(image,".png",&length);
        std::ofstream out(path,std::ios::binary);
        if (data) out.write(reinterpret_cast<const char *>(data),length);
        out.close();
        MemFree(data);
        if (!out || !length) {
            UnloadImage(image);
            throw std::runtime_error("Could not save pipeline evidence");
        }
    }
    UnloadImage(image);
    return errors;
}
}

orbit::Check checkPipeline(bool shapeMatched, bool software, const std::filesystem::path &evidence) {
    orbit::Check row{"G07","fail","Render targets, depth, texture, alpha, clipping and shader oracle",""};
    const int first = targetErrors(96,64,false,evidence);
    const int resized = targetErrors(128,96,false,evidence);
    const int control = targetErrors(96,64,true,evidence);
    row.observed = std::to_string(first+resized) + "/18432 pixel errors, "
        + std::to_string(control) + " without clipping";
    if (!shapeMatched) row.observed += ". Shape reference failed";
    else if (!first && !resized && control>100) {
        row.status = software ? "blocked" : "pass";
        if (software) row.observed += ". Software OpenGL only, physical GPU required";
    }
    return row;
}
