// Exercise the actual decoder at the pixel budget and prove each wrong
// sample set fails G09. This executable is never shipped with the app.
#include "images.hpp"
#include <algorithm>
#include <iostream>
#include <stdexcept>
#include <string_view>
#include <raylib.h>

using namespace orbit::images;
namespace {
int corrupt = 0, calls = 0;

Bytes changed(Format format, const Bytes& input, const Info& info) {
    auto pixels = decode(format, input, info);
    if (++calls == corrupt) pixels.back() ^= 1;
    return pixels;
}

void expect(bool ok) {
    if (!ok) throw std::runtime_error("Image boundary check failed");
}

void atLimit(Format format, const Bytes& data, const Bytes& expected) {
    auto info = inspect(format, data.data(), data.size());
    expect(info.width == 1024 && info.height == 1024 && info.frames == 1);
    expect(decode(format, data, info) == expected);
}

void overLimit(Format format, const Bytes& data) {
    try { inspect(format, data.data(), data.size()); }
    catch (const std::invalid_argument& error) {
        expect(std::string_view(error.what()) == "Image limit exceeded");
        return;
    }
    throw std::runtime_error("Oversized image accepted");
}
}

int main() {
    for (corrupt = 1; corrupt <= 6; ++corrupt) {
        calls = 0;
        auto row = checkFormats(changed);
        expect(row.status == "fail" && row.observed.find("RGBA mismatch") != std::string::npos);
        std::cout << row.observed << '\n';
    }
    expect(checkFormats().status == "pass");
    Bytes black(maxPixels * 4);
    for (unsigned i = 3; i < black.size(); i += 4) black[i] = 255;

    Image original{black.data(),1024,1024,1,PIXELFORMAT_UNCOMPRESSED_R8G8B8A8};
    int size = 0;
    auto png = ExportImageToMemory(original, ".png", &size);
    expect(png && size > 0);
    Bytes encoded(png, png + size);
    MemFree(png);
    atLimit(Format::png, encoded, black);

    Bytes bmp{'B','M',54,0,48,0, 0,0,0,0, 54,0,0,0, 40,0,0,0, 0,4,0,0, 0,4,0,0, 1,0,24,0};
    bmp.resize(54 + maxPixels * 3);
    atLimit(Format::bmp, bmp, black);
    bmp[18] = 1;
    overLimit(Format::bmp, bmp);

    // A small indexed frame on a full-size transparent canvas.
    Bytes gif{'G','I','F','8','9','a',0,4,0,4,128,0,0, 237,71,35, 29,93,255,
              44,0,0,0,0,1,0,1,0,0, 2,2,68,1,0,59};
    Bytes canvas(maxPixels * 4);
    canvas[0] = 237; canvas[1] = 71; canvas[2] = 35; canvas[3] = 255;
    atLimit(Format::gif, gif, canvas);
    gif.insert(gif.end()-1, {44,0,0,0,0,1,0,1,0,0, 2,2,76,1,0});
    overLimit(Format::gif, gif);

    Bytes qoi{'q','o','i','f', 0,0,4,0, 0,0,4,0, 4,0};
    for (unsigned left = maxPixels; left;) {
        unsigned n = std::min(left, 62u);
        qoi.push_back(static_cast<unsigned char>(0xc0 + n-1));
        left -= n;
    }
    qoi.insert(qoi.end(), {0,0,0,0,0,0,0,1});
    atLimit(Format::qoi, qoi, black);
    qoi[11] = 1;
    overLimit(Format::qoi, qoi);
    std::cout << "Four 1024x1024 images matched, six corrupt decodes detected\n";
}
