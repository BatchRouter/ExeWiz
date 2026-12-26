#pragma once
#include "check.hpp"

namespace orbit {
Check checkNetwork(std::string_view id, std::uint32_t seed);

// Query only 127.0.0.1. Return the eight response bytes or an empty string on error.
std::string probeLoopback(std::uint16_t port);
}
