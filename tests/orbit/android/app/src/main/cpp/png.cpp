#include "check.hpp"
#include "png_fixture.hpp"
#include <algorithm>
#include <lodepng.h>

namespace orbit {
Check checkAndroidPng() {
    Check row{"G06", "fail", "Exact 16 x 16 RGBA PNG, bad header and truncation rejected", ""};
    constexpr auto bytes = pngFixture();
    std::vector<unsigned char> png, decoded;
    unsigned width = 0, height = 0;
    if (lodepng::encode(png, bytes.data(), 16, 16) || png.size() < 64) {
        row.observed = "PNG encode failed";
    } else if (lodepng::decode(decoded, width, height, png) || width != 16 || height != 16
               || !std::equal(bytes.begin(), bytes.end(), decoded.begin(), decoded.end())) {
        row.observed = "Decoded dimensions or RGBA differ";
    } else {
        decoded.clear();
        const bool truncated = lodepng::decode(decoded, width, height, png.data(), png.size()/2) != 0;
        png.front() ^= 0xff;
        decoded.clear();
        const bool corrupt = lodepng::decode(decoded, width, height, png) != 0;
        if (!truncated) row.observed = "Accepted truncated data";
        else if (!corrupt) row.observed = "Accepted corrupt signature";
        else {
            row.status = "pass";
            row.observed = "1024 RGBA bytes matched, corrupt signature and half-file rejected";
        }
    }
    return row;
}
}
