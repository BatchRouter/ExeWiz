#pragma once
#include "check.hpp"

namespace orbit {
// Each independent batch works on private storage and has a closed-form answer.
inline constexpr unsigned loadBatches = 32;
bool checkLoadBatch(std::uint32_t seed, unsigned batch);
Check checkProcess(std::string_view id, std::uint32_t seed);
}
