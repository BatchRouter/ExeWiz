#include "../OrbitLab/OrbitBridge.h"
#include <array>
#include <cassert>
#include <chrono>
#include <thread>

int main() {
    assert(!OLCreate(nullptr, 0));
    assert(!OLCreate("7x", 2));
    auto *app = OLCreate("7\r\n", 3);
    auto *frozen = OLCreate("999\n", 4);
    assert(app && frozen);
    for (int i = 0; i < 10; ++i) OLChange(app, 1);
    assert(OLChange(app, 1) == 7);
    assert(OLChange(app, -1) == 6);
    assert(OLChange(app, 0) == 0);
    assert(OLChange(app, -1) == 0);
    assert(OLBegin(app) && !OLBegin(app) && OLBegin(frozen));

    // Feed two independent regions through the same BGRA and row padding path as Metal.
    const auto drive = [](OLSession *session, bool freezeImage) {
        const auto frame = OLNextFrame(session);
        assert(frame.morph >= 0 && frame.morph <= 1);
        assert(frame.x >= 0 && frame.x <= 1 && frame.y >= 0 && frame.y <= 1);
        if (frame.capture) {
            std::array<unsigned char, 8 * 64> image{};
            image[64 + 1] = static_cast<unsigned char>(120 + 100 * frame.morph);
            image[6 * 64 + 1] = freezeImage ? 140 : static_cast<unsigned char>(120 + 100 * frame.x);
            OLReadPixels(session, image.data(), 8, 8, 64);
        }
        return OLFinishFrame(session);
    };

    OLResult good{}, bad{};
    while (!good.finished || !bad.finished) {
        if (!good.finished) good = drive(app, false);
        if (!bad.finished) bad = drive(frozen, true);
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
    }
    assert(good.passed == 4 && good.model && good.timing && good.shape && good.image);
    assert(good.seconds >= 6 && good.fps > 0 && good.p95Ms >= good.medianMs);
    assert(OLInterval(app, 0) <= OLInterval(app, good.frames - 1));
    assert(bad.passed == 3 && !bad.image && bad.shape);
    OLDestroy(frozen);
    OLDestroy(app);
}
