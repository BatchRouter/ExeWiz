#include "model.hpp"
#include <cassert>

int main() {
    using namespace orbit;
    assert(verifyModel());
    assert(parseLimit("999\n") == 999);
    for (auto bad : {"", "0", "7\n\n", "7\r", "+7", "-7", "1000"}) assert(!parseLimit(bad));
    assert(Motion::at(2.5).x == 0.75f);
    assert(Motion::at(2.25).y == 0.5f);
    Trial trial;
    trial.begin(2.0);
    for (int i = 0; i <= 600; i++) {
        const double now = 2.0 + i / 100.0;
        if (trial.needsSample(now)) trial.samples.push_back({std::uint64_t(i), 23});
        trial.update(now);
    }
    assert(trial.done && trial.passed == 3);  // Frozen image must fail.
    assert(trial.fps == 100 && trial.median > 9.99 && trial.p95 < 10.01);
    trial.begin(8.0);
    trial.update(14.0);
    assert(trial.done && trial.passed == 1);  // One frame cannot establish timing.
}
