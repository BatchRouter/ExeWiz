// CPU-only G09 stress test. Link the mobile decoder on a development host
// so concurrent calls can be checked without sharing a graphics context.
#include "images.hpp"
#include <atomic>
#include <iostream>
#include <system_error>
#include <thread>
#include <vector>

int main() {
    using namespace orbit::images;
    const auto reference = checkFormats();
    if (reference.status != "pass") {
        std::cerr << "Serial reference failed: " << reference.observed << '\n';
        return 1;
    }
    for (unsigned count : {1, 2, 4, 8}) {
        std::atomic<unsigned> ready{0};
        std::atomic<bool> stop{false};
        std::vector<std::thread> team;
        std::vector<std::string> failures(count);
        team.reserve(count);
        try {
            for (unsigned i = 0; i < count; ++i) {
                team.emplace_back([&, i] {
                    ++ready;
                    while (ready != count) {
                        if (stop) return;
                        std::this_thread::yield();
                    }
                    for (int j = 0; j < 16; ++j) {
                        auto trial = checkFormats();
                        if (trial.status != "pass" || trial.observed != reference.observed) {
                            failures[i] = "trial " + std::to_string(j + 1) + " " + trial.status + " " + trial.observed;
                            return;
                        }
                    }
                });
            }
        } catch (const std::system_error& error) {
            stop = true;
            for (auto& worker : team) worker.join();
            std::cerr << "Could not start " << count << " threads: " << error.what() << '\n';
            return 3;
        }
        for (auto& worker : team) worker.join();
        for (unsigned i = 0; i < count; ++i) {
            if (failures[i].empty()) continue;
            std::cerr << "Worker " << i + 1 << " of " << count << ", " << failures[i]
                      << "\nExpected " << reference.observed << '\n';
            return 2;
        }
        std::cout << count << " threads, " << count * 16 << " reports matched the serial reference\n";
    }
    std::cout << reference.observed << '\n';
}
