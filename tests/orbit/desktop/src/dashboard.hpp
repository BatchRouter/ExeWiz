#pragma once
#include "graphics.hpp"
#include <raylib.h>

class Dashboard {
    bool pendingOnly = false, navigated = false;
    int selected = 0, top = 0;
    std::string notice;
    double noticeUntil = 0;
public:
    void focusResult(const orbit::Suite &suite);
    void draw(const orbit::Suite &suite, int panelY, const Result &result, double now, bool cancelled, Vector2 press);
    void exportReport(const std::string &json, double now);
};
