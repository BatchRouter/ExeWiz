#include "model.hpp"
#include <algorithm>
#include <cmath>
#include <iomanip>
#include <ostream>

namespace orbit {
int parseLimit(std::string_view text) {
    if (!text.empty() && text.back() == '\n') {
        text.remove_suffix(1);
        if (!text.empty() && text.back() == '\r') text.remove_suffix(1);
    }
    if (text.empty() || text.size() > 3) return 0;
    int value = 0;
    for (char c : text) {
        if (c < '0' || c > '9') return 0;
        value = value * 10 + c - '0';
        if (value > 999) return 0;
    }
    return value;
}

void Tally::change(int step) {
    if (step == 0) count = 0;
    else if (step == 1 || step == -1) count = std::clamp(count + step, 0, limit);
}

Motion Motion::at(double seconds) {
    const auto reflect = [seconds](double period) {
        return float(1 - std::abs(2 * std::fmod(seconds, period) / period - 1));
    };
    float angle = float(std::fmod(seconds, 6.) * 1.047197551196598);
    return {angle, (1 - std::cos(angle)) / 2, reflect(4), reflect(3)};
}

bool verifyModel() {
    Tally t{parseLimit("7\r\n")};
    for (int i = 0; i < 10; ++i) t.change(1);
    if (t.count != 7) return false;
    t.change(-1);
    if (t.count != 6) return false;
    t.change(0);
    t.change(-1);
    return t.count == 0 && !parseLimit("7x") && !parseLimit("1000")
        && Motion::at(3).morph == 1 && Motion::at(6).morph == 0
        && Motion::at(2).x == 1 && Motion::at(1.5).y == 1 && Motion::at(86400).angle == 0;
}

void Trial::begin(double now) {
    *this = Trial{};
    start = last = now;
    running = true;
}

bool Trial::needsSample(double now) const {
    return running && samples.size() < 3 && now - start >= 0.1 + 1.45 * samples.size();
}

void Trial::update(double now) {
    if (!running || now <= last) return;
    intervals.push_back((now - last) * 1000);
    last = now;
    if (now - start < 6) return;
    auto ordered = intervals;
    std::sort(ordered.begin(), ordered.end());
    auto n = intervals.size();
    median = ordered[(n - 1) / 2];
    p95 = ordered[(95 * n - 1) / 100];
    fps = n / (now - start);
    checks[0] = verifyModel();
    checks[1] = n > 1 && median > 0 && p95 >= median;
    if (samples.size() == 3) {
        for (int i = 0; i < 2; ++i) {
            const auto a = samples[0][i], b = samples[1][i], c = samples[2][i];
            checks[2 + i] = a && b && c && (a != b || b != c);
        }
    }
    passed = int(std::count(checks.begin(), checks.end(), true));
    running = false;
    done = true;
}

std::size_t Trial::slowFrames() const {
    return std::count_if(intervals.begin(), intervals.end(), [](double ms) { return ms > 1000.0/60; });
}

void Trial::writeMeasurements(std::ostream &out) const {
    const auto &t = *this;
    out << std::boolalpha << std::setprecision(17)
        << "\"slowFramesOver60Hz\":" << slowFrames() << ','
        << "\n  \"elapsed\":" << t.last - t.start
        << ",\n  \"passed\":" << t.passed << ",\n  \"failed\":" << (t.done ? 4 - t.passed : 0)
        << ",\n  \"untested\":" << (t.done ? 0 : 4)
        << ",\n  \"checks\":{\"model\":" << t.checks[0] << ",\"timing\":" << t.checks[1]
        << ",\"shape\":" << t.checks[2] << ",\"image\":" << t.checks[3] << "}"
        << ",\n  \"frames\":" << t.intervals.size() << ",\n  \"fps\":" << t.fps
        << ",\n  \"medianMs\":" << t.median << ",\n  \"p95Ms\":" << t.p95
        << ",\n  \"intervalsMs\":[";
    for (size_t i = 0; i < t.intervals.size(); ++i) {
        if (i) out << ',';
        out << t.intervals[i];
    }
    out << "],\n  \"samples\":[";
    for (size_t i = 0; i < t.samples.size(); ++i) {
        if (i) out << ',';
        out << '[' << t.samples[i][0] << ',' << t.samples[i][1] << ']';
    }
    out << "]";
}
}
