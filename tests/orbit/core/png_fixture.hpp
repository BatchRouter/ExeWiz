#pragma once
#include <array>

namespace orbit {
// All 256 alpha values. Hidden RGB, including the alpha-zero pixel, must survive.
constexpr std::array<unsigned char, 1024> pngFixture() {
    std::array<unsigned char, 1024> bytes{};
    for (unsigned i = 0; i < 256; ++i) {
        bytes[4*i] = static_cast<unsigned char>(i*31);
        bytes[4*i+1] = static_cast<unsigned char>(255-i);
        bytes[4*i+2] = static_cast<unsigned char>(i^0xa5);
        bytes[4*i+3] = static_cast<unsigned char>(i);
    }
    return bytes;
}
}
