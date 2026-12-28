#pragma once
#include "model.hpp"
#include <GLES3/gl3.h>
#include <android/asset_manager.h>
#include <string>

namespace orbit {
std::string readAsset(AAssetManager *assets, const char *path);

class Scene {
    GLuint shape = 0, planet = 0, texture = 0, mesh = 0;
    GLint motion = -1;
public:
    GLuint planetProgram() const { return planet; }
    void load(AAssetManager *assets, GLuint textureId);
    void draw(int width, int height, Motion pose, Trial &trial, double now) const;
};
}
