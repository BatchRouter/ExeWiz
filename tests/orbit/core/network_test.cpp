#include "network.hpp"
#include <charconv>
#include <chrono>
#include <iostream>

int main(int argc, char** argv) {
    // Let an independent loopback server vary framing, body and timing.
    if (argc == 3 && std::string_view(argv[1]) == "--probe") {
        std::string_view input(argv[2]);
        std::uint16_t port = 0;
        auto number = std::from_chars(input.data(), input.data() + input.size(), port);
        if (number.ec != std::errc{} || number.ptr != input.data() + input.size() || !port) return 2;
        auto bytes = orbit::probeLoopback(port);
        if (bytes.empty()) return 2;
        std::cout << bytes;
        return 0;
    }
    if (argc != 1 || orbit::checkNetwork("N99", 0).status != "pending" || !orbit::probeLoopback(0).empty()) return 2;
    bool blocked = false;
    for (auto seed : {0u, 0x00ff0080u, 0xffffffffu}) {
        for (auto id : {"N01", "N02", "N03", "N04", "N05", "N12"}) {
            auto start = std::chrono::steady_clock::now();
            auto result = orbit::checkNetwork(id, seed);
            auto duration = std::chrono::steady_clock::now() - start;
            std::cout << id << " " << result.status << " " << result.observed << '\n';
            if (result.id != id || result.expected.empty() || result.observed.empty()) return 1;
            if (result.status == "blocked") {
                blocked = true;
                continue;
            }
            if (result.status != "pass" || duration >= std::chrono::seconds(3)) return 1;
            if (result.id == "N04" && duration < std::chrono::milliseconds(50)) return 1;
        }
    }
    return blocked ? 3 : 0;
}
