#pragma once
#include <array>
#include <iosfwd>
#include <cstdint>
#include <string_view>
#include <vector>

namespace orbit {
int parseLimit(std::string_view input);

struct Tally {
    int limit = 0;
    int count = 0;
    void change(int step);
};

struct Motion {
    float angle, morph, x, y;
    static Motion at(double seconds);
};
bool verifyModel();

using Pixels = std::array<std::uint64_t, 2>;
struct Trial {
    bool running = false, done = false;
    int passed = 0;
    // Model, frame timing, shape pixels, image pixels.
    std::array<bool, 4> checks{};
    double start = 0, last = 0, fps = 0, median = 0, p95 = 0;
    std::vector<double> intervals;
    std::vector<Pixels> samples;
    void begin(double now);
    bool needsSample(double now) const;
    void update(double now);
    std::size_t slowFrames() const;
    void writeMeasurements(std::ostream &out) const;
};
}
