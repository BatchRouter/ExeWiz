#include "diagnostics.hpp"
#include <array>
#include <cstring>
#include <raylib.h>

namespace {
bool rejected(const char *format, const unsigned char *data, int size) {
    auto image = LoadImageFromMemory(format,data,size);
    const bool refused = !IsImageValid(image);
    UnloadImage(image);
    return refused;
}

bool bottomUpBmp() {
    // Two 24-bit rows stored bottom first, BGR with two bytes of row padding.
    constexpr unsigned char bmp[] = {
        'B','M',70,0,0,0, 0,0,0,0, 54,0,0,0, 40,0,0,0, 2,0,0,0, 2,0,0,0, 1,0,24,0,
        0,0,0,0,16,0,0,0, 19,11,0,0, 19,11,0,0, 0,0,0,0, 0,0,0,0,
        255,0,0, 255,255,255, 0,0, 0,0,255, 0,255,0, 0,0
    };
    auto image = LoadImageFromMemory(".bmp",bmp,sizeof(bmp));
    constexpr unsigned char rgb[] = {255,0,0, 0,255,0, 0,0,255, 255,255,255};
    const bool ok = IsImageValid(image) && image.width == 2 && image.height == 2
        && image.format == PIXELFORMAT_UNCOMPRESSED_R8G8B8
        && std::memcmp(image.data,rgb,sizeof(rgb)) == 0;
    UnloadImage(image);
    return ok && rejected(".bmp",bmp,10);
}

bool animatedGif() {
    // Two 1x1 frames referencing different entries in the global palette.
    constexpr unsigned char gif[] = {
        'G','I','F','8','9','a',1,0,1,0,128,0,0, 237,71,35, 29,93,255,
        33,249,4,0,5,0,0,0, 44,0,0,0,0,1,0,1,0,0, 2,2,68,1,0,
        33,249,4,0,5,0,0,0, 44,0,0,0,0,1,0,1,0,0, 2,2,76,1,0, 59
    };
    constexpr unsigned char rgba[] = {237,71,35,255,29,93,255,255};
    int frames = 0;
    auto image = LoadImageAnimFromMemory(".gif",gif,sizeof(gif),&frames);
    const bool ok = IsImageValid(image) && image.width == 1 && image.height == 1 && frames == 2
        && image.format == PIXELFORMAT_UNCOMPRESSED_R8G8B8A8
        && std::memcmp(image.data,rgba,sizeof(rgba)) == 0;
    UnloadImage(image);
    return ok && rejected(".gif",gif,8);
}

bool qoiAlpha() {
    constexpr unsigned char qoi[] = {
        'q','o','i','f', 0,0,0,2, 0,0,0,1, 4,0,
        255,11,22,33,0, 255,44,55,66,127, 0,0,0,0,0,0,0,1
    };
    constexpr unsigned char rgba[] = {11,22,33,0,44,55,66,127};
    auto image = LoadImageFromMemory(".qoi",qoi,sizeof(qoi));
    const bool ok = IsImageValid(image) && image.width == 2 && image.height == 1
        && image.format == PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 && std::memcmp(image.data,rgba,sizeof(rgba)) == 0;
    UnloadImage(image);
    return ok;
}
}

orbit::Check checkPng() {
    orbit::Check row{"G06","fail","Exact 16 x 16 RGBA PNG, bad header and truncation rejected","PNG encode failed"};
    std::array<unsigned char,1024> bytes{};
    for (unsigned i=0; i<256; ++i) {
        bytes[4*i] = static_cast<unsigned char>(i*31);
        bytes[4*i+1] = static_cast<unsigned char>(255-i);
        bytes[4*i+2] = static_cast<unsigned char>(i^0xa5);
        bytes[4*i+3] = static_cast<unsigned char>(i);
    }
    Image original{bytes.data(),16,16,1,PIXELFORMAT_UNCOMPRESSED_R8G8B8A8};
    int size = 0;
    unsigned char *png = ExportImageToMemory(original,".png",&size);
    if (!png || size < 64) {
        MemFree(png);
        return row;
    }
    auto image = LoadImageFromMemory(".png",png,size);
    const bool same = IsImageValid(image) && image.width==16 && image.height==16
        && image.format == original.format && std::memcmp(image.data,bytes.data(),bytes.size())==0;
    UnloadImage(image);
    const bool truncated = rejected(".png",png,size/2);
    png[0] ^= 0xff;
    const bool corrupt = rejected(".png",png,size);
    MemFree(png);
    if (same && truncated && corrupt) {
        row.status = "pass";
        row.observed = "1024 RGBA bytes matched, corrupt signature and half-file rejected";
    } else {
        row.observed = !same ? "Decoded dimensions or RGBA differ" :
            !truncated ? "Accepted truncated data" : "Accepted corrupt signature";
    }
    return row;
}

orbit::Check checkFormats() {
    orbit::Check row{"G09","fail","Orientation, profiles, alpha, animation and resource limits per format",""};
    if (!bottomUpBmp()) row.observed = "BMP orientation or rejection mismatch";
    else if (!animatedGif()) row.observed = "GIF frame or rejection mismatch";
    else if (!qoiAlpha()) row.observed = "QOI alpha mismatch";
    else {
        row.status = "blocked";
        row.observed = "BMP orientation, 2 GIF frames and QOI alpha matched. Metadata, ICC profiles and large-image limits remain untested.";
    }
    return row;
}
