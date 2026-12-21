#include "geometry.hpp"
#include "graphics.hpp"
#include <rlgl.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <fstream>
#include <iostream>
#include <stdexcept>

namespace {
// Dyadic steps produce exactly matching coordinates on both sides of every
// seam. Keep normals separate so no triangle or lighting gradient spans a fold.
Mesh cubeMesh(bool damaged = false) {
    constexpr int divisions = 32, row = divisions + 1;
    Mesh mesh{};
    mesh.vertexCount = 6 * row * row;
    mesh.triangleCount = 12 * divisions * divisions;
    mesh.vertices = static_cast<float *>(MemAlloc(mesh.vertexCount * 3 * sizeof(float)));
    mesh.normals = static_cast<float *>(MemAlloc(mesh.vertexCount * 3 * sizeof(float)));
    mesh.indices = static_cast<unsigned short *>(MemAlloc(mesh.triangleCount * 3 * sizeof(unsigned short)));
    if (!mesh.vertices || !mesh.normals || !mesh.indices) {
        MemFree(mesh.vertices);
        MemFree(mesh.normals);
        MemFree(mesh.indices);
        throw std::bad_alloc();
    }
    int index = 0;
    for (int face = 0; face < 6; ++face) {
        const int axis = face / 2, u = (axis+1)%3, v = (axis+2)%3;
        const float side = face%2 ? 1.f : -1.f;
        for (int j = 0; j <= divisions; ++j) {
            for (int i = 0; i <= divisions; ++i) {
                const int start = face*row*row + j*row + i;
                float *point = mesh.vertices + 3*start;
                point[axis] = side;
                point[u] = 2.f*i/divisions - 1;
                point[v] = side*(2.f*j/divisions - 1);
                // Negative control: deliberately pull alternate +Z seam vertices
                // inward. The reference readback must reject the resulting teeth.
                if (damaged && face == 5 && i == divisions && j%2) point[u] -= 0.24f;
                float *normal = mesh.normals + 3*start;
                normal[axis] = side;
                normal[u] = normal[v] = 0;
                if (i == divisions || j == divisions) continue;
                for (int offset : {0, 1, row, 1, row+1, row})
                    mesh.indices[index++] = static_cast<unsigned short>(start + offset);
            }
        }
    }
    UploadMesh(&mesh, false);
    return mesh;
}

using Vec = std::array<double,3>;
Vec rotate(Vec p, double yaw, double pitch) {
    const double x = p[0]*std::cos(yaw) + p[2]*std::sin(yaw);
    const double z = p[2]*std::cos(yaw) - p[0]*std::sin(yaw);
    return {x, p[1]*std::cos(pitch)+z*std::sin(pitch), z*std::cos(pitch)-p[1]*std::sin(pitch)};
}

double dot(Vec a, Vec b) { return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]; }
Vec unit(Vec v) {
    const double len = std::sqrt(dot(v,v));
    return {v[0]/len,v[1]/len,v[2]/len};
}

// An analytic orthographic ray/box intersection is independent of the mesh.
// Its nearest plane also gives the expected geometric normal for each pixel.
bool hit(double x, double y, bool sphere, Vec &normal) {
    if (sphere) {
        const double z2 = 1-x*x-y*y;
        if (z2 < 0) return false;
        normal = {x, y, std::sqrt(z2)};
        return true;
    }
    static const Vec axes[] = {rotate({1,0,0},.65,.46), rotate({0,1,0},.65,.46),
                               rotate({0,0,1},.65,.46)};
    double back = -10, front = 10;
    for (auto axis : axes) {
        const double sign = axis[2] > 0 ? 1 : -1;
        const double offset = axis[0]*x + axis[1]*y;
        back = std::max(back,(-sign-offset)/axis[2]);
        const double nearZ = (sign-offset)/axis[2];
        if (nearZ < front) {
            front = nearZ;
            normal = {sign*axis[0],sign*axis[1],sign*axis[2]};
        }
    }
    return front >= back;
}

bool shaded(Color actual, Vec n, double y) {
    static const Vec light = unit({-.7,1.,.6});
    static const Vec half = unit({light[0],light[1],light[2]+1});
    const double diffuse = .5 + .65*std::max(0.,dot(n,light));
    const double shine = .3*std::pow(std::max(0.,dot(n,half)),24);
    const double rim = std::pow(1-std::abs(n[2]),2);
    const double weight = .52 + .35*y;
    const Vec base{.28,.17,.65}, bright{.39,.90,1}, edge{.21,.25,.31};
    const int rgb[] = {actual.r,actual.g,actual.b};
    for (int i = 0; i < 3; ++i) {
        double expected = (base[i]+(bright[i]-base[i])*weight)*diffuse + edge[i]*rim + shine;
        if (std::abs(rgb[i]-255*std::clamp(expected,0.,1.)) > 12) return false;
    }
    return true;
}

constexpr int resolution = 384;
struct Comparison {
    int missing = 0, extra = 0, lighting = 0, foreground = 0;
    bool ok() const {
        // Allow subpixel rasterization at silhouettes, not a row of torn triangles.
        return foreground > 30000 && missing + extra < 100 && lighting < 100;
    }
};

Comparison compare(Image image, bool sphere) {
    Comparison score;
    for (int y = 0; y < resolution; ++y) {
        for (int x = 0; x < resolution; ++x) {
            const double px = (x+.5-resolution/2) / (resolution*.275);
            const double py = (resolution/2-y-.5) / (resolution*.275);
            Vec normal{};
            bool expected = hit(px,py,sphere,normal);
            Color actual = GetImageColor(image,x,y);
            bool filled = actual.r || actual.g || actual.b;
            if (expected) ++score.foreground;
            if (expected && !filled) ++score.missing;
            if (!expected && filled) ++score.extra;
            if (expected && filled && !shaded(actual,normal,py)) ++score.lighting;
        }
    }
    return score;
}

}

void savePng(Image image, const std::filesystem::path &file) {
    int size = 0;
    auto bytes = ExportImageToMemory(image, ".png", &size);
    if (!bytes || size <= 0) throw std::runtime_error("PNG export failed");
    std::ofstream out(file,std::ios::binary);
    out.write(reinterpret_cast<const char *>(bytes),size);
    MemFree(bytes);
    out.close();
    if (!out) throw std::runtime_error("Cannot save render evidence");
}

Shape::Shape(const std::filesystem::path &assets)
    : shader(LoadShaderFromMemory(readAsset(assets/"orbit.vs").c_str(),readAsset(assets/"orbit.fs").c_str())),
      model(LoadModelFromMesh(cubeMesh())),
      layout(GetShaderLocation(shader,"layoutBox")), motion(GetShaderLocation(shader,"motion")),
      highlight(GetShaderLocation(shader,"highlight")) {
    if (!IsModelValid(model) || !IsShaderValid(shader) || shader.id == rlGetShaderIdDefault()
        || layout < 0 || motion < 0 || highlight < 0 || GetShaderLocationAttrib(shader,"vertexNormal") < 0)
        throw std::runtime_error("Invalid cube mesh or shader");
}
Shape::~Shape() { UnloadModel(model); UnloadShader(shader); }

void Shape::render(Model target, orbit::Motion pose, Rectangle bounds, int w, int h) const {
    const float size = std::min(bounds.width,bounds.height)*.55f;
    const Vector4 clip{(2*bounds.x+bounds.width)/w-1,1-(2*bounds.y+bounds.height)/h,size/w,size/h};
    const Vector2 phase{pose.angle,pose.morph};
    const Vector3 color{.39f,.90f,1};
    SetShaderValue(shader,layout,&clip,SHADER_UNIFORM_VEC4);
    SetShaderValue(shader,motion,&phase,SHADER_UNIFORM_VEC2);
    SetShaderValue(shader,highlight,&color,SHADER_UNIFORM_VEC3);
    target.materials[0].shader = shader;
    BeginMode3D({{0,0,5},{0,0,0},{0,1,0},45,CAMERA_PERSPECTIVE});
    DrawModel(target,{0,0,0},1,WHITE);
    EndMode3D();
}

void Shape::draw(orbit::Motion pose, Rectangle bounds, int width, int height) const {
    render(model,pose,bounds,width,height);
}

bool Shape::verify(const std::filesystem::path &evidence) const {
    if (!evidence.empty()) std::filesystem::create_directories(evidence);
    auto target = LoadRenderTexture(resolution,resolution);
    if (!IsRenderTextureValid(target)) throw std::runtime_error("Cannot allocate render check target");
    auto test = [&](Model subject, bool sphere, const char *name) {
        BeginTextureMode(target);
        ClearBackground(BLACK);
        render(subject,orbit::Motion::at(sphere ? 3. : 0.),{0,0,resolution,resolution},resolution,resolution);
        EndTextureMode();
        Image image = LoadImageFromTexture(target.texture);
        if (!IsImageValid(image)) throw std::runtime_error("Cannot read back test frame");
        ImageFlipVertical(&image);
        const auto score = compare(image,sphere);
        std::cout << name << ": missing=" << score.missing << " extra=" << score.extra
                  << " shading=" << score.lighting << " reference=" << score.foreground << '\n';
        if (!evidence.empty()) savePng(image,evidence/name);
        UnloadImage(image);
        return score;
    };
    auto cube = test(model,false,"cube.png");
    auto sphere = test(model,true,"sphere.png");
    auto broken = LoadModelFromMesh(cubeMesh(true));
    auto control = test(broken,false,"damaged-seam.png");
    UnloadModel(broken);
    UnloadRenderTexture(target);
    return cube.ok() && sphere.ok() && !control.ok() && control.missing > 100;
}
