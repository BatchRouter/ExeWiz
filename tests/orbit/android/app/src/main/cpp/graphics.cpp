#include "graphics.hpp"
#include <algorithm>
#include <android/log.h>
#include <memory>
#include <stdexcept>

namespace orbit {
std::string readAsset(AAssetManager *assets, const char *path) {
    std::unique_ptr<AAsset, decltype(&AAsset_close)> file(
        AAssetManager_open(assets, path, AASSET_MODE_BUFFER), AAsset_close);
    if (!file) throw std::runtime_error(std::string("Missing asset: ") + path);
    const auto size = AAsset_getLength(file.get());
    const auto bytes = static_cast<const char *>(AAsset_getBuffer(file.get()));
    if (size <= 0 || !bytes) throw std::runtime_error(std::string("Empty asset: ") + path);
    return {bytes, size_t(size)};
}

static GLuint compile(GLenum type, const std::string &text) {
    GLuint shader = glCreateShader(type);
    const char *source = text.c_str();
    glShaderSource(shader, 1, &source, nullptr);
    glCompileShader(shader);
    GLint ok = 0;
    glGetShaderiv(shader, GL_COMPILE_STATUS, &ok);
    if (!ok) {
        char log[1024] = {};
        glGetShaderInfoLog(shader, sizeof(log), nullptr, log);
        glDeleteShader(shader);
        throw std::runtime_error(std::string("Shader compile failed: ") + log);
    }
    return shader;
}

static GLuint program(AAssetManager *assets, const char *vertexFile, const char *fragment) {
    const auto vertex = compile(GL_VERTEX_SHADER, readAsset(assets, vertexFile));
    const auto pixel = compile(GL_FRAGMENT_SHADER, readAsset(assets, fragment));
    const auto id = glCreateProgram();
    glAttachShader(id, vertex);
    glAttachShader(id, pixel);
    glDeleteShader(vertex);
    glDeleteShader(pixel);
    glLinkProgram(id);
    GLint linked = 0;
    glGetProgramiv(id, GL_LINK_STATUS, &linked);
    if (!linked) {
        char log[1024] = {};
        glGetProgramInfoLog(id, sizeof(log), nullptr, log);
        glDeleteProgram(id);
        throw std::runtime_error(std::string("Shader link failed: ") + log);
    }
    return id;
}

// Use real vertex buffers. Some GLES translators drop draws without enabled attributes.
static GLuint uploadMesh() {
    struct Vertex { float position[3], normal[3]; };
    std::vector<Vertex> vertices;
    std::vector<GLushort> indices;
    for (int face = 0; face < 6; ++face) {
        const int axis = face / 2;
        for (int y = 0; y <= 32; ++y) {
            for (int x = 0; x <= 32; ++x) {
                Vertex v{};
                v.normal[axis] = v.position[axis] = face % 2 ? -1.f : 1.f;
                v.position[(axis + 1) % 3] = x / 16.f - 1.f;
                v.position[(axis + 2) % 3] = y / 16.f - 1.f;
                if (x != 32 && y != 32)
                    for (int d : {0, 1, 34, 0, 34, 33}) indices.push_back(GLushort(vertices.size() + d));
                vertices.push_back(v);
            }
        }
    }
    GLuint vao, buffers[2];
    glGenVertexArrays(1, &vao);
    glBindVertexArray(vao);
    glGenBuffers(2, buffers);
    glBindBuffer(GL_ARRAY_BUFFER, buffers[0]);
    glBufferData(GL_ARRAY_BUFFER, vertices.size() * sizeof(Vertex), vertices.data(), GL_STATIC_DRAW);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, sizeof(Vertex), nullptr);
    glEnableVertexAttribArray(1);
    glVertexAttribPointer(1, 3, GL_FLOAT, GL_FALSE, sizeof(Vertex),
                          reinterpret_cast<const void *>(3 * sizeof(float)));
    glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, buffers[1]);
    glBufferData(GL_ELEMENT_ARRAY_BUFFER, indices.size() * sizeof(GLushort), indices.data(), GL_STATIC_DRAW);
    glBindVertexArray(0);
    glBindBuffer(GL_ARRAY_BUFFER, 0);
    return vao;
}

void Scene::load(AAssetManager *assets, GLuint textureId) {
    texture = textureId;
    mesh = uploadMesh();
    shape = program(assets, "shape.vert", "shape.frag");
    planet = program(assets, "screen.vert", "planet.frag");
    motion = glGetUniformLocation(shape, "motion");
    const auto sampler = glGetUniformLocation(planet, "planet");
    if (motion < 0 || sampler < 0 || !glIsTexture(texture))
        throw std::runtime_error("Shader inputs or texture unavailable");
    glUseProgram(planet);
    glUniform1i(sampler, 0);
}

struct Region { int x, y, w, h; };

static std::uint64_t sample(Region box) {
    std::vector<unsigned char> data(size_t(box.w) * box.h * 4);
    glReadPixels(box.x, box.y, box.w, box.h, GL_RGBA, GL_UNSIGNED_BYTE, data.data());
    std::uint64_t sum = 0;
    for (size_t i = 0; i < data.size(); i += 4) {
        if (data[i] > 120 || data[i+1] > 100)
            sum += (i + 1) * std::uint64_t(data[i+1] + data[i+2]);
    }
    return sum;
}

void Scene::draw(int width, int height, Motion pose, Trial &trial, double now) const {
    // Keep the 3D viewport square and move the track beside it on wide displays.
    const bool wide = width > height;
    const int side = wide ? std::min(height, width * 2 / 3) : std::min(width, height * 2 / 3);
    const Region cube = wide ? Region{0, (height-side)/2, side, side}
                             : Region{(width-side)/2, height-side, side, side};
    const Region track = wide ? Region{side + 4, 0, width-side-4, height}
                              : Region{0, 0, width, height-side-4};
    if (side < 2 || track.w < 2 || track.h < 2) return;
    glClearColor(0.086f, 0.13f, 0.21f, 1);
    glClearDepthf(1.0f);
    glDepthMask(GL_TRUE);
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
    glEnable(GL_SCISSOR_TEST);
    glScissor(track.x, track.y, track.w, track.h);
    glClearColor(0.125f, 0.18f, 0.27f, 1);
    glClear(GL_COLOR_BUFFER_BIT);
    glDisable(GL_SCISSOR_TEST);
    const int size = std::max(1, std::min({width / 6, track.w / 2, track.h / 2}));
    glViewport(track.x + int(pose.x * (track.w-size)), track.y + int(pose.y * (track.h-size)), size, size);
    glUseProgram(planet);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, texture);
    // BitmapFactory supplies premultiplied RGBA pixels.
    glEnable(GL_BLEND);
    glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA);
    glDrawArrays(GL_TRIANGLES, 0, 3);
    glDisable(GL_BLEND);
    glEnable(GL_DEPTH_TEST);
    glDepthFunc(GL_LEQUAL);
    glDisable(GL_CULL_FACE);
    glViewport(cube.x, cube.y, side, side);
    glUseProgram(shape);
    glUniform2f(motion, pose.angle, pose.morph);
    glBindVertexArray(mesh);
    glDrawElements(GL_TRIANGLES, 6 * 32 * 32 * 6, GL_UNSIGNED_SHORT, nullptr);
    glBindVertexArray(0);
    glDisable(GL_DEPTH_TEST);
    if (trial.needsSample(now)) {
        GLubyte pixel[4]{};
        glReadPixels(cube.x + side / 2, cube.y + side / 2, 1, 1, GL_RGBA, GL_UNSIGNED_BYTE, pixel);
        __android_log_print(ANDROID_LOG_INFO, "OrbitLab", "ORBIT_CENTER rgb=%d,%d,%d angle=%.3f morph=%.3f",
                            pixel[0], pixel[1], pixel[2], pose.angle, pose.morph);
        const auto shapePixels = sample(cube), imagePixels = sample(track);
        trial.samples.push_back({shapePixels, imagePixels});
        __android_log_print(ANDROID_LOG_INFO, "OrbitLab",
            "ORBIT_SAMPLE t=%.3f size=%dx%d shape=%llu image=%llu",
            now - trial.start, width, height,
            static_cast<unsigned long long>(shapePixels), static_cast<unsigned long long>(imagePixels));
    }
    if (glGetError() != GL_NO_ERROR) throw std::runtime_error("OpenGL ES draw or readback failed");
}
}
