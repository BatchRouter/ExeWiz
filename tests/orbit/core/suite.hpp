#pragma once
#include "check.hpp"
#include <atomic>
#include <mutex>
#include <thread>
#include <vector>

namespace orbit {
std::string_view title(std::string_view id);

class Suite {
    mutable std::mutex guard_;
    std::vector<Check> rows_;
    std::thread worker_;
    std::atomic<bool> stop_{false}, running_{false};
    std::uint32_t seed_ = 0;
    std::string selection_;
public:
    Suite();
    ~Suite();
    void start(std::uint32_t seed, std::string id = {});
    void cancel();
    bool running() const { return running_; }
    std::vector<Check> snapshot() const;
    void record(Check check);
    std::string json() const;
    bool complete() const;
};
}
