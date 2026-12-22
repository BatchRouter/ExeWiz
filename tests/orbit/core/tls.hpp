#pragma once
#include <cstdint>
#include <string>
#include <string_view>

namespace orbit {
void checkHttps();
// Independent test servers may only listen on IPv4 loopback.
std::string probeHttps(std::uint16_t port, const char* identity, std::string_view caDer);
}
