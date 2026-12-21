#include "storage.hpp"
#include "logic.hpp"
#include <algorithm>
#include <chrono>
#include <fstream>
#include <random>
#include <stdexcept>
#include <vector>

namespace orbit {
namespace {
namespace fs = std::filesystem;
using Bytes = std::vector<std::uint8_t>;

struct Scratch {
    fs::path dir;
    Scratch() {
        const auto base = fs::temp_directory_path();
        std::random_device random;
        for (int i = 0; i != 16; ++i) {
            dir = base / ("orbit-" + std::to_string(random()) + "-" + std::to_string(random()));
            if (fs::create_directory(dir)) return;
        }
        throw std::runtime_error("Unable to create a private test directory");
    }
    ~Scratch() {
        std::error_code ec;
        fs::remove_all(dir, ec);
    }
    fs::path slot(std::string_view name) const {
        if (name.empty() || name.size() > 32 ||
            name.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789_-") != name.npos)
            throw std::invalid_argument("Invalid slot");
        // A fixed prefix also avoids OS-reserved device filenames.
        auto path = dir / ("slot-" + std::string(name) + ".sav");
        if (fs::is_symlink(path)) throw std::invalid_argument("Linked slot");
        return path;
    }
};

Bytes readBytes(const fs::path &path) {
    std::ifstream input(path, std::ios::binary);
    input.exceptions(std::ios::badbit);
    if (!input) throw std::runtime_error("Missing input");
    Bytes data(mediaSize + 1);
    input.read(reinterpret_cast<char *>(data.data()), std::streamsize(data.size()));
    data.resize(std::size_t(input.gcount()));
    return data;
}

void writeBytes(const fs::path &path, const Bytes &data) {
    std::ofstream output;
    output.exceptions(std::ios::failbit | std::ios::badbit);
    output.open(path, std::ios::binary | std::ios::trunc);
    if (!data.empty()) output.write(reinterpret_cast<const char *>(data.data()), std::streamsize(data.size()));
    output.close();
}
}

// A transform only creates a new file. Never replace the caller's existing data.
int transformFile(const fs::path &input, const fs::path &output) {
    try {
        if (!fs::is_regular_file(fs::symlink_status(input)) ||
            fs::exists(fs::symlink_status(output))) return 2;
        auto data = readBytes(input);
        if (data.size() != mediaSize || !std::equal(mediaHeader.begin(), mediaHeader.end(), data.begin())
            || !transformMedia(data)) return 2;
        // Publish a complete file in one operation without following an output symlink.
        auto temp = output;
        temp += ".partial-" + std::to_string(std::random_device{}());
        if (!fs::create_directory(temp)) return 2;
        std::error_code ec;
        try {
            writeBytes(temp / "data", data);
            fs::create_hard_link(temp / "data", output);
        } catch (...) {
            fs::remove_all(temp, ec);
            return 2;
        }
        fs::remove_all(temp, ec);
        return 0;
    } catch (...) { return 2; }
}

Check checkStorage(std::string_view id, std::uint32_t seed) {
    Check c{std::string(id), "pending", "Preserve exact data", "Needs a separate filesystem fixture"};
    if (id < "S01" || id > "S07") return c;
    try {
        Scratch test;
        const auto slot = test.slot("session-1");
        const auto bytes = makeMedia(seed);
        bool ok = false;
        if (id == "S01") {
            c.expected = "Replace a saved record and read back its final bytes";
            writeBytes(slot, {1, 0, 7});
            writeBytes(test.dir / "new", {2, 0, 9});
            fs::rename(test.dir / "new", slot);
            ok = readBytes(slot) == Bytes({2, 0, 9}) && !fs::exists(test.dir / "new");
            c.observed = "Reopened the private record after replacement";
        } else if (id == "S02") {
            c.expected = "Reject every invalid slot and keep valid names inside the profile";
            writeBytes(slot, bytes);
            int refused = 0;
            for (const auto *name : {"", "..", "../escape", "/root", "file.tmp", "a\\b", "c:/test",
                                     "a b", "012345678901234567890123456789012"}) {
                try { (void)test.slot(name); } catch (const std::invalid_argument &) { ++refused; }
            }
            ok = refused == 9 && slot.parent_path() == test.dir && readBytes(slot) == bytes;
            c.observed = std::to_string(refused) + "/9 invalid slots rejected, control reloaded";
        } else if (id == "S03") {
            c.expected = "Create, rename, read and remove Unicode files";
            auto from = test.dir / fs::u8path(u8"North \u00c5 \u96ea.bin");
            auto to = test.dir / fs::u8path(u8"South \u00e9 \u6771.bin");
            writeBytes(from, bytes);
            fs::rename(from, to);
            ok = !fs::exists(from) && readBytes(to) == bytes && fs::remove(to) && !fs::exists(to);
            c.observed = "Two filenames with spaces, Latin and CJK characters";
        } else if (id == "S04") {
            c.expected = "2000 bytes including the exact 16-byte UTF-8 header";
            writeBytes(slot, bytes);
            const auto back = readBytes(slot);
            ok = back.size() == mediaSize && back == bytes &&
                 std::equal(mediaHeader.begin(), mediaHeader.end(), back.begin());
            c.observed = std::to_string(back.size()) + " bytes read and compared";
        } else if (id == "S05") {
            c.expected = "Reject invalid lengths with code 2 and no output";
            const auto output = test.dir / "out";
            ok = true;
            for (auto size : {0, 1, 15, 16, 1999, 2001}) {
                auto bad = bytes;
                bad.resize(size);
                writeBytes(slot, bad);
                ok &= transformFile(slot, output) == 2 && !fs::exists(output);
            }
            c.observed = "Six invalid sizes tested. Process exit is checked externally.";
        } else if (id == "S06") {
            c.expected = "Check file identity, links, case, normalization, locks and metadata";
            writeBytes(slot, bytes);
            auto link = test.dir / "linked";
            std::error_code ec;
            fs::create_hard_link(slot, link, ec);
            if (!ec && (!fs::equivalent(slot, link) || readBytes(link) != bytes))
                return {c.id, "fail", c.expected, "Hard link does not refer to original bytes"};
            c.status = "blocked";
            c.observed = ec ? "Hard links unavailable" : "Hard link verified. Cross-volume and lock tests pending.";
            return c;
        } else {
            c.expected = "A failed update preserves the last good save";
            writeBytes(slot, bytes);
            writeBytes(test.dir / "interrupted", {1,2});
            if (readBytes(slot) != bytes) return {c.id,"fail",c.expected,"Original record changed"};
            return {c.id, "blocked", c.expected, "Partial write isolated. Needs power loss, quota and denial tests."};
        }
        c.status = ok ? "pass" : "fail";
    } catch (...) {
        c.status = "fail";
        c.observed = "Filesystem operation failed in private test storage";
    }
    return c;
}
}
