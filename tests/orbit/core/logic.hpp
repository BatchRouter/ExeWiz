#pragma once
#include "check.hpp"
#include <array>
#include <vector>

namespace orbit {
// UTF-8 "Wiz Å雪🧭" padded to 16 bytes, 256 straight RGBA pixels, 480 mono S16LE samples.
inline constexpr std::array<std::uint8_t, 16> mediaHeader{
    0x57, 0x69, 0x7a, 0x20, 0xc3, 0x85, 0xe9, 0x9b,
    0xaa, 0xf0, 0x9f, 0xa7, 0xad, 0, 0, 0
};
inline constexpr std::size_t mediaSize = 2000;

// Zero selects the reference pattern. A nonzero seed permutes alpha and varies color and PCM.
std::vector<std::uint8_t> makeMedia(std::uint32_t seed);
bool transformMedia(std::vector<std::uint8_t>& data);
Check checkLogic(std::string_view id, std::uint32_t seed);
}
