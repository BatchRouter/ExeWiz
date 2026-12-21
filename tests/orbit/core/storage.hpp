#pragma once
#include "check.hpp"
#include <filesystem>

namespace orbit {
int transformFile(const std::filesystem::path &input, const std::filesystem::path &output);
Check checkStorage(std::string_view id, std::uint32_t seed);
}
