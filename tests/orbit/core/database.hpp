#pragma once
#include <cstdint>
#include <filesystem>
#include <string>
#include <vector>

namespace orbit {
// The caller owns a fresh private directory and supplies both archive versions.
std::string databaseTrial(const std::filesystem::path &directory,
                          const std::vector<std::uint8_t> &original,
                          const std::vector<std::uint8_t> &compressed);
}
