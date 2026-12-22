#pragma once
#include "check.hpp"
#include <atomic>
#include <filesystem>

namespace orbit {
int tryFileLock(const std::filesystem::path &path);
Check checkChildren(std::string_view id, std::uint32_t seed, const std::atomic<bool>& stop);
}
