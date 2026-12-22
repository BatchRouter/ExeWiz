#include "mailbox.hpp"
#include <algorithm>
#include <array>
#include <chrono>
#include <condition_variable>
#include <mutex>
#include <stdexcept>
#include <thread>

namespace orbit {
namespace {
constexpr unsigned producers = 4, tickets = 256, total = producers * tickets;
using Clock = std::chrono::steady_clock;
using Lock = std::unique_lock<std::mutex>;

class Mailbox {
    const std::atomic<bool>& stop;
    const Clock::time_point deadline = Clock::now() + std::chrono::seconds(10);
    std::mutex guard;
    std::condition_variable readable, writable;
    unsigned slot = total, waiting = 0, cancel = producers, finished = 0;
    bool aborted = false, acknowledgedStop = false;
    std::array<bool, total> accepted{}, delivered{};
    std::atomic<unsigned> published{0};

    void wakeAll() {
        readable.notify_all();
        writable.notify_all();
    }

    template<class Ready>
    bool wait(Lock& lock, std::condition_variable& cv, Ready ready) {
        while (!aborted && !stop && !ready()) {
            const auto now = Clock::now();
            if (now >= deadline) {
                aborted = true;
                wakeAll();
                break;
            }
            cv.wait_until(lock, std::min(deadline, now + std::chrono::milliseconds(50)));
        }
        return !aborted && !stop;
    }

public:
    explicit Mailbox(const std::atomic<bool>& stopping) : stop(stopping) {}

    void produce(unsigned producer) {
        Lock lock(guard);
        for (unsigned index = 0; index < tickets; ++index) {
            if (slot != total) {
                ++waiting;
                if (waiting == producers) readable.notify_one();
                const bool ready = wait(lock, writable, [&] { return slot == total || cancel == producer; });
                --waiting;
                if (!ready) break;
            }
            if (stop || aborted) break;
            if (cancel == producer) {
                acknowledgedStop = true;
                break;
            }
            slot = producer * tickets + index;
            accepted[slot] = true;
            ++published;
            readable.notify_one();
        }
        ++finished;
        readable.notify_one();
    }

    void abort() {
        Lock lock(guard);
        aborted = true;
        wakeAll();
    }

    // Only the consumer calls this. Re-enter the mailbox to validate each receipt.
    void acknowledge(unsigned ticket) {
        Lock lock(guard);
        if (ticket >= total || !accepted[ticket] || delivered[ticket])
            throw std::runtime_error("Invalid or duplicate queue receipt");
        delivered[ticket] = true;
    }

    template<class Consumer>
    void drain(bool cancelProducer, Consumer consume) {
        Lock lock(guard);
        // No consumer can run until all four producers wait on the occupied slot.
        if (!wait(lock, readable, [&] { return waiting == producers && slot != total; }))
            throw std::runtime_error("Queue did not reach backpressure");
        if (cancelProducer) {
            cancel = slot / tickets;
            writable.notify_all();
            if (!wait(lock, readable, [&] { return acknowledgedStop; }))
                throw std::runtime_error("Blocked producer did not acknowledge cancellation");
        }
        for (;;) {
            if (!wait(lock, readable, [&] { return slot != total || finished == producers; }))
                throw std::runtime_error("Queue drain interrupted");
            if (slot == total) return;
            const auto id = slot;
            slot = total;
            writable.notify_one();
            lock.unlock();
            consume(id);
            lock.lock();
        }
    }

    unsigned verify(bool cancelProducer) const {
        const unsigned expected = cancelProducer ? total - tickets + 1 : total;
        if (aborted || finished != producers || waiting || slot != total || published != expected ||
            acknowledgedStop != cancelProducer || accepted != delivered ||
            std::count(delivered.begin(), delivered.end(), true) != expected)
            throw std::runtime_error("Queue accounting mismatch");
        for (unsigned i = 0; i < total; ++i) {
            if (delivered[i] != (i / tickets != cancel || i % tickets == 0))
                throw std::runtime_error("Unexpected ticket after producer cancellation");
        }
        return published;
    }
};
}

unsigned exerciseMailbox(const std::atomic<bool>& stop, bool cancelProducer, Receipt receive) {
    Mailbox queue(stop);
    std::array<std::thread, producers> workers;
    auto join = [&] {
        for (auto& worker : workers) if (worker.joinable()) worker.join();
    };
    try {
        for (unsigned i = 0; i < producers; ++i)
            workers[i] = std::thread([&, i] {
                try { queue.produce(i); }
                catch (...) { queue.abort(); }
            });
        queue.drain(cancelProducer, [&](unsigned id) {
            const auto receipt = receive(id);
            if (receipt != id) throw std::runtime_error("Wrong queue receipt");
            queue.acknowledge(receipt);
        });
    } catch (...) {
        queue.abort();
        join();
        throw;
    }
    join();
    return queue.verify(cancelProducer);
}
}
