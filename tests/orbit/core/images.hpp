#pragma once
#include "check.hpp"
#include <vector>

namespace orbit::images {
using Bytes = std::vector<unsigned char>;
enum class Format { png, bmp, gif, qoi };
constexpr unsigned maxBytes = 8 * 1024 * 1024;
constexpr unsigned maxPixels = 1024 * 1024;
constexpr unsigned maxFrames = 16;

struct Info {
    unsigned width = 0, height = 0, frames = 1;
    std::string label, color;
    bool bottomUp = false;
    std::vector<unsigned> delays;
};

Info inspect(Format format, const unsigned char* data, std::size_t size);
using Decoder = Bytes (*)(Format, const Bytes&, const Info&);
Bytes decode(Format, const Bytes&, const Info&);
Check checkFormats(Decoder decoder = decode);
}
