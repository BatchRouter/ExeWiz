#pragma once
#include "check.hpp"

namespace orbit {
void checkLocalFrame(std::string_view wire);
Check checkTransport(std::string_view id, std::uint32_t seed);

// External test peers are restricted to an ephemeral port on IPv4 loopback.
Check checkTransportPeer(std::string_view id, std::uint32_t seed, std::uint16_t port,
                         std::uint16_t redirectPort = 0);
}
