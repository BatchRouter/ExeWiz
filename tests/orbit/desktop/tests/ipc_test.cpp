#include "transport.hpp"
#include <array>
#include <future>
#include <iostream>
#include <stdexcept>

namespace {
using namespace std::literals;
constexpr auto frame = "\0\3A\0\xff"sv;

void reject(std::string_view wire, std::string_view reason) {
    try {
        orbit::checkLocalFrame(wire);
    } catch (const std::runtime_error& error) {
        if (error.what() == reason) return;
        throw;
    }
    throw std::runtime_error("Accepted malformed frame: " + std::string(reason));
}
}

int main() {
    try {
        std::array<std::future<void>, 4> workers;
        for (auto& worker : workers) {
            worker = std::async(std::launch::async, [] {
                for (int i = 0; i < 32; ++i) orbit::checkLocalFrame(frame);
            });
        }
        for (auto& worker : workers) worker.get();
        for (std::size_t n = 0; n < frame.size(); ++n)
            reject(frame.substr(0, n), n < 2 ? "IPC truncated length" : "IPC truncated payload");
        reject("\3\0A\0\xff"sv, "IPC incorrect length");
        reject("\0\3A\1\xff"sv, "IPC payload mismatch");
        reject("\0\3A\0\xff\0"sv, "IPC trailing data");
        orbit::checkLocalFrame(frame);
        std::cout << "4 workers, 128 frames, 8 rejected controls and recovery verified\n";
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
