#include "check.hpp"
#include <GLES3/gl3.h>
#include <array>

namespace orbit {
namespace {
// Called after the scene draw, on texture unit zero with blending and depth disabled.
struct Target {
    GLint viewport[4]{}, program{}, texture{}, draw{}, read{};
    GLboolean dither = glIsEnabled(GL_DITHER);
    GLuint fbo{}, textures[2]{};
    Target() {
        glGetIntegerv(GL_VIEWPORT, viewport);
        glGetIntegerv(GL_CURRENT_PROGRAM, &program);
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &texture);
        glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING, &draw);
        glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING, &read);
        glGenFramebuffers(1, &fbo);
        glGenTextures(2, textures);
    }
    ~Target() {
        glBindFramebuffer(GL_DRAW_FRAMEBUFFER, draw);
        glBindFramebuffer(GL_READ_FRAMEBUFFER, read);
        glUseProgram(program);
        glBindTexture(GL_TEXTURE_2D, texture);
        glViewport(viewport[0], viewport[1], viewport[2], viewport[3]);
        if (dither) glEnable(GL_DITHER);
        glDeleteTextures(2, textures);
        glDeleteFramebuffers(1, &fbo);
    }
};
}

Check checkGlesDrawing(GLuint planet) {
    Check row{"G10", "fail", "Native GLES draw, exact 7 x 5 readback and stale-frame rejection", ""};
    constexpr int width = 7, height = 5;
    Target target;
    glDisable(GL_DITHER);
    glUseProgram(planet);
    glViewport(0, 0, width, height);
    glBindFramebuffer(GL_FRAMEBUFFER, target.fbo);
    glBindTexture(GL_TEXTURE_2D, target.textures[0]);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, width, height, 0, GL_RGBA, GL_UNSIGNED_BYTE, nullptr);
    glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, target.textures[0], 0);
    if (glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE) {
        row.observed = "Incomplete RGBA8 framebuffer";
        return row;
    }
    glBindTexture(GL_TEXTURE_2D, target.textures[1]);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
    std::array<GLubyte, width*height*4> source{}, expected{}, actual{};
    for (unsigned pass = 0; pass < 2; ++pass) {
        for (unsigned i = 0; i < source.size(); ++i) {
            source[i] = static_cast<GLubyte>(i*73 + pass*137 + 31);
            // The planet shader converts top-down texture rows to GL coordinates.
            const auto pitch = width*4;
            expected[(height-1-i/pitch)*pitch + i%pitch] = source[i];
        }
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, width, height, 0, GL_RGBA, GL_UNSIGNED_BYTE, source.data());
        if (pass) {
            glReadPixels(0, 0, width, height, GL_RGBA, GL_UNSIGNED_BYTE, actual.data());
            if (actual == expected) {
                row.observed = "Readback matched before the second draw";
                return row;
            }
        }
        glDrawArrays(GL_TRIANGLES, 0, 3);
        glReadPixels(0, 0, width, height, GL_RGBA, GL_UNSIGNED_BYTE, actual.data());
        if (glGetError() != GL_NO_ERROR || actual != expected) {
            row.observed = "GLES pixel mismatch on draw " + std::to_string(pass + 1);
            return row;
        }
    }
    row.status = "pass";
    row.observed = "Two native GLES draws matched 280 bytes, stale frame rejected";
    return row;
}
}
