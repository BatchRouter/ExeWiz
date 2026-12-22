#pragma once
#include "check.hpp"
#include <atomic>
#include <mutex>
#include <thread>
#include <vector>

namespace orbit {
std::string_view title(std::string_view id);

struct Trial;

struct Schedule {
    unsigned cpus = 0, workers = 0, peak = 0, batches = 0;
    std::int64_t elapsedUs = 0, queueUs = 0;
    unsigned delivered = 0, afterCancel = 0;
};

// Desktop executables can supply native process checks. Mobile app targets
// do not expose a child-process command line.
using ChildCheck = Check (*)(std::string_view, std::uint32_t, const std::atomic<bool>&);

class Suite {
    ChildCheck children_;
    mutable std::mutex guard_;
    std::vector<Check> rows_;
    std::thread worker_;
    std::atomic<bool> stop_{false}, running_{false};
    std::uint32_t seed_ = 0;
    std::string selection_;
    Schedule schedule_;
    std::string graphics_;
    void dispatch(unsigned workers, bool load);

public:
    explicit Suite(ChildCheck children = nullptr);
    ~Suite();
    static constexpr unsigned maxWorkers = 8;
    void start(std::uint32_t seed, std::string id = {}, unsigned jobs = 0);
    Schedule schedule() const;
    void cancel();
    bool running() const { return running_; }
    std::vector<Check> snapshot() const;
    void record(Check check);
    void captureGraphics(const Trial &trial, std::string_view renderer, std::string_view version);
    // Rendering can continue after the background worker has finished.
    std::string json(bool measuring = false) const;
    bool complete() const;
};
}
