// Exercise the ordinary network code inside one process with shared OS socket state.
#ifdef _WIN32
#define NOMINMAX
#include <winsock2.h>
#endif
#include "network.hpp"
#include <algorithm>
#include <array>
#include <future>
#include <iostream>
#include <thread>

namespace {
constexpr unsigned rounds = 64;
constexpr std::array<const char*, 2> cases{"N01", "N05"};

bool trial(unsigned workers) {
    std::array<std::future<unsigned>, 4> jobs;
    std::promise<void> start;
    auto ready = start.get_future().share();
    for (unsigned lane = 0; lane < workers; ++lane) {
        jobs[lane] = std::async(std::launch::async, [ready, lane] {
            ready.wait();
            unsigned passed = 0;
            for (unsigned i = 0; i < rounds; ++i) {
                const auto id = cases[(lane + i) % cases.size()];
                const auto seed = (i < 2) ? 42u : (lane << 16) | i;
                auto result = orbit::checkNetwork(id, seed);
                if (result.id == id && result.status == "pass") {
                    ++passed;
                } else {
                    std::cerr << "lane=" << lane << " round=" << i << " case=" << id
                              << " seed=" << seed << " " << result.status << " " << result.observed << '\n';
                }
            }
            return passed;
        });
    }
    start.set_value();
    unsigned passed = 0;
    for (unsigned lane = 0; lane < workers; ++lane) passed += jobs[lane].get();
    std::cout << workers << " workers, " << passed << "/" << workers * rounds
              << " alternating IPv4 and IPv6 checks passed\n";
    return passed == workers * rounds;
}
}

int main() {
    const bool concurrent = trial(std::min(4u, std::max(1u, std::thread::hardware_concurrency())));
#ifdef _WIN32
    // No WSAStartup in this driver. The application's session must outlive
    // the last completed worker, including a concurrent cold start.
    const SOCKET probe = socket(AF_INET6, SOCK_STREAM, IPPROTO_TCP);
    if (probe == INVALID_SOCKET) {
        std::cerr << "Socket unavailable after workers joined: " << WSAGetLastError() << '\n';
        return 1;
    }
    if (closesocket(probe)) return 1;
    std::cout << "Winsock available after workers joined\n";
#endif
    const bool serial = trial(1);
    return serial && concurrent ? 0 : 1;
}
