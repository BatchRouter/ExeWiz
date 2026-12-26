#pragma once
#define GLFW_INCLUDE_NONE
#include <GLFW/glfw3.h>
#include <raylib.h>
#include <array>
#include <cstdio>
#include <stdexcept>

// raylib's frame snapshot cannot distinguish a complete press and release
// between polls from no click. Keep the position at each press, in order.
class Presses {
    GLFWwindow *window;
    GLFWmousebuttonfun previous;
    std::array<Vector2,64> positions{};
    std::size_t first = 0, count = 0;

    static void event(GLFWwindow *window, int button, int action, int mods) {
        auto &queue = *static_cast<Presses *>(glfwGetWindowUserPointer(window));
        if (queue.previous) queue.previous(window,button,action,mods);
        if (button != GLFW_MOUSE_BUTTON_LEFT || action != GLFW_PRESS) return;
        if (queue.count == queue.positions.size()) {
            std::fputs("Pointer queue full, dropped a press\n", stderr);
            return;
        }
        queue.positions[(queue.first+queue.count) % queue.positions.size()] = GetMousePosition();
        ++queue.count;
    }
public:
    Presses() : window(glfwGetCurrentContext()) {
        if (!window || glfwGetWindowUserPointer(window))
            throw std::runtime_error("Cannot attach pointer listener");
        glfwSetWindowUserPointer(window,this);
        previous = glfwSetMouseButtonCallback(window,event);
    }
    Presses(const Presses &) = delete;
    ~Presses() {
        glfwSetMouseButtonCallback(window,previous);
        glfwSetWindowUserPointer(window,nullptr);
    }
    Vector2 next() {
        if (!IsWindowFocused()) count = 0;
        if (!count) return {-1,-1};
        const auto press = positions[first];
        first = (first+1) % positions.size();
        --count;
        return press;
    }
};
