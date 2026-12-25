#include "images.hpp"
#include <algorithm>
#include <stdexcept>

namespace orbit::images {
namespace {
void require(bool ok, const char* error = "Malformed image") {
    if (!ok) throw std::invalid_argument(error);
}

struct Reader {
    const unsigned char* data;
    std::size_t size;
    const unsigned char* take(std::size_t n) {
        require(n <= size, "Truncated image");
        auto p = data;
        data += n;
        size -= n;
        return p;
    }
    unsigned byte() { return *take(1); }
    unsigned little16() {
        auto p = take(2);
        return p[0] | p[1] << 8;
    }
    unsigned little32() {
        unsigned lo = little16();
        return lo | little16() << 16;
    }
    unsigned big32() {
        auto p = take(4);
        return unsigned(p[0]) << 24 | p[1] << 16 | p[2] << 8 | p[3];
    }
    std::string_view text(std::size_t n) {
        return {reinterpret_cast<const char*>(take(n)), n};
    }
};

void bounds(const Info& info) {
    require(info.width && info.height && info.frames && info.frames <= maxFrames &&
            info.width <= 4096 && info.height <= 4096 &&
            info.width <= maxPixels / info.height / info.frames, "Image limit exceeded");
}

unsigned crc(const unsigned char* bytes, std::size_t size) {
    unsigned value = 0xffffffffu;
    for (std::size_t i = 0; i < size; ++i) {
        value ^= bytes[i];
        for (int bit = 0; bit < 8; ++bit)
            value = (value >> 1) ^ ((value & 1) ? 0xedb88320u : 0u);
    }
    return ~value;
}

// Orbit's textures use straight 8-bit RGBA. Reject unsupported color transforms
// and animated PNGs rather than silently displaying the wrong samples.
Info png(Reader r) {
    require(r.text(8) == "\x89PNG\r\n\x1a\n");
    Info info;
    bool pixels = false;
    for (unsigned chunks = 0; chunks < 256; ++chunks) {
        const auto n = r.big32();
        auto start = r.data;
        auto tag = r.text(4);
        Reader chunk{r.take(n), n};
        require(crc(start, n+4) == r.big32(), "PNG checksum mismatch");
        if (!chunks) {
            require(tag == "IHDR" && n == 13);
            info.width = chunk.big32();
            info.height = chunk.big32();
            bounds(info);
            require(chunk.byte() == 8 && chunk.byte() == 6 && chunk.byte() == 0 &&
                    chunk.byte() == 0 && chunk.byte() == 0);
        } else if (tag == "sRGB") {
            require(!pixels && info.color.empty() && n == 1 && chunk.data[0] <= 3);
            info.color = "sRGB/" + std::to_string(chunk.data[0]);
        } else if (tag == "tEXt") {
            require(n >= 7 && n <= 256 && chunk.text(6) == std::string_view("Title\0", 6));
            info.label = chunk.text(n-6);
        } else if (tag == "IDAT") {
            pixels = pixels || n > 0;
        } else if (tag == "IEND") {
            require(!n && !r.size && pixels);
            return info;
        } else {
            throw std::invalid_argument("Unsupported PNG chunk");
        }
    }
    throw std::invalid_argument("Too many PNG chunks");
}

Info bmp(Reader r) {
    Info info;
    auto length = r.size;
    require(r.text(2) == "BM" && r.little32() == length);
    r.take(4);
    auto offset = r.little32();
    auto header = r.little32();
    require((header == 40 || header == 108) && offset == 14 + header);
    info.width = r.little32();
    auto height = r.little32();
    info.bottomUp = height < 0x80000000u;
    info.height = info.bottomUp ? height : 0u - height;
    bounds(info);
    require(r.little16() == 1);
    auto bits = r.little16();
    auto compression = r.little32();
    require((header == 40 && bits == 24 && compression == 0) ||
            (header == 108 && bits == 32 && compression == 3));
    r.take(20);
    if (header == 108) {
        require(r.little32() == 0xff0000 && r.little32() == 0xff00 &&
                r.little32() == 0xff && r.little32() == 0xff000000);
        require(r.little32() == 0x73524742, "Unsupported BMP color space");
        info.color = "sRGB";
        r.take(48);
    }
    const unsigned stride = ((info.width * (bits/8) + 3) / 4) * 4;
    require(r.size == stride * info.height);
    return info;
}

Info gif(Reader r) {
    Info info;
    require(r.text(6) == "GIF89a");
    info.width = r.little16();
    info.height = r.little16();
    bounds(info);
    auto flags = r.byte();
    require(flags & 128);
    r.take(2 + (6u << (flags & 7)));
    unsigned delay = 0;
    info.frames = 0;
    while (r.size) {
        auto tag = r.byte();
        if (tag == 0x3b) {
            require(!r.size && info.frames);
            return info;
        }
        if (tag == 0x21) {
            auto kind = r.byte();
            if (kind == 0xf9) {
                require(r.byte() == 4);
                r.take(1);
                delay = r.little16() * 10;
                r.take(1);
                require(r.byte() == 0);
            } else {
                require(kind == 0xfe, "Unsupported GIF extension");
                for (auto n = r.byte(); n; n = r.byte()) {
                    require(info.label.size() + n <= 256);
                    info.label += r.text(n);
                }
            }
        } else {
            require(tag == 0x2c);
            ++info.frames;
            bounds(info);
            auto x = r.little16(), y = r.little16();
            auto w = r.little16(), h = r.little16();
            require(w && h && x+w <= info.width && y+h <= info.height);
            auto packed = r.byte();
            if (packed & 128) r.take(6u << (packed & 7));
            auto bits = r.byte();
            require(bits >= 2 && bits <= 8);
            for (auto n = r.byte(); n; n = r.byte()) r.take(n);
            info.delays.push_back(delay);
            delay = 0;
        }
    }
    throw std::invalid_argument("Missing GIF trailer");
}

Info qoi(Reader r) {
    Info info;
    require(r.text(4) == "qoif");
    info.width = r.big32();
    info.height = r.big32();
    bounds(info);
    auto channels = r.byte(), space = r.byte();
    require((channels == 3 || channels == 4) && space <= 1);
    info.color = space ? "linear" : "sRGB";
    unsigned remaining = info.width * info.height;
    while (remaining) {
        auto code = r.byte();
        unsigned count = 1;
        if (code == 255) r.take(4);
        else if (code == 254) r.take(3);
        else if (code >= 192) count += code & 63;
        else if (code >= 128) r.take(1);
        require(count <= remaining);
        remaining -= count;
    }
    require(r.size == 8 && r.big32() == 0 && r.big32() == 1);
    return info;
}
}

Info inspect(Format format, const unsigned char* data, std::size_t size) {
    require(size <= maxBytes, "Encoded image too large");
    require(data && size);
    Reader r{data, size};
    switch (format) {
        case Format::png: return png(r);
        case Format::bmp: return bmp(r);
        case Format::gif: return gif(r);
        case Format::qoi: return qoi(r);
    }
    throw std::invalid_argument("Unsupported format");
}
}
