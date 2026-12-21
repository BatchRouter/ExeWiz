#pragma once
#include "model.hpp"
#include <filesystem>
#include <raylib.h>

void savePng(Image image, const std::filesystem::path &file);

class Shape {
    Shader shader;
    Model model;
    int layout, motion, highlight;
public:
    explicit Shape(const std::filesystem::path &assets);
    ~Shape();
    Shape(const Shape &) = delete;
    Shape &operator=(const Shape &) = delete;
    void draw(orbit::Motion pose, Rectangle bounds, int width, int height) const;
    bool verify(const std::filesystem::path &evidence) const;
private:
    void render(Model target, orbit::Motion pose, Rectangle bounds, int width, int height) const;
};
