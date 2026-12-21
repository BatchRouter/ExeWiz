#include "suite.hpp"
#include "logic.hpp"
#include "network.hpp"
#include "transport.hpp"
#include "process.hpp"
#include "storage.hpp"

#include <algorithm>
#include <chrono>
#include <sstream>
#include <stdexcept>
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

Suite::Suite() : rows_(initial("")) {}

Suite::~Suite() {
    cancel();
    if (worker_.joinable()) worker_.join();
}

void Suite::start(std::uint32_t seed, std::string id) {
    if (!id.empty() && title(id).empty()) throw std::invalid_argument("Unknown case");
    if (running_) return;
    if (worker_.joinable()) worker_.join();
    {
        std::lock_guard<std::mutex> lock(guard_);
        rows_ = initial(id);
        seed_ = seed;
        selection_ = id;
        stop_ = false;
        running_ = true;
    }
    try {
        worker_ = std::thread([this, seed, id] {
            for (const auto &item : catalog) {
                if (stop_) break;
                if (!id.empty() && id != item.id) continue;
                try {
                    auto result = local(item.id, seed);
                    if (result.id != item.id) throw std::runtime_error("Mismatched check ID");
                    record(std::move(result));
                } catch (...) {
                    record({item.id, "fail", item.label, "Unexpected exception in this check"});
                }
            }
            running_ = false;
        });
    } catch (...) {
        running_ = false;
        throw;
    }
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

std::string Suite::json(bool measuring) const {
    std::lock_guard<std::mutex> lock(guard_);
    std::ostringstream stream;
    stream.imbue(std::locale::classic());
    stream << "{\n  \"schema\":1,\"language\":\"C++\",\"seed\":" << seed_
           << ",\"selection\":" << quote(selection_) << ",\"running\":" << (measuring || running_ ? "true" : "false")
           << ",\"cases\":[\n";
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
