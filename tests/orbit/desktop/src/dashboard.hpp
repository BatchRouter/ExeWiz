#pragma once
#include "graphics.hpp"

class Dashboard {
    bool pendingOnly = false, navigated = false;
    int selected = 0, top = 0;
    std::string notice;
    double noticeUntil = 0;
public:
    void focusResult(const orbit::Suite &suite);
    void draw(const orbit::Suite &suite, int panelY, const Result &result, double now, bool cancelled);
    void exportReport(const orbit::Suite &suite, double now);
};
