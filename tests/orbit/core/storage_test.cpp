#include "storage.hpp"
#include "logic.hpp"
#include <algorithm>
#include <fstream>
#include <iostream>
#include <iterator>
#include <random>
#include <stdexcept>
#ifdef __linux__
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#endif

namespace {
namespace fs = std::filesystem;
using namespace orbit;
using Bytes = std::vector<std::uint8_t>;

void expect(bool success, const char *why) {
    if (!success) throw std::runtime_error(why);
}

template<class Action>
void refuses(Action action) {
    try { action(); } catch (const std::runtime_error &) { return; }
    throw std::runtime_error("Unsafe or invalid operation accepted");
}

struct Fixture {
    fs::path dir = fs::temp_directory_path() / ("orbit-test-" + std::to_string(std::random_device{}()));
    Fixture() { expect(fs::create_directory(dir), "Test directory unavailable"); }
    ~Fixture() {
        std::error_code ec;
        fs::remove_all(dir, ec);
    }
};

void put(const fs::path &path, const Bytes &data) {
    std::ofstream out(path, std::ios::binary);
    out.exceptions(std::ios::badbit | std::ios::failbit);
    if (!data.empty()) out.write(reinterpret_cast<const char *>(data.data()), std::streamsize(data.size()));
    out.close();
}

Bytes get(const fs::path &path) {
    std::ifstream in(path, std::ios::binary);
    expect(bool(in), "Missing test file");
    return Bytes(std::istreambuf_iterator<char>(in), {});
}

void testSaves(const fs::path &dir) {
    const auto path = dir / "tally.sav";
    const auto backup = dir / "tally.previous";
    for (int count : {-1, 1000}) refuses([&] { saveTally(dir, count); });
    refuses([&] { loadTally(dir); });
    refuses([&] { restoreTally(dir); });
    expect(fs::is_empty(dir), "Failed save left a file");
    saveTally(dir, 0);
    const Bytes zero{2, 0, 0, 0xfc, 0xc5, 0x0d, 0x7c};
    const Bytes max{2, 3, 231, 0xe9, 0x86, 0x29, 0x64};
    expect(get(path) == zero && loadTally(dir) == 0, "Zero count or checksum mismatch");
    saveTally(dir, 999);
    expect(get(path) == max && get(backup) == zero && loadTally(dir) == 999, "Upper boundary or backup");
    saveTally(dir, 999);
    expect(get(backup) == zero, "No-op save discarded the previous tally");
    for (const Bytes &invalid : std::vector<Bytes>{{}, {1}, {1, 3, 232}, {1, 0, 5, 1},
                                                  {2, 0, 0}, {2, 0, 0, 0, 0, 0, 0}, Bytes(32768, 2)}) {
        put(path, invalid);
        refuses([&] { loadTally(dir); });
        refuses([&] { saveTally(dir, 3); });
        expect(get(path) == invalid && get(backup) == zero, "Invalid source overwritten");
        expect(restoreTally(dir) == 0 && get(path) == zero, "Invalid save failed to recover");
    }
    const Bytes future{3, 0, 5};
    put(path, future);
    refuses([&] { loadTally(dir); });
    refuses([&] { saveTally(dir, 5); });
    refuses([&] { restoreTally(dir); });
    expect(get(path) == future && get(backup) == zero, "Unknown schema overwritten");
    put(path, max);
    put(backup, {1, 0});
    refuses([&] { restoreTally(dir); });
    refuses([&] { saveTally(dir, 1); });
    expect(get(path) == max && get(backup) == Bytes({1, 0}), "Bad backup not preserved");
    fs::remove(backup);
    fs::create_directory(backup);
    refuses([&] { saveTally(dir, 7); });
    expect(get(path) == max && fs::is_directory(backup), "Directory overwritten");
    fs::remove(backup);
}

void testRestart(const fs::path &dir) {
    const auto pending = dir / "tally.pending";
    const auto path = dir / "tally.sav";
    const auto committed = get(path);
    const auto other = dir / "orbit-123-456";
    fs::create_directory(other);
    put(other / "new", {1, 0, 0});
    for (const Bytes &next : std::vector<Bytes>{{1, 0, 9}, {2, 0, 0, 0xfc, 0xc5, 0x0d, 0x7c}}) {
        for (std::size_t n = 0; n <= next.size(); ++n) {
            put(pending, Bytes(next.begin(), next.begin() + n));
            expect(loadTally(dir) == 999 && get(path) == committed && !fs::exists(pending),
                   "Restart lost a committed save or retained an interrupted write");
        }
    }
    expect(get(other / "new") == Bytes({1, 0, 0}), "Unrelated directory changed");
    for (const Bytes &bad : std::vector<Bytes>{{3}, {2, 4}, {1, 3, 232}, {2, 0, 0, 0}, Bytes(8, 2)}) {
        put(pending, bad);
        refuses([&] { saveTally(dir, 5); });
        expect(get(path) == committed && get(pending) == bad, "Unknown staging data overwritten");
    }
    fs::remove(pending);
    fs::create_directory(pending);
    refuses([&] { saveTally(dir, 5); });
    expect(fs::is_directory(pending), "Unexpected directory removed");
    fs::remove(pending);
    std::error_code ec;
    fs::create_hard_link(path, pending, ec);
    if (!ec) {
        refuses([&] { saveTally(dir, 5); });
        expect(get(path) == committed && fs::equivalent(path, pending), "Pending hard link changed");
        fs::remove(pending);
    }
    fs::create_symlink(path, pending, ec);
    if (!ec) {
        refuses([&] { saveTally(dir, 5); });
        expect(get(path) == committed && fs::is_symlink(pending), "Pending link changed");
        fs::remove(pending);
    }
}

void testLinksAndOutputs(const fs::path &dir) {
    const auto input = dir / "input";
    const auto output = dir / "output";
    const auto alias = dir / "alias";
    const auto path = dir / "tally.sav";
    const auto backup = dir / "tally.previous";
    const auto payload = makeMedia(42);
    auto want = payload;
    expect(transformMedia(want), "Media fixture");
    auto bad = payload;
    bad[1] ^= 0x40;
    put(input, bad);
    expect(transformFile(input, output) == 2 && !fs::exists(output), "Bad header published");
    put(input, payload);
    expect(transformFile(input, input) == 2 && get(input) == payload, "Input overwritten");
    expect(transformFile(input, dir) == 2 && transformFile(dir, output) == 2, "Directory accepted");
    expect(transformFile(input, output) == 0 && get(output) == want && get(input) == payload,
           "Normal transform failed");
    expect(transformFile(input, output) == 2 && get(output) == want, "Existing output replaced");
    std::error_code ec;
    fs::create_hard_link(path, backup, ec);
    if (!ec) {
        const auto before = get(path);
        refuses([&] { saveTally(dir, 7); });
        expect(get(path) == before && get(backup) == before, "Hard-linked save changed");
        fs::remove(backup);
    }
    fs::create_symlink(input, alias, ec);
    if (ec) {
        std::cout << "Symlink controls blocked, OS code " << ec.value() << '\n';
        return;
    }
    fs::remove(output);
    expect(transformFile(alias, output) == 2 && !fs::exists(output), "Symlink input accepted");
    expect(transformFile(input, alias) == 2 && get(input) == payload, "Symlink output followed");
    fs::create_symlink(output, backup);
    expect(transformFile(input, backup) == 2 && !fs::exists(output) && fs::is_symlink(backup),
           "Dangling link overwritten");
    refuses([&] { saveTally(dir, 7); });
    fs::remove(backup);
    fs::rename(path, backup);
    fs::create_symlink(backup, path);
    const auto before = get(backup);
    refuses([&] { saveTally(dir, 7); });
    refuses([&] { loadTally(dir); });
    refuses([&] { restoreTally(dir); });
    expect(get(backup) == before && fs::is_symlink(path), "Symlink save changed its target");
    const auto linked = dir / "directory-link";
    fs::create_directory_symlink(dir, linked, ec);
    if (!ec) {
        refuses([&] { saveTally(linked, 33); });
        expect(transformFile(input, linked / "output") == 2 && !fs::exists(output),
               "Symlink output directory followed");
    }
}

// Explicit opt-in only. Anonymous Linux tmpfs has sparse holes by construction.
// Never fall back to seeking past 4 GiB on a user's filesystem.
int sparse() {
#if defined(__linux__) && defined(MFD_CLOEXEC)
    if (sizeof(off_t) < 8) return 77;
    const int fd = memfd_create("orbit-sparse", MFD_CLOEXEC);
    if (fd < 0) return 77;
    constexpr std::int64_t boundary = std::int64_t(1) << 32;
    const char marker[] = "abcdefgh";
    char result[sizeof(marker) - 1]{};
    char hole = 1;
    struct stat stats{};
    const bool ok = pwrite(fd, marker, 8, boundary - 4) == 8 &&
                    fstat(fd, &stats) == 0 && stats.st_size == boundary + 4 &&
                    stats.st_blocks <= 256 && pread(fd, &hole, 1, boundary / 2) == 1 && hole == 0 &&
                    pread(fd, result, 8, boundary - 4) == 8 && std::equal(result, result + 8, marker);
    close(fd);
    if (ok) std::cout << "S09 Linux memfd " << stats.st_size << " bytes, " << 512 * stats.st_blocks
                      << " allocated bytes, zero hole and boundary marker verified\n";
    return ok ? 0 : 1;
#else
    return 77;
#endif
}
}

int main(int argc, char **argv) {
    if (argc == 2 && std::string_view(argv[1]) == "--sparse") return sparse();
    if (argc != 1) return 2;
    try {
        for (auto id : {"S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09", "S10"}) {
            const auto row = orbit::checkStorage(id, 42);
            std::cout << id << " " << row.status << " " << row.observed << '\n';
            expect(row.id == id && !row.expected.empty() && !row.observed.empty(), "Incomplete report");
            expect(row.status == (row.id <= "S05" || row.id == "S10" ? "pass" : "blocked"), "Unexpected storage result");
        }
        expect(orbit::checkStorage("unknown", 42).status == "pending", "Unknown ID accepted");
        Fixture fixture;
        testSaves(fixture.dir);
        testRestart(fixture.dir);
        testLinksAndOutputs(fixture.dir);
    } catch (const std::exception &error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
