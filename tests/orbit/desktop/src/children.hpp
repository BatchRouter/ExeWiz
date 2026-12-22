#pragma once
#include "check.hpp"
#include <atomic>

namespace orbit {
Check checkChildren(std::string_view id, std::uint32_t seed, const std::atomic<bool>& stop);
}
