#include "transport.hpp"
#include <charconv>
#include <iostream>

int main(int argc, char** argv) {
    if (argc == 3 || argc == 4) {
        std::string_view id(argv[1]);
        std::uint16_t ports[2]{};
        for (int i = 2; i < argc; ++i) {
            std::string_view raw(argv[i]);
            auto parsed = std::from_chars(raw.data(), raw.data() + raw.size(), ports[i - 2]);
            if (!ports[i - 2] || parsed.ec != std::errc{} || parsed.ptr != raw.data() + raw.size()) return 2;
        }
        if (id == "N09" ? argc != 4 : argc != 3 || (id != "N06" && id != "N08" && id != "N10" && id != "N11"))
            return 2;
        auto check = orbit::checkTransportPeer(id, 0x1234, ports[0], ports[1]);
        std::cout << check.id << ' ' << check.status << ' ' << check.observed << '\n';
        return check.status == "pass" ? 0 : check.status == "blocked" ? 3 : 1;
    }
    if (argc != 1 || orbit::checkTransport("other", 0).status != "pending") return 2;
    bool blocked = false;
    for (auto id : {"N06", "N07", "N08", "N09", "N10", "N11"}) {
        auto check = orbit::checkTransport(id, 0xffffffffu);
        std::cout << check.id << ' ' << check.status << ' ' << check.observed << '\n';
        if (check.id != id || check.expected.empty() || check.observed.empty()) return 1;
        blocked |= check.status == "blocked";
        if (check.status != "pass" && check.status != "blocked") return 1;
    }
    return blocked ? 3 : 0;
}
