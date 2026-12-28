#include "diagnostics.hpp"
#define GLFW_INCLUDE_NONE
#include <GLFW/glfw3.h>
#include <external/glad.h>
#include <array>
#include <cstdint>
#include <stdexcept>

namespace {
// Resolve entry points against the current context without replacing raylib's
// table. Some platforms can give different addresses for the two contexts.
template<class T> T entry(const char *name) {
    auto address = glfwGetProcAddress(name);
    if (!address) throw std::runtime_error(std::string("No OpenGL entry point for ")+name);
    return reinterpret_cast<T>(address);
}
#define ORBIT_GL(name) entry<decltype(name)>(#name)

struct Context {
    GLFWwindow *previous, *window;
    ~Context() {
        glfwMakeContextCurrent(previous);
        if (window) glfwDestroyWindow(window);
    }
};

GLuint compile(GLenum type, const char *source) {
    GLuint shader = ORBIT_GL(glCreateShader)(type);
    ORBIT_GL(glShaderSource)(shader,1,&source,nullptr);
    ORBIT_GL(glCompileShader)(shader);
    GLint ok = 0;
    ORBIT_GL(glGetShaderiv)(shader,GL_COMPILE_STATUS,&ok);
    if (!ok) throw std::runtime_error("Independent shader compile failed");
    return shader;
}

void drawTriangle() {
    auto vertex = compile(GL_VERTEX_SHADER,R"(#version 330 core
        void main() {
            vec2 p = vec2((gl_VertexID & 1)*4,(gl_VertexID & 2)*2);
            gl_Position = vec4(p-1.0,0.0,1.0);
        })");
    auto fragment = compile(GL_FRAGMENT_SHADER,R"(#version 330 core
        uniform sampler2D tex;
        out vec4 color;
        void main() { color = texture(tex,gl_FragCoord.xy / vec2(7.0,5.0)); })");
    GLuint program = ORBIT_GL(glCreateProgram)();
    ORBIT_GL(glAttachShader)(program,vertex);
    ORBIT_GL(glAttachShader)(program,fragment);
    ORBIT_GL(glLinkProgram)(program);
    GLint linked = 0;
    ORBIT_GL(glGetProgramiv)(program,GL_LINK_STATUS,&linked);
    if (!linked) throw std::runtime_error("Independent program link failed");
    ORBIT_GL(glDeleteShader)(vertex);
    ORBIT_GL(glDeleteShader)(fragment);
    ORBIT_GL(glUseProgram)(program);

    GLuint vao = 0, tex = 0;
    ORBIT_GL(glGenVertexArrays)(1,&vao);
    ORBIT_GL(glBindVertexArray)(vao);
    constexpr int width=7, height=5;
    GLuint target = 0, fbo = 0;
    ORBIT_GL(glGenFramebuffers)(1,&fbo);
    ORBIT_GL(glBindFramebuffer)(GL_FRAMEBUFFER,fbo);
    ORBIT_GL(glGenTextures)(1,&target);
    ORBIT_GL(glBindTexture)(GL_TEXTURE_2D,target);
    ORBIT_GL(glTexImage2D)(GL_TEXTURE_2D,0,GL_RGBA8,width,height,0,GL_RGBA,GL_UNSIGNED_BYTE,nullptr);
    ORBIT_GL(glFramebufferTexture2D)(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,target,0);
    if (ORBIT_GL(glCheckFramebufferStatus)(GL_FRAMEBUFFER)!=GL_FRAMEBUFFER_COMPLETE)
        throw std::runtime_error("Independent RGBA8 framebuffer incomplete");
    ORBIT_GL(glGenTextures)(1,&tex);
    ORBIT_GL(glBindTexture)(GL_TEXTURE_2D,tex);
    ORBIT_GL(glTexParameteri)(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
    ORBIT_GL(glTexParameteri)(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
    ORBIT_GL(glDisable)(GL_BLEND);
    ORBIT_GL(glDisable)(GL_FRAMEBUFFER_SRGB);
    ORBIT_GL(glDisable)(GL_DITHER);
    ORBIT_GL(glViewport)(0,0,width,height);
    std::array<GLubyte,4*width*height> source{}, sample{};
    for (int pass=0; pass<2; ++pass) {
        for (std::size_t i=0; i<source.size(); ++i)
            source[i]=static_cast<GLubyte>((i*73+pass*137+31)%256);
        ORBIT_GL(glTexImage2D)(GL_TEXTURE_2D,0,GL_RGBA8,width,height,0,GL_RGBA,GL_UNSIGNED_BYTE,source.data());
        auto read = [&] {
            ORBIT_GL(glReadPixels)(0,0,width,height,GL_RGBA,GL_UNSIGNED_BYTE,sample.data());
            return sample == source;
        };
        // A missing second draw must leave stale pixels from the first draw.
        if (pass && read()) throw std::runtime_error("No-draw control unexpectedly matched");
        ORBIT_GL(glDrawArrays)(GL_TRIANGLES,0,3);
        if (!read()) throw std::runtime_error("Independent triangle pixel mismatch");
    }
    ORBIT_GL(glBindFramebuffer)(GL_FRAMEBUFFER,0);
    ORBIT_GL(glDeleteFramebuffers)(1,&fbo);
    ORBIT_GL(glDeleteTextures)(1,&target);
    ORBIT_GL(glUseProgram)(0);
    ORBIT_GL(glBindVertexArray)(0);
    ORBIT_GL(glDeleteTextures)(1,&tex);
    ORBIT_GL(glDeleteVertexArrays)(1,&vao);
    ORBIT_GL(glDeleteProgram)(program);
    if (ORBIT_GL(glIsTexture)(tex) || ORBIT_GL(glIsTexture)(target) || ORBIT_GL(glIsFramebuffer)(fbo)
        || ORBIT_GL(glIsVertexArray)(vao) || ORBIT_GL(glIsProgram)(program)
        || ORBIT_GL(glIsShader)(vertex) || ORBIT_GL(glIsShader)(fragment)
        || ORBIT_GL(glGetError)()!=GL_NO_ERROR)
        throw std::runtime_error("Independent resources did not release cleanly");
}
}

orbit::Check checkContext(unsigned planet) {
    orbit::Check row{"G10","fail","Create a separate context, draw directly, release resources and restore the scene",""};
    auto *main = glfwGetCurrentContext();
    if (!main || !ORBIT_GL(glIsTexture)(planet)) {
        row.observed = "Main scene texture missing";
        return row;
    }
    {
        glfwDefaultWindowHints();
        glfwWindowHint(GLFW_VISIBLE,GLFW_FALSE);
        glfwWindowHint(GLFW_FOCUSED,GLFW_FALSE);
        glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR,3);
        glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR,3);
        glfwWindowHint(GLFW_OPENGL_PROFILE,GLFW_OPENGL_CORE_PROFILE);
        glfwWindowHint(GLFW_OPENGL_FORWARD_COMPAT,GLFW_TRUE);
        Context ctx{main,glfwCreateWindow(32,32,"Orbit context",nullptr,nullptr)};
        glfwDefaultWindowHints();
        if (!ctx.window) {
            row.status = "blocked";
            row.observed = "A second OpenGL 3.3 context was unavailable";
            return row;
        }
        glfwMakeContextCurrent(ctx.window);
        if (glfwGetCurrentContext()!=ctx.window || ORBIT_GL(glIsTexture)(planet)) {
            row.observed = "Independent context or texture isolation failed";
            return row;
        }
        drawTriangle();
    }
    if (glfwGetCurrentContext()!=main || !ORBIT_GL(glIsTexture)(planet)) {
        row.observed = "Original texture or context lost after second window closed";
        return row;
    }
    row.status = "pass";
    row.observed = "Direct C++ OpenGL matched 2 x 140 RGBA bytes, rejected missing draw, released resources and restored the original context.";
    return row;
}
