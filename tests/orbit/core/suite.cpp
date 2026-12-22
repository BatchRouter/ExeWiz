#include "suite.hpp"
#include "model.hpp"
#include "abi/probe.hpp"
#include "logic.hpp"
#include "network.hpp"
#include "transport.hpp"
#include "process.hpp"
#include "mailbox.hpp"
#include "storage.hpp"

#include <algorithm>
#include <array>
#if defined(__linux__) && !defined(__ANDROID__)
#include <sched.h>
#endif
#include <chrono>
#include <sstream>
#include <stdexcept>
#include <system_error>
#include <utility>

namespace orbit {
namespace {
struct Definition { const char *id; const char *label; };
constexpr Definition catalog[] = {
#include "cases.inc"
};
static_assert(std::size(catalog) == 83);

std::vector<Check> initial(std::string_view selection) {
    std::vector<Check> rows;
    for (const auto &item : catalog) {
        if (selection.empty() || item.id == selection)
            rows.push_back({item.id, "pending", item.label, "Not run"});
    }
    return rows;
}

std::string quote(std::string_view value) {
    constexpr char digits[] = "0123456789abcdef";
    std::string out = "\"";
    for (unsigned char c : value) {
        if (c == '"' || c == '\\') out += '\\';
        if (c == '\n') out += "\\n";
        else if (c == '\t') out += "\\t";
        else if (c < 32) {
            out += "\\u00";
            out += digits[c >> 4];
            out += digits[c & 15];
        } else out += static_cast<char>(c);
    }
    return out + '"';
}

Check local(std::string_view id, std::uint32_t seed) {
    if (id == "B09" || id == "B10") return checkExtension(id);
    if (id.front() == 'L' || id == "G05" || id == "A01") return checkLogic(id, seed);
    if ((id >= "N01" && id <= "N05") || id == "N12") return checkNetwork(id, seed);
    if (id >= "N06" && id <= "N11") return checkTransport(id, seed);
    if (id.front() == 'S') return checkStorage(id, seed);
    if (id.front() == 'P') return checkProcess(id, seed);
    const auto pending = [&](const char *why) {
        return Check{std::string(id), "pending", std::string(title(id)), why};
    };
    if (id.front() == 'B') return pending("Needs a separate build and compiler check");
    if (id.front() == 'R') return pending("Needs installation or device evidence");
    if (id.front() == 'U') return pending("Needs interaction or accessibility evidence");
    if (id >= "G01" && id <= "G04") return pending("Waiting for a rendered trial");
    if (id.front() == 'A') return pending("Needs media and device checks");
    return pending("Additional fixture required");
}
}

std::string_view title(std::string_view id) {
    for (const auto &row : catalog)
        if (id == row.id) return row.label;
    return {};
}

Suite::Suite(ChildCheck children) : children_(children), rows_(initial("")) {}

Suite::~Suite() {
    cancel();
    if (worker_.joinable()) worker_.join();
}

Schedule Suite::schedule() const {
    std::lock_guard<std::mutex> lock(guard_);
    return schedule_;
}

void Suite::start(std::uint32_t seed, std::string id, unsigned jobs) {
    if (jobs > maxWorkers) throw std::invalid_argument("Too many workers");
    if (!id.empty() && title(id).empty()) throw std::invalid_argument("Unknown case");
    if (running_) return;
    if (worker_.joinable()) worker_.join();
    auto cpus = std::max(1u, std::thread::hardware_concurrency());
#if defined(__linux__) && !defined(__ANDROID__)
    cpu_set_t allowed;
    if (sched_getaffinity(0, sizeof(allowed), &allowed) == 0)
        cpus = std::max(1, CPU_COUNT(&allowed));
#endif
    const bool load = id.empty() || id == "P08";
    const unsigned workers = load ? std::min(cpus, jobs ? jobs : maxWorkers) : 1;
    {
        std::lock_guard<std::mutex> lock(guard_);
        rows_ = initial(id);
        graphics_.clear();
        schedule_ = {cpus, workers};
        seed_ = seed;
        selection_ = id;
        stop_ = false;
        running_ = true;
    }
    try {
        worker_ = std::thread([this, workers, load] {
            dispatch(workers, load);
            running_ = false;
        });
    } catch (...) {
        running_ = false;
        throw;
    }
}

void Suite::dispatch(unsigned workers, bool load) {
    using namespace std::chrono;
    const auto begin = steady_clock::now();
    std::atomic<unsigned> next{0}, active{0}, peak{0}, batches{0};
    std::atomic<bool> failed{false};
    const unsigned count = load ? loadBatches : 0;
    const auto perform = [&] {
        while (!stop_) {
            const unsigned index = next++;
            if (index >= count + std::size(catalog)) break;
            if (index < count) {
                const unsigned busy = ++active;
                unsigned high = peak;
                while (high < busy && !peak.compare_exchange_weak(high, busy)) {}
                try {
                    if (!checkLoadBatch(seed_, index)) failed = true;
                    ++batches;
                } catch (...) {
                    failed = true;
                }
                --active;
                continue;
            }
            const auto &item = catalog[index - count];
            if ((!selection_.empty() && selection_ != item.id) || std::string_view(item.id) == "P08") continue;
            try {
                const std::string_view id = item.id;
                auto result = children_ && (id == "P01" || id == "P02" || id == "S06")
                    ? children_(id, seed_, stop_) : local(id, seed_);
                if (result.id != item.id) throw std::runtime_error("Mismatched check ID");
                record(std::move(result));
            } catch (...) {
                record({item.id, "fail", item.label, "Unexpected exception in this check"});
            }
        }
    };
    // This background thread also drains the fixed queue. Never wait for the UI thread.
    std::array<std::thread, maxWorkers - 1> helpers;
    unsigned started = 1;
    for (; started < workers && !stop_; ++started) {
        try { helpers[started-1] = std::thread(perform); }
        catch (const std::system_error &) { break; }
    }
    perform();
    for (auto &thread : helpers) if (thread.joinable()) thread.join();
    {
        std::lock_guard<std::mutex> lock(guard_);
        schedule_.workers = started;
        schedule_.peak = peak;
        schedule_.batches = batches;
        schedule_.elapsedUs = duration_cast<microseconds>(steady_clock::now() - begin).count();
    }
    if (!load || stop_) return;
    bool ok = !failed && batches == count;
    std::string detail = "Workload mismatch or exception";
    if (ok) {
        const auto start = steady_clock::now();
        try {
            auto receipt = [](unsigned id) { return id; };
            const auto delivered = exerciseMailbox(stop_, false, receipt);
            if (stop_) return;
            const auto afterCancel = exerciseMailbox(stop_, true, receipt);
            const auto elapsed = duration_cast<microseconds>(steady_clock::now() - start).count();
            detail = "Queue delivered " + std::to_string(delivered) + " then " + std::to_string(afterCancel)
                + " after cancellation. External race and leak checks required";
            std::lock_guard<std::mutex> lock(guard_);
            schedule_.delivered = delivered;
            schedule_.afterCancel = afterCancel;
            schedule_.queueUs = elapsed;
        } catch (const std::exception& e) {
            ok = false;
            detail = e.what();
        }
    }
    record({"P08", ok ? "blocked" : "fail", "Parallel batches and exactly-once queue delivery",
            std::to_string(batches) + "/" + std::to_string(count) + " batches, peak " +
            std::to_string(peak) + " concurrent tasks. " + detail});
}

void Suite::cancel() {
    std::lock_guard<std::mutex> lock(guard_);
    stop_ = true;
    for (auto &row : rows_) if (row.status == "pending") {
        row.status = "cancelled";
        row.observed = "Run cancelled";
    }
}

void Suite::record(Check check) {
    std::lock_guard<std::mutex> lock(guard_);
    if (stop_) return;
    for (auto &row : rows_) if (row.id == check.id) {
        // The render thread can finish a case before the worker reaches it.
        if (check.status == "pending" && row.status != "pending") return;
        row = std::move(check);
        return;
    }
}

std::vector<Check> Suite::snapshot() const {
    std::lock_guard<std::mutex> lock(guard_);
    return rows_;
}

bool Suite::complete() const {
    std::lock_guard<std::mutex> lock(guard_);
    return !running_ && !stop_ && !rows_.empty() &&
        std::all_of(rows_.begin(), rows_.end(), [](const Check &c) { return c.status == "pass"; });
}

void Suite::captureGraphics(const Trial &trial, std::string_view renderer, std::string_view version) {
    if (!trial.done) throw std::invalid_argument("Incomplete frame trial");
    std::ostringstream data;
    data.imbue(std::locale::classic());
    data << "{\"renderer\":" << quote(renderer) << ",\"glVersion\":" << quote(version) << ',';
    trial.writeMeasurements(data);
    data << '}';
    std::lock_guard<std::mutex> lock(guard_);
    if (!stop_) graphics_ = data.str();
}

std::string Suite::json(bool measuring) const {
    std::lock_guard<std::mutex> lock(guard_);
    std::ostringstream stream;
    stream.imbue(std::locale::classic());
    stream << "{\n  \"schema\":1,\"language\":\"C++\",\"seed\":" << seed_
           << ",\"selection\":" << quote(selection_) << ",\"running\":" << (measuring || running_ ? "true" : "false")
           << ",\"parallel\":{\"logical_cpus\":" << schedule_.cpus
           << ",\"workers\":" << schedule_.workers << ",\"peak_tasks\":" << schedule_.peak
           << ",\"batches\":" << schedule_.batches << ",\"elapsed_us\":" << schedule_.elapsedUs
           << ",\"queue_us\":" << schedule_.queueUs << ",\"queue_delivered\":" << schedule_.delivered
           << ",\"queue_after_cancel\":" << schedule_.afterCancel << '}';
    if (!graphics_.empty()) stream << ",\"graphics\":" << graphics_;
    stream << ",\"cases\":[\n";
    bool first = true;
    for (const auto &row : rows_) {
        if (!first) stream << ",\n";
        first = false;
        stream << "    {\"id\":" << quote(row.id) << ",\"name\":" << quote(title(row.id))
               << ",\"status\":" << quote(row.status) << ",\"expected\":" << quote(row.expected)
               << ",\"observed\":" << quote(row.observed) << "}";
    }
    stream << "\n  ]\n}\n";
    return stream.str();
}
}
