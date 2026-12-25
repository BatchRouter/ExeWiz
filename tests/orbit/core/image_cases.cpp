#include "images.hpp"
#include <algorithm>
#include <stdexcept>

namespace orbit::images {
namespace {
const Bytes rgba{255,0,0,255, 0,255,0,127, 0,0,255,64, 255,255,255,0};

// Straight RGBA, including white hidden by zero alpha. The PNG carries
// an sRGB rendering intent, a title, and one uncompressed deflate block.
const Bytes png{
        137,80,78,71,13,10,26,10,
        0,0,0,13,73,72,68,82,0,0,0,2,0,0,0,2,8,6,0,0,0,114,182,13,36,
        0,0,0,1,115,82,71,66,1,217,201,44,127,
        0,0,0,11,116,69,88,116,84,105,116,108,101,0,79,114,98,105,116,79,173,99,90,
        0,0,0,29,73,68,65,84,120,1,1,18,0,237,255,0,255,0,0,255,0,255,0,127,0,0,0,255,64,255,255,255,0,64,14,7,185,148,172,149,88,
        0,0,0,0,73,69,78,68,174,66,96,130,
};
const Bytes padded{
    'B','M',70,0,0,0, 0,0,0,0, 54,0,0,0, 40,0,0,0, 2,0,0,0, 2,0,0,0, 1,0,24,0,
    0,0,0,0,16,0,0,0, 19,11,0,0, 19,11,0,0, 0,0,0,0, 0,0,0,0,
    255,0,0, 255,255,255, 0,0, 0,0,255, 0,255,0, 0,0
};
Bytes topDown() {
    Bytes bmp{
        'B','M',138,0,0,0, 0,0,0,0,122,0,0,0, 108,0,0,0, 2,0,0,0, 254,255,255,255,
        1,0,32,0, 3,0,0,0, 16,0,0,0, 19,11,0,0, 19,11,0,0, 0,0,0,0, 0,0,0,0,
        0,0,255,0, 0,255,0,0, 255,0,0,0, 0,0,0,255, 'B','G','R','s'
    };
    bmp.resize(122);
    bmp.insert(bmp.end(), {0,0,255,255, 0,255,0,127, 255,0,0,64, 255,255,255,0});
    return bmp;
}

const Bytes gif{
    'G','I','F','8','9','a',2,0,1,0,128,0,0, 237,71,35, 29,93,255,
    33,254,5,'O','r','b','i','t',0,
    33,249,4,1,5,0,1,0, 44,0,0,0,0,2,0,1,0,0, 2,2,12,10,0,
    33,249,4,0,9,0,0,0, 44,0,0,0,0,2,0,1,0,0, 2,2,12,10,0, 59
};
const Bytes qoi{
    'q','o','i','f', 0,0,0,2, 0,0,0,2, 4,0,
    255,255,0,0,255, 255,0,255,0,127, 255,0,0,255,64, 255,255,255,255,0,
    0,0,0,0,0,0,0,1
};

void check(bool valid, const char* message) {
    if (!valid) throw std::runtime_error(message);
}

std::string checksum(const Bytes& pixels) {
    unsigned hash = 2166136261u;
    for (auto v : pixels) hash = (hash ^ v) * 16777619u;
    return std::to_string(hash);
}
}

Check checkFormats(Decoder decoder) {
    Check row{"G09","fail","Compare RGBA, orientation, metadata, color, animation and image limits",""};
    std::string stage;
    unsigned rejected = 0;
    try {
        auto read = [&](Format format, const Bytes& data, const Bytes& wanted, const char* name) {
            stage = name;
            auto info = inspect(format, data.data(), data.size());
            check(info.width == 2 && info.height == (format == Format::gif ? 1u : 2u), "wrong dimensions");
            auto pixels = decoder(format, data, info);
            check(pixels == wanted, "decoded RGBA mismatch");
            row.observed += std::string(name) + " " + checksum(pixels) + ", ";
            return info;
        };
        auto reject = [&](Format format, const Bytes& data, std::size_t size, std::string_view reason = {}) {
            try { inspect(format, data.data(), size); }
            catch (const std::invalid_argument& error) {
                if (!reason.empty()) check(reason == error.what(), "wrong rejection reason");
                ++rejected;
                return;
            }
            throw std::runtime_error("invalid input accepted");
        };
        auto corrupt = [&](Format format, const Bytes& data) {
            for (std::size_t n = 0; n < data.size(); ++n) reject(format, data, n);
            auto copy = data;
            copy.front() ^= 255;
            reject(format, copy, copy.size());
        };
        auto huge = [&](Format format, const Bytes& data, unsigned offset, const Bytes& header) {
            auto copy = data;
            std::copy(header.begin(), header.end(), copy.begin() + offset);
            reject(format, copy, copy.size(), "Image limit exceeded");
        };

        auto image = read(Format::png, png, rgba, "PNG");
        check(image.label == "Orbit" && image.color == "sRGB/1", "title or rendering intent");
        corrupt(Format::png, png);
        huge(Format::png, png, 8, {0,0,0,13,73,72,68,82,0,0,255,255,0,0,255,255,8,6,0,0,0,182,5,217,80});
        auto broken = png;
        broken[80] ^= 1;
        reject(Format::png, broken, broken.size(), "PNG checksum mismatch");
        for (const Bytes& chunk : {Bytes{0,0,0,1,115,82,71,66,4,169,163,216,240},
                                   Bytes{0,0,0,16,105,67,67,80,99,117,115,116,111,109,0,0,120,1,3,0,0,0,0,1,12,233,139,95},
                                   Bytes{0,0,0,8,97,99,84,76,0,0,0,2,0,0,0,0,243,141,147,112}}) {
            auto other = png;
            other.erase(other.begin()+33, other.begin()+46);
            other.insert(other.begin()+33, chunk.begin(), chunk.end());
            reject(Format::png, other, other.size());
        }

        image = read(Format::bmp, padded, {255,0,0,255, 0,255,0,255, 0,0,255,255, 255,255,255,255}, "BMP24");
        check(image.bottomUp, "wrong scan order");
        corrupt(Format::bmp, padded);
        auto bmp = topDown();
        image = read(Format::bmp, bmp, rgba, "BMP32");
        check(!image.bottomUp && image.color == "sRGB", "scan order or color space");
        corrupt(Format::bmp, bmp);
        huge(Format::bmp, bmp, 18, {255,255,0,0, 255,255,0,0});
        bmp[70] ^= 1;
        reject(Format::bmp, bmp, bmp.size(), "Unsupported BMP color space");

        image = read(Format::gif, gif, {0,0,0,0, 237,71,35,255, 29,93,255,255, 237,71,35,255}, "GIF");
        check(image.label == "Orbit" && image.frames == 2 &&
              image.delays == std::vector<unsigned>{50,90}, "comment, frame count or duration");
        corrupt(Format::gif, gif);
        huge(Format::gif, gif, 6, {255,255,255,255});
        auto animation = gif;
        for (unsigned n = 2; n < maxFrames; ++n)
            animation.insert(animation.end()-1, gif.begin()+51, gif.end()-1);
        check(inspect(Format::gif, animation.data(), animation.size()).frames == maxFrames, "frame boundary");
        animation.insert(animation.end()-1, gif.begin()+51, gif.end()-1);
        reject(Format::gif, animation, animation.size(), "Image limit exceeded");

        image = read(Format::qoi, qoi, rgba, "QOI");
        check(image.color == "sRGB", "wrong color space");
        corrupt(Format::qoi, qoi);
        huge(Format::qoi, qoi, 4, {0,0,255,255, 0,0,255,255});
        auto linear = qoi;
        linear[13] = 1;
        image = read(Format::qoi, linear, rgba, "linear");
        check(image.color == "linear", "linear flag lost");
        linear[13] = 2;
        reject(Format::qoi, linear, linear.size());
        linear = qoi;
        linear.back() = 0;
        reject(Format::qoi, linear, linear.size());
        linear = qoi;
        linear[14] = 0xfd;
        reject(Format::qoi, linear, linear.size());
        reject(Format::qoi, qoi, maxBytes+1, "Encoded image too large");
        row.observed += "sRGB/1, Orbit, 50+90 ms, " + std::to_string(rejected) + " rejections";
        row.status = "pass";
    } catch (const std::exception& e) {
        row.observed = stage + ": " + e.what();
    }
    return row;
}
}
