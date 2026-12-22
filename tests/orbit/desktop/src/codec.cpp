#include "diagnostics.hpp"
#include "png_fixture.hpp"
#include "images.hpp"
#include <stdexcept>
#include <cstring>
#include <raylib.h>

namespace {
bool rejected(const char *format, const unsigned char *data, int size) {
    auto image = LoadImageFromMemory(format,data,size);
    const bool refused = !IsImageValid(image);
    UnloadImage(image);
    return refused;
}

}

orbit::Check checkPng() {
    orbit::Check row{"G06","fail","Exact 16 x 16 RGBA PNG, bad header and truncation rejected","PNG encode failed"};
    auto bytes = orbit::pngFixture();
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

orbit::images::Bytes orbit::images::decode(Format format, const Bytes& data, const Info& info) {
    int frames = 1;
    const char* type = format == Format::bmp ? ".bmp" : format == Format::png ? ".png" : ".qoi";
    const auto size = static_cast<int>(data.size());
    struct Loaded {
        Image image;
        ~Loaded() { UnloadImage(image); }
    } loaded{format == Format::gif ? LoadImageAnimFromMemory(".gif", data.data(), size, &frames)
                                   : LoadImageFromMemory(type, data.data(), size)};
    auto& image = loaded.image;
    if (!IsImageValid(image) || image.width != int(info.width) || image.height != int(info.height)
        || frames != int(info.frames)) throw std::runtime_error("Invalid decoded image");
    if (image.format == PIXELFORMAT_UNCOMPRESSED_R8G8B8)
        ImageFormat(&image, PIXELFORMAT_UNCOMPRESSED_R8G8B8A8);
    if (!IsImageValid(image) || image.format != PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
        throw std::runtime_error("Expected RGBA8");
    auto pixels = static_cast<unsigned char*>(image.data);
    return {pixels, pixels + 4 * info.width * info.height * info.frames};
}

orbit::Check checkFormats() {
    return orbit::images::checkFormats();
}
