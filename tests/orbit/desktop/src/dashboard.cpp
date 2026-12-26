#include "dashboard.hpp"
#include <algorithm>
#include <cmath>
#include <iostream>
#include <raylib.h>
#include <sstream>

namespace {
constexpr Color panel{26,32,55,255}, selectedRow{48,66,100,255}, ink{238,243,255,255},
                muted{167,185,215,255}, sky{153,208,255,255}, mint{111,227,190,255},
                coral{255,142,134,255}, gold{255,207,129,255};

Color statusColor(const std::string &status) {
    if (status == "pass") return mint;
    if (status == "fail") return coral;
    if (status == "blocked") return gold;
    if (status == "cancelled") return sky;
    return muted;
}

void clipped(const std::string &value, int x, int y, int width, Color color, int size = 17) {
    BeginScissorMode(x,y,width,size+4);
    DrawText(value.c_str(),x,y,size,color);
    EndScissorMode();
}

void wrapped(const std::string &value, int x, int y, int width, int lines) {
    std::istringstream input(value);
    std::string word, line;
    while (input >> word) {
        if (!line.empty() && MeasureText((line+" "+word).c_str(),17) > width) {
            clipped(line,x,y,width,ink);
            y += 21;
            if (--lines == 0) return;
            line.clear();
        }
        if (!line.empty()) line += " ";
        line += word;
    }
    clipped(line,x,y,width,ink);
}
}

void Dashboard::exportReport(const std::string &json, double now) {
    try {
        const auto file = exportResults(json);
        notice = "Saved in Orbit Lab / " + file.filename().u8string();
        std::cout << "Exported " << file.u8string() << std::endl;
    } catch (const std::exception &error) {
        notice = std::string("Export failed: ") + error.what();
    }
    noticeUntil = now+6;
}

void Dashboard::focusResult(const orbit::Suite &suite) {
    if (navigated || pendingOnly) return;
    const auto rows = suite.snapshot();
    for (size_t i = 0; i < rows.size(); ++i) {
        if (rows[i].status == "fail") {
            selected = int(i);
            return;
        }
        if (rows[i].id == "G07") selected = int(i);
    }
}

void Dashboard::draw(const orbit::Suite &suite, int y, const Result &result, double now, bool cancelled, Vector2 press) {
    const int w = GetScreenWidth(), h = GetScreenHeight(), split = int(w*.55);
    const auto &trial = result.trial;
    const auto rows = suite.snapshot();
    std::vector<const orbit::Check *> visible;
    int passed=0, failed=0, blocked=0, pending=0, stopped=0;
    Rectangle filter{float(w-192),float(y),164,32};
    const bool hover = CheckCollisionPointRec(GetMousePosition(),filter);
    if (IsKeyPressed(KEY_P) || CheckCollisionPointRec(press,filter)) {
        navigated = true;
        pendingOnly = !pendingOnly;
        selected = top = 0;
    }
    for (const auto &row : rows) {
        passed += row.status == "pass";
        failed += row.status == "fail";
        blocked += row.status == "blocked";
        pending += row.status == "pending";
        stopped += row.status == "cancelled";
        if (!pendingOnly || row.status == "pending") visible.push_back(&row);
    }
    const int count = int(visible.size());
    const int capacity = std::max(1,(h-y-111)/26);
    const int delta = int(std::round(GetMouseWheelMove()));
    const int previous = selected;
    selected += IsKeyPressed(KEY_DOWN) - IsKeyPressed(KEY_UP) - delta;
    selected += capacity * (IsKeyPressed(KEY_PAGE_DOWN) - IsKeyPressed(KEY_PAGE_UP));
    if (IsKeyPressed(KEY_HOME)) selected = 0;
    if (IsKeyPressed(KEY_END)) selected = count-1;
    if (previous != selected) navigated = true;
    selected = std::clamp(selected,0,std::max(0,count-1));
    top = std::clamp(top, std::max(0,selected-capacity+1), selected);
    top = std::min(top,std::max(0,count-capacity));

    const auto total = static_cast<int>(rows.size());
    const bool busy = suite.running() || trial.running;
    const char *state = cancelled ? "Cancelled" : busy ? "Running" : trial.done ? "Results" : "Test cases";
    DrawText(TextFormat("%s   %d/%d",state,passed+failed+blocked,total),28,y+6,20,ink);
    DrawText(TextFormat("%d passed   %d failed   %d blocked   %d pending   %d cancelled",
                        passed,failed,blocked,pending,stopped),240,y+8,16,muted);
    DrawRectangleRounded(filter,.3f,5,hover ? selectedRow : panel);
    DrawText(pendingOnly ? "All cases  [P]" : "Pending  [P]",w-174,y+8,16,sky);
    DrawRectangle(28,y+38,w-56,4,panel);
    if (total) DrawRectangle(28,y+38,(w-56)*(passed+failed+blocked)/total,4,failed ? coral : mint);

    const int first = y+51;
    DrawRectangle(28,first,split-40,capacity*26,panel);
    for (int i=0; i<capacity && top+i<count; ++i) {
        auto &row = *visible[top+i];
        const int rowY=first+26*i;
        const Rectangle bounds{28,float(rowY),float(split-40),26};
        const bool over = CheckCollisionPointRec(GetMousePosition(),bounds);
        if (CheckCollisionPointRec(press,bounds)) {
            selected = top+i;
            navigated = true;
        }
        if (selected == top+i || over)
            DrawRectangle(28,rowY,split-40,26,selected == top+i ? selectedRow : Color{35,46,74,255});
        DrawText(row.id.c_str(),40,rowY+5,16,sky);
        clipped(std::string(orbit::title(row.id)),96,rowY+5,split-234,ink,16);
        DrawText(row.status.c_str(),split-123,rowY+5,16,statusColor(row.status));
    }
    if (!count) DrawText("No pending cases",42,first+6,17,muted);
    if (count > capacity) {
        int length = std::max(12,capacity*26*capacity/count);
        DrawRectangle(split-16,first+(capacity*26-length)*top/(count-capacity),4,length,sky);
    }

    if (count) {
        const auto &row = *visible[selected];
        const int room = w-split-36;
        clipped(row.id + "   " + std::string(orbit::title(row.id)),split+8,first,room,sky,18);
        DrawText("Expected",split+8,first+29,15,muted);
        wrapped(row.expected,split+8,first+49,room,2);
        DrawText("Observed",split+8,first+94,15,muted);
        wrapped(row.observed,split+8,first+114,room,std::max(1,(h-first-154)/21));
    }
    if (now < noticeUntil) {
        clipped(notice,28,h-36,w-56,sky);
    } else {
        const std::string mode = result.software ? "OpenGL software   " : "OpenGL   ";
        clipped(mode+result.renderer,28,h-36,split-50,muted,16);
        auto info = trial.done ? TextFormat("%.1f FPS    Median %.2f ms    p95 %.2f ms",trial.fps,trial.median,trial.p95)
            : trial.running ? TextFormat("Measuring   %.1f / 6 s",now-trial.start)
            : "Scroll or Up / Down to inspect cases";
        clipped(info,split+8,h-36,w-split-28,ink,16);
    }
}
