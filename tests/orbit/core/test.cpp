#include "model.hpp"
#include <cassert>

int main() {
    using namespace orbit;
    assert(verifyModel());
    assert(parseLimit("999\n") == 999);
    for (auto bad : {"", "0", "7\n\n", "7\r", "+7", "-7", "1000", "0007", " ", "9 "}) assert(!parseLimit(bad));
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
    assert(trial.checks[0] && trial.checks[1] && trial.checks[2] && !trial.checks[3]);
    assert(trial.fps == 100 && trial.median > 9.99 && trial.p95 < 10.01);
    // Reject a frozen shape and invalid readbacks, then verify a clean rerun.
    for (int pass = 0; pass < 3; ++pass) {
        trial.begin(0);
        trial.update(-1);
        assert(trial.intervals.empty() && trial.samples.empty() && trial.passed == 0);
        for (std::uint64_t t = 1; t <= 6; ++t) {
            if (trial.needsSample(t)) trial.samples.push_back({pass == 0 ? 42 : t, pass == 1 ? 0 : t});
            trial.update(t);
        }
        assert(trial.done && trial.checks[2] == (pass != 0) && trial.checks[3] == (pass != 1));
        assert(trial.passed == (pass == 2 ? 4 : 3));
    }
    trial.intervals = {0.25, 1000.0/60, 16.67, 25.0};
    assert(trial.slowFrames() == 2);
    trial.begin(8.0);
    assert(trial.slowFrames() == 0);
    trial.update(14.0);
    assert(trial.done && trial.passed == 1);  // One frame cannot establish timing.
}
