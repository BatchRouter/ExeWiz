#include "images.hpp"
#include <cstdlib>
#include <memory>
#include <stdexcept>

#define STBI_NO_STDIO
#define STBI_ONLY_PNG
#define STBI_ONLY_BMP
#define STBI_ONLY_GIF
#define STB_IMAGE_IMPLEMENTATION
#include <stb_image.h>
#define QOI_NO_STDIO
#define QOI_IMPLEMENTATION
#include <qoi.h>

namespace orbit::images {
Bytes decode(Format format, const Bytes& data, const Info& info) {
    int w = 0, h = 0, frames = 1, channels = 0;
    const auto size = static_cast<int>(data.size());
    unsigned char* pixels = nullptr;
    if (format == Format::qoi) {
        qoi_desc desc{};
        pixels = static_cast<unsigned char*>(qoi_decode(data.data(), size, &desc, 4));
        w = int(desc.width);
        h = int(desc.height);
    } else if (format == Format::gif) {
        int* delays = nullptr;
        pixels = stbi_load_gif_from_memory(data.data(), size, &delays, &w, &h, &frames, &channels, 4);
        stbi_image_free(delays);
    } else {
        pixels = stbi_load_from_memory(data.data(), size, &w, &h, &channels, 4);
    }
    // Both decoders use the default C allocator.
    std::unique_ptr<unsigned char, decltype(&std::free)> owner(pixels, std::free);
    if (!pixels || w != int(info.width) || h != int(info.height) || frames != int(info.frames))
        throw std::runtime_error("Invalid decoded image");
    return {pixels, pixels + 4 * info.width * info.height * info.frames};
}
}
