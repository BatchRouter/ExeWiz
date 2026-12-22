#include "storage.hpp"
#include "scratch.hpp"
#include "database.hpp"
#include "logic.hpp"
#include <algorithm>
#include <array>
#include <cerrno>
#include <cstdio>
#include <memory>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <io.h>
#else
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#endif
#include <fstream>
#include <iterator>
#include <random>
#include <stdexcept>
#include <vector>

namespace orbit {
namespace {
namespace fs = std::filesystem;
using Bytes = std::vector<std::uint8_t>;

Bytes readBytes(const fs::path &path, std::size_t limit = mediaSize) {
    std::ifstream input(path, std::ios::binary);
    input.exceptions(std::ios::badbit);
    if (!input) throw std::runtime_error("Missing input");
    Bytes data(limit + 1);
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

void require(bool condition, const char *why) {
    if (!condition) throw std::runtime_error(why);
}

std::uint32_t checksum(const Bytes &data) {
    std::uint32_t crc = 0xffffffffu;
    for (auto byte : data) {
        crc ^= byte;
        for (int bit = 0; bit < 8; ++bit)
            crc = (crc >> 1) ^ ((crc & 1u) ? 0xedb88320u : 0u);
    }
    return ~crc;
}

void appendChecksum(Bytes &record, std::uint32_t crc) {
    for (int shift : {24, 16, 8, 0}) record.push_back(std::uint8_t(crc >> shift));
}

Bytes encode(int count) {
    require(count >= 0 && count <= 999, "Tally out of range");
    Bytes record{2, std::uint8_t(count >> 8), std::uint8_t(count)};
    appendChecksum(record, checksum(record));
    return record;
}

int decode(const Bytes &record) {
    require(record.size() >= 3, "Truncated tally");
    const int count = 256 * record[1] + record[2];
    require(count <= 999 && ((record[0] == 1 && record.size() == 3) || record == encode(count)),
            "Invalid tally version, size, count or checksum");
    return count;
}

bool present(const fs::path &path) {
    const auto status = fs::symlink_status(path);
    if (!fs::exists(status)) return false;
    require(fs::is_regular_file(status) && fs::hard_link_count(path) == 1, "Unsafe save file");
    return true;
}

fs::path current(const fs::path &dir) {
    require(!dir.empty() && fs::is_directory(fs::symlink_status(dir)), "Invalid profile directory");
    return dir / "tally.sav";
}

// These barriers simulate an interrupted writer. No reader opens the staging
// file. Even a failed replacement leaves either the old or the complete new file.
enum class Stop { none, created, partial, flushed, published };
struct Interrupted {};

// The profile lock covers both tally files. Only reclaim our reserved staging
// file, never scan the profile or follow a link to a different file.
void discardPending(const fs::path &dir) {
    const auto temp = dir / "tally.pending";
    if (!present(temp)) return;
    const auto bytes = readBytes(temp, 7);
    if (!bytes.empty()) {
        require(bytes[0] == 1 || bytes[0] == 2, "Unrecognized pending save");
        const std::size_t size = bytes[0] == 1 ? 3 : 7;
        require(bytes.size() <= size && (bytes.size() < 2 || bytes[1] <= 3), "Invalid pending save");
        if (bytes.size() >= 3) {
            const int count = 256 * bytes[1] + bytes[2];
            require(count <= 999, "Invalid pending tally");
            if (bytes[0] == 2) {
                const auto full = encode(count);
                require(std::equal(bytes.begin(), bytes.end(), full.begin()), "Invalid pending checksum");
            }
        }
    }
    fs::remove(temp);
}

#ifndef _WIN32
int syncError(int fd) {
    while (::fsync(fd) != 0)
        if (errno != EINTR) return errno;
    return 0;
}

void syncDirectory(const fs::path &directory) {
    const int fd = ::open(directory.c_str(), O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) throw std::system_error(errno, std::generic_category(), "Open save directory");
    const int error = syncError(fd);
    const int closed = ::close(fd);
    if (error || closed)
        throw std::system_error(error ? error : errno, std::generic_category(), "Sync save directory");
}
#endif

void syncStaging(std::FILE *file) {
    require(std::fflush(file) == 0, "Failed to flush staging file");
#ifdef _WIN32
    const int error = _commit(_fileno(file)) == 0 ? 0 : errno;
#else
    const int error = syncError(::fileno(file));
#endif
    if (error) throw std::system_error(error, std::generic_category(), "Sync staging file");
}

void publish(const fs::path &dest, const Bytes &data, Stop stop = Stop::none,
             const char *stagingName = "tally.pending") {
    const auto temp = dest.parent_path() / stagingName;
#ifdef _WIN32
    auto *raw = _wfopen(temp.c_str(), L"wbx");
#else
    auto *raw = std::fopen(temp.c_str(), "wbx");
#endif
    if (!raw) throw std::system_error(errno, std::generic_category(), "Create staging file");
    try {
        const auto close = [](std::FILE *file) { std::fclose(file); };
        std::unique_ptr<std::FILE, decltype(close)> out(raw, close);
        if (stop == Stop::created) throw Interrupted{};
        const auto n = stop == Stop::partial ? data.size() / 2 : data.size();
        require(std::fwrite(data.data(), 1, n, raw) == n, "Incomplete staging write");
        if (stop == Stop::partial) throw Interrupted{};
        syncStaging(raw);
        require(std::fclose(out.release()) == 0, "Failed to close staging file");
        if (stop == Stop::flushed) throw Interrupted{};
#ifdef _WIN32
        if (!MoveFileExW(temp.c_str(), dest.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH))
            throw std::system_error(int(GetLastError()), std::system_category(), "Replace save");
#else
        fs::rename(temp, dest);
#endif
    } catch (...) {
        std::error_code ec;
        fs::remove(temp, ec);
        throw;
    }
#ifndef _WIN32
    // Once the rename succeeds a sync error means visibility is known but
    // durability is uncertain. Never roll back or remove the published file.
    syncDirectory(dest.parent_path());
#endif
    if (stop == Stop::published) throw Interrupted{};
}

void replaceTally(const fs::path &dir, int count, Stop stop = Stop::none) {
    const auto record = encode(count);
    const auto path = current(dir);
    discardPending(dir);
    const auto previous = dir / "tally.previous";
    if (present(previous)) decode(readBytes(previous));
    if (present(path)) {
        const auto old = readBytes(path);
        decode(old);
        if (old == record) {
#ifndef _WIN32
            // A retry can follow a directory sync error after publication.
            syncDirectory(dir);
#endif
            return;
        }
        publish(previous, old);
    }
    publish(path, record, stop);
}
}

void saveTally(const fs::path &dir, int count) {
    replaceTally(dir, count);
}

int loadTally(const fs::path &dir) {
    const auto path = current(dir);
    require(present(path), "Missing tally");
    const auto record = readBytes(path);
    const int count = decode(record);
    discardPending(dir);
    if (record[0] == 1) saveTally(dir, count);
    return count;
}

int restoreTally(const fs::path &dir) {
    const auto path = current(dir);
    discardPending(dir);
    const auto previous = dir / "tally.previous";
    require(present(previous), "Missing backup");
    const auto backup = readBytes(previous);
    const int count = decode(backup);
    if (present(path)) {
        const auto old = readBytes(path);
        require(old.empty() || old[0] == 1 || old[0] == 2, "Unsupported tally version");
    }
    publish(path, backup);
    return count;
}

// A transform only creates a new file. Never replace the caller's existing data.
int transformFile(const fs::path &input, const fs::path &output) {
    try {
        if (!fs::is_regular_file(fs::symlink_status(input)) ||
            fs::exists(fs::symlink_status(output))) return 2;
        auto data = readBytes(input);
        if (data.size() != mediaSize || !std::equal(mediaHeader.begin(), mediaHeader.end(), data.begin())
            || !transformMedia(data)) return 2;
        const auto parent = output.has_parent_path() ? output.parent_path() : fs::path(".");
        if (!fs::is_directory(fs::symlink_status(parent))) return 2;
        Scratch temp(parent);
        writeBytes(temp.dir / "data", data);
        fs::create_hard_link(temp.dir / "data", output);
        return 0;
    } catch (...) { return 2; }
}

namespace {
template<class Action>
bool rejected(Action action) {
    try { action(); }
    catch (const std::runtime_error &) { return true; }
    return false;
}

// Collision policy belongs to the mounted filesystem. Never truncate the
// first spelling or assume that a filesystem supports hard links.
std::string probeNames(const fs::path &root, const fs::path &a, const fs::path &b) {
    Scratch pair(root);
    const auto first = pair.dir / a;
    const auto second = pair.dir / b;
    writeBytes(first, {1});
    std::error_code ec;
    fs::copy_file(root / "source", second, fs::copy_options::none, ec);
    require(!ec || ec == std::errc::file_exists, "Exclusive filename copy failed");
    const auto count = std::distance(fs::directory_iterator(pair.dir), fs::directory_iterator{});
    require(readBytes(first) == Bytes{1} && fs::equivalent(first, second) == bool(ec) &&
            count == (ec ? 1 : 2) && readBytes(second) == Bytes{std::uint8_t(ec ? 1 : 2)},
            "Filename collision lost data or disagreed with native file identity");
    return ec ? "collision" : "distinct";
}

void hiddenFile(const fs::path &dir) {
    const auto hidden = dir / ".hidden", moved = dir / ".moved";
    writeBytes(hidden, {9});
#ifdef _WIN32
    require(SetFileAttributesW(hidden.c_str(), FILE_ATTRIBUTE_HIDDEN), "Cannot hide file");
#else
    require(::chmod(hidden.c_str(), 0600) == 0, "Cannot set private permissions");
#endif
    const auto stamp = fs::last_write_time(hidden);
    fs::rename(hidden, moved);
    require(!fs::exists(hidden) && fs::last_write_time(moved) == stamp && readBytes(moved) == Bytes{9},
            "Hidden file metadata changed on rename");
#ifdef _WIN32
    const auto attrs = GetFileAttributesW(moved.c_str());
    require(attrs != INVALID_FILE_ATTRIBUTES && (attrs & FILE_ATTRIBUTE_HIDDEN), "Lost hidden attribute");
    require(SetFileAttributesW(moved.c_str(), FILE_ATTRIBUTE_NORMAL), "Cannot unhide file");
    const auto visible = GetFileAttributesW(moved.c_str());
    require(visible != INVALID_FILE_ATTRIBUTES && !(visible & FILE_ATTRIBUTE_HIDDEN), "File still hidden");
#else
    struct stat info{};
    require(moved.filename().native().front() == '.' && !::stat(moved.c_str(), &info) &&
            (info.st_mode & 0777) == 0600, "Dotfile permissions changed");
#endif
}

void longFile(const fs::path &dir) {
    Scratch tree(dir);
#ifdef _WIN32
    // Keep cleanup in the same extended-length namespace as creation.
    const auto path = fs::absolute(tree.dir).lexically_normal().native();
    if (path.compare(0, 4, L"\\\\?\\") != 0)
        tree.dir = path.compare(0, 2, L"\\\\") == 0 ? L"\\\\?\\UNC\\" + path.substr(2) : L"\\\\?\\" + path;
#endif
    const auto deep = tree.dir / std::string(120, 'a') / std::string(120, 'b') / "end";
    require(deep.native().size() > 260 && fs::create_directories(deep.parent_path()), "Long path creation failed");
    writeBytes(deep, {3});
    require(readBytes(deep) == Bytes{3} && fs::remove_all(tree.dir) == 4, "Long path round trip failed");
}

void filesystemTrial(Check &c, const Scratch &test, const Bytes &bytes, const LockTrial &locks) {
    const auto slot = test.slot("con");
    for (auto name : {"con", "nul", "prn", "aux", "com1", "lpt1"}) {
        const auto mapped = test.slot(name);
        require(mapped.filename() == "slot-" + std::string(name) + ".sav", "Unsafe reserved name");
        writeBytes(mapped, bytes);
        require(fs::file_size(mapped) == bytes.size() && readBytes(mapped) == bytes, "Reserved slot mismatch");
    }
    writeBytes(test.dir / "source", {2});
    const auto cases = probeNames(test.dir, "A", "a");
    const auto forms = probeNames(test.dir, fs::u8path(u8"\u00e9"), fs::u8path(u8"e\u0301"));
    hiddenFile(test.dir);
    longFile(test.dir);

    std::error_code ec;
    const auto hard = test.dir / "linked";
    fs::create_hard_link(slot, hard, ec);
    const bool hardLinks = !ec;
    if (hardLinks) require(fs::equivalent(slot, hard) && readBytes(hard) == bytes &&
                            fs::hard_link_count(slot) == 2, "Hard-link identity mismatch");
    const auto alias = test.slot("alias");
    fs::create_symlink(slot, alias, ec);
    const bool symlinks = !ec;
    if (symlinks) {
        bool refused = false;
        try { (void)test.slot("alias"); } catch (const std::invalid_argument &) { refused = true; }
        require(refused && transformFile(slot, alias) == 2 && readBytes(slot) == bytes,
                "Linked save escaped its slot");
    }
    std::ifstream handle(slot, std::ios::binary);
    require(bool(handle), "Could not hold file open");
    const auto next = test.dir / "next";
    writeBytes(next, {3});
    fs::rename(next, slot, ec);
#ifndef _WIN32
    require(!ec, "Open descriptor prevented POSIX replacement");
#endif
    Bytes held(bytes.size());
    handle.read(reinterpret_cast<char *>(held.data()), std::streamsize(held.size()));
    require(handle && held == bytes, "Open handle observed a torn replacement");
    handle.close();
    if (ec) {
        require(readBytes(slot) == bytes, "Refused replacement still changed the destination");
        fs::rename(next, slot);
    }
    require(readBytes(slot) == Bytes{3} && (!hardLinks || readBytes(hard) == bytes),
            "Replacement lost old identity or new data");
    if (locks) {
        locks(slot);
        require(readBytes(slot) == Bytes{3}, "Lock probe modified the file");
    }
    c.observed = "Case " + cases + ", Unicode " + forms + ", 6 reserved slots, hidden metadata, long path, " +
        "open replacement " + (ec ? "retried" : "accepted") + ", hard link " + (hardLinks ? "verified" : "unavailable") +
        ", symlink " + (symlinks ? "refused" : "unavailable") + ", child lock " +
        (locks ? "denied then acquired" : "unavailable");
    if (hardLinks && symlinks && locks) c.status = "pass";
}

std::string durabilityTrial(const fs::path &dir) {
    saveTally(dir, 17);
    for (auto stop : {Stop::created, Stop::partial, Stop::flushed, Stop::published}) {
        bool fired = false;
        try { replaceTally(dir, 999, stop); } catch (const Interrupted &) { fired = true; }
        require(fired && loadTally(dir) == (stop == Stop::published ? 999 : 17),
                "Interrupted replacement did not preserve the committed tally");
    }
    saveTally(dir, 42);
    require(loadTally(dir) == 42, "Next save failed after interruption");
    std::string denial = "permission probe unavailable";
#ifndef _WIN32
    std::error_code ec;
    const auto owner = fs::status(dir).permissions();
    fs::permissions(dir, fs::perms::owner_read | fs::perms::owner_exec, ec);
    if (!ec) {
        bool denied = false;
        try { saveTally(dir, 43); }
        catch (const std::system_error &error) { denied = error.code() == std::errc::permission_denied; }
        catch (...) { fs::permissions(dir, owner); throw; }
        fs::permissions(dir, owner);
        require(loadTally(dir) == (denied ? 42 : 43), "Denied save changed committed data");
        denial = denied ? "denial preserved 42" : "permissions bypassed";
    }
#endif
    return "Four simulated writer stops, reopen and retry verified, " + denial +
#ifdef _WIN32
           ". File commit and write-through replacement requested. "
#else
           ". Staged file and parent directory synchronized. "
#endif
           "External process death, restart and quota checks required.";
}

std::string migrationTrial(const fs::path &dir) {
    const auto otherUser = dir / "other-user";
    const auto otherApp = dir / "other-app";
    fs::create_directory(otherUser);
    fs::create_directory(otherApp);
    saveTally(otherUser, 8);
    saveTally(otherApp, 9);
    const auto path = current(dir);
    const auto backup = dir / "tally.previous";
    const Bytes v1{1, 0, 17};
    const Bytes v2{2, 0, 17, 0x96, 0x75, 0x2d, 0x8e};
    writeBytes(path, v1);
    require(loadTally(dir) == 17 && readBytes(path) == v2 && readBytes(backup) == v1,
            "V1 migration or backup failed");
    const auto stamp = fs::last_write_time(path);
    require(loadTally(dir) == 17 && fs::last_write_time(path) == stamp && readBytes(backup) == v1,
            "Migration repeated on second open");
    require(restoreTally(dir) == 17 && readBytes(path) == v1, "Rollback lost the old format");
    require(loadTally(dir) == 17, "Restored v1 failed to reopen");
    saveTally(dir, 99);
    auto damaged = readBytes(path);
    damaged[1] ^= 1;
    writeBytes(path, damaged);
    require(rejected([&] { loadTally(dir); }) && readBytes(path) == damaged &&
            restoreTally(dir) == 17 && readBytes(path) == v2 && loadTally(dir) == 17,
            "Damaged v2 accepted or failed recovery");
    require(loadTally(otherApp) == 9 && loadTally(otherUser) == 8, "Profile directories interfered");
    return "V1 fixture migrated once, reversed and recovered count 17 after CRC failure. Three directories "
           "isolated. Needs historical release saves and OS account and application ID boundaries.";
}

std::string streamTrial(const fs::path &path, const Bytes &bytes) {
    constexpr int blocks = 512;
    std::ofstream out(path, std::ios::binary);
    out.exceptions(std::ios::badbit | std::ios::failbit);
    for (int i = 0; i < blocks; ++i) {
        out.put(char(i % 127));
        out.write(reinterpret_cast<const char *>(bytes.data()), std::streamsize(bytes.size()));
    }
    out.close();
    std::ifstream in(path, std::ios::binary);
    Bytes buffer(bytes.size());
    for (int i = 0; i < blocks; ++i) {
        require(in.get() == i % 127, "Block out of order");
        in.read(reinterpret_cast<char *>(buffer.data()), std::streamsize(buffer.size()));
        require(in && buffer == bytes, "Partial or damaged block");
    }
    require(in.peek() == std::char_traits<char>::eof() && !in.bad(), "Unexpected stream tail");
    return "512 numbered blocks matched with a 2000-byte read buffer. Needs opt-in sparse >4 GiB, "
           "memory measurement, removable media disconnect and remote retries.";
}

// Orbit archive: 'O' 'R', version, big-endian size, payload. V1 stores raw
// bytes. V2 stores (run length, byte) pairs and CRC32 of uncompressed data.
// Limit expansion to one media fixture even for hostile run counts.
Bytes pack(const Bytes &plain) {
    require(plain.size() <= mediaSize, "Archive payload too large");
    Bytes out{'O', 'R', 2, std::uint8_t(plain.size() >> 8), std::uint8_t(plain.size())};
    for (std::size_t i = 0; i < plain.size();) {
        std::size_t n = 1;
        while (n < 255 && i + n < plain.size() && plain[i + n] == plain[i]) ++n;
        out.push_back(std::uint8_t(n));
        out.push_back(plain[i]);
        i += n;
    }
    appendChecksum(out, checksum(plain));
    return out;
}

Bytes unpack(const fs::path &path) {
    std::ifstream in(path, std::ios::binary);
    in.exceptions(std::ios::badbit | std::ios::failbit);
    std::array<std::uint8_t, 5> head{};
    in.read(reinterpret_cast<char *>(head.data()), head.size());
    const std::size_t size = 256u * head[3] + head[4];
    require(head[0] == 'O' && head[1] == 'R' && size <= mediaSize, "Invalid archive header");
    Bytes plain;
    if (head[2] == 1) {
        plain.resize(size);
        if (size) in.read(reinterpret_cast<char *>(plain.data()), std::streamsize(size));
    } else {
        require(head[2] == 2, "Unknown archive format");
        while (plain.size() < size) {
            const auto run = std::size_t(in.get());
            require(run && run <= size - plain.size(), "Invalid run length");
            plain.insert(plain.end(), run, std::uint8_t(in.get()));
        }
        std::uint32_t expected = 0;
        for (int i = 0; i < 4; ++i) expected = (expected << 8) | std::uint32_t(in.get());
        require(checksum(plain) == expected, "Archive checksum mismatch");
    }
    require(in.peek() == std::char_traits<char>::eof(), "Archive trailing data");
    return plain;
}

struct ArchiveLock {
    fs::path path;
    explicit ArchiveLock(const fs::path &dir) : path(dir / "archive.lock") {
        require(fs::create_directory(path), "Writer already active");
    }
    ArchiveLock(const ArchiveLock &) = delete;
    ~ArchiveLock() {
        std::error_code ec;
        fs::remove(path, ec);
    }
};

std::string archiveTrial(const fs::path &dir, const Bytes &bytes) {
    const auto path = dir / "media.or";
    Bytes plain(mediaSize, bytes[0]);
    std::copy_n(bytes.begin(), 32, plain.begin());
    Bytes old{'O', 'R', 1, 7, 208};
    old.insert(old.end(), plain.begin(), plain.end());
    writeBytes(path, old);
    const auto compressed = pack(unpack(path));
    require(compressed.size() < plain.size(), "Archive did not compress");
    {
        ArchiveLock writer(dir);
        require(rejected([&] { ArchiveLock other(dir); }), "Second writer acquired the lock");
        try { publish(path, compressed, Stop::flushed, "media.pending"); }
        catch (const Interrupted &) {}
        require(readBytes(path, old.size()) == old && unpack(path) == plain, "Aborted migration changed the archive");
    }
    {
        ArchiveLock writer(dir);
        publish(path, compressed, Stop::none, "media.pending");
        require(unpack(path) == plain, "Committed archive did not round-trip");
    }
    const auto bad = dir / "partial.or";
    for (std::size_t end = 0; end < compressed.size(); ++end) {
        writeBytes(bad, Bytes(compressed.begin(), compressed.begin() + end));
        require(rejected([&] { unpack(bad); }), "Archive accepted a truncated record");
    }
    for (const auto offset : {std::size_t(2), std::size_t(3), std::size_t(5), compressed.size() - 1}) {
        auto damaged = compressed;
        damaged[offset] ^= 0xff;
        writeBytes(bad, damaged);
        require(rejected([&] { unpack(bad); }), "Archive accepted corrupt data");
    }
    writeBytes(bad, pack(bytes));
    require(unpack(bad) == bytes && unpack(path) == plain, "Binary archive mismatch");
    return databaseTrial(dir, old, compressed) + ". Orbit RLE, CRC32 and " +
           std::to_string(compressed.size()) + " truncated prefixes rejected.";
}
}

Check checkStorage(std::string_view id, std::uint32_t seed, const LockTrial &locks) {
    Check c{std::string(id), "pending", "Preserve exact data", "Needs a separate filesystem fixture"};
    if (id < "S01" || id > "S10") return c;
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
        } else {
            c.status = "blocked";
            if (id == "S06") {
                c.expected = "Verify naming, links, metadata and open-file behavior";
                filesystemTrial(c, test, bytes, locks);
            } else if (id == "S07") {
                c.expected = "Preserve the last committed save through failures and restarts";
                c.observed = durabilityTrial(test.dir);
            } else if (id == "S08") {
                c.expected = "Migrate once, roll back and recover isolated user data";
                c.observed = migrationTrial(test.dir);
            } else if (id == "S09") {
                c.expected = "Verify bounded streaming, sparse offsets and reconnect behavior";
                c.observed = streamTrial(slot, bytes);
            } else if (id == "S10") {
                c.expected = "Verify archive and database transactions and partial reads";
                c.observed = archiveTrial(test.dir, bytes);
                c.status = "pass";
            } else {
                c.status = "pending";
            }
            return c;
        }
        c.status = ok ? "pass" : "fail";
    } catch (const std::system_error &error) {
        c.status = "fail";
        c.observed = "Filesystem operation failed in private storage, code " + std::to_string(error.code().value());
    } catch (const std::runtime_error &error) {
        c.status = "fail";
        c.observed = error.what();
    } catch (...) {
        c.status = "fail";
        c.observed = "Unexpected storage error";
    }
    return c;
}
}
