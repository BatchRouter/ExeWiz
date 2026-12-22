#include "process.hpp"
#include <algorithm>
#include <array>
#include <chrono>
#include <condition_variable>
#include <mutex>
#include <thread>
#include <numeric>
#include <random>
#include <vector>

namespace orbit {
namespace {
std::uint64_t sumRange(const std::uint32_t *data, std::size_t n) {
    if (n <= 64) return std::accumulate(data, data + n, std::uint64_t{0});
    return sumRange(data, n/2) + sumRange(data + n/2, n - n/2);
}
}

bool checkLoadBatch(std::uint32_t seed, unsigned batch) {
    constexpr unsigned size = 16384;
    const unsigned base = batch * size;
    std::vector<std::uint32_t> data(size);
    std::iota(data.begin(), data.end(), base);
    std::mt19937 engine(seed ^ batch);
    std::shuffle(data.begin(), data.end(), engine);
    if (sumRange(data.data(), data.size()) != std::uint64_t(size) * (2*base + size-1) / 2)
        return false;
    std::sort(data.begin(), data.end());
    for (unsigned i = 0; i < size; ++i)
        if (data[i] != base+i) return false;
    return true;
}

Check checkProcess(std::string_view id, std::uint32_t seed) {
    using namespace std::chrono;
    if (id == "P03") {
        const auto begin = steady_clock::now();
        std::this_thread::sleep_until(begin + milliseconds(20));
        const auto elapsed = duration_cast<microseconds>(steady_clock::now() - begin).count();
        return {"P03", elapsed >= 20000 ? "pass" : "fail", "At least 20000 us on a steady clock",
                std::to_string(elapsed) + " us"};
    }
    if (id == "P06")
        return {"P06", "pending", "Keyboard, resize, color, redirection and crash recovery",
                "A separate terminal must observe the desktop --tui session and verify restoration after exit"};
    if (id != "P04")
        return {std::string(id), "pending", "Independent process and lifecycle checks",
                "Needs an external launch or host event"};
    // Two producers use one bounded ring. The consumer verifies each ticket once.
    std::mutex mutex;
    std::condition_variable changed;
    std::array<unsigned, 7> ring{};
    std::array<unsigned, 128> counts{};
    unsigned head = 0, size = 0, received = 0;
    const auto deadline = steady_clock::now() + seconds(3);
    bool stop = false;
    auto produce = [&](unsigned first) {
        for (unsigned i = first; i < counts.size(); i += 2) {
            std::unique_lock<std::mutex> lock(mutex);
            if (!changed.wait_until(lock, deadline, [&]{ return stop || size < ring.size(); }) || stop) return;
            ring[(head + size++) % ring.size()] = i ^ seed;
            changed.notify_all();
        }
    };
    std::thread a(produce, 0), b;
    try { b = std::thread(produce, 1); }
    catch (...) {
        { std::lock_guard<std::mutex> lock(mutex); stop = true; }
        changed.notify_all();
        a.join();
        throw;
    }
    {
        std::unique_lock<std::mutex> lock(mutex);
        while (received < counts.size() && changed.wait_until(lock, deadline, [&]{return size > 0;})) {
            const unsigned value = ring[head] ^ seed;
            if (value >= counts.size()) break;
            ++counts[value];
            ++received;
            head = (head + 1) % ring.size();
            --size;
            changed.notify_all();
        }
        stop = true;
    }
    changed.notify_all();
    a.join();
    b.join();
    const auto once = std::count(counts.begin(), counts.end(), 1u);
    return {"P04", once == 128 ? "pass" : "fail", "128 distinct messages and joined workers",
            std::to_string(once) + "/128 received exactly once, both workers joined"};
}
}
