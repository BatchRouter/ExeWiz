#include "transport.hpp"
#include "tls.hpp"
#include "loopback.hpp"
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
#include <charconv>
#include <iostream>

int main(int argc, char** argv) {
#ifdef ORBIT_TLS
    if (argc == 4 && std::string_view(argv[1]) == "N07") {
        std::string_view host(argv[3]), raw(argv[2]);
        if (host.empty() || host.size() > 253) return 2;
        std::uint16_t port = 0;
        auto parsed = std::from_chars(raw.data(), raw.data()+raw.size(), port);
        if (!port || parsed.ec != std::errc{} || parsed.ptr != raw.data()+raw.size()) return 2;
#ifdef _WIN32
        if (_setmode(_fileno(stdin), _O_BINARY) < 0) return 1;
#endif
        char der[4097];
        std::cin.read(der, sizeof(der));
        auto n = std::cin.gcount();
        if (!std::cin.eof() || n < 1 || n > 4096) return 2;
        try {
            [[maybe_unused]] orbit::loopback::Runtime runtime;
            auto result = orbit::probeHttps(port, argv[3], std::string_view(der, n));
            std::cout << result << '\n';
            return result == "verified" ? 0 : 1;
        } catch (const std::exception& e) {
            std::cerr << e.what() << '\n';
            return 1;
        }
    }
#endif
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
#ifdef ORBIT_TLS
        if (id == std::string_view("N07") && check.status != "pass") return 1;
#endif
        blocked |= check.status == "blocked";
        if (check.status != "pass" && check.status != "blocked") return 1;
    }
    return blocked ? 3 : 0;
}
