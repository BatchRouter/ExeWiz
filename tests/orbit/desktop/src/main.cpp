#include "graphics.hpp"
#include "children.hpp"
#include "terminal.hpp"
#include "diagnostics.hpp"
#include "network.hpp"
#include "logic.hpp"
#include <algorithm>
#include <cstdio>
#include "storage.hpp"
#include <charconv>
#include <chrono>
#include <cstdlib>
#include <thread>
#include <fstream>
#include <iostream>
#include <iterator>
#include <stdexcept>

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <fcntl.h>
#include <io.h>
#else
#include <raylib.h>
#include <unistd.h>
#endif

namespace fs = std::filesystem;

std::string readAsset(const fs::path &asset) {
    std::ifstream input(asset, std::ios::binary);
    if (!input) throw std::runtime_error("Cannot open " + asset.filename().u8string());
    std::string bytes(std::istreambuf_iterator<char>{input}, {});
    if (bytes.empty()) throw std::runtime_error("Empty " + asset.filename().u8string());
    return bytes;
}

static fs::path assetDirectory() {
#ifdef _WIN32
    // Keep Windows paths in UTF-16 through asset reads and report writes.
    std::wstring path(32768, L'\0');
    DWORD size = GetModuleFileNameW(nullptr, path.data(), static_cast<DWORD>(path.size()));
    if (size == 0 || size >= path.size()) throw std::runtime_error("Cannot locate executable");
    path.resize(size);
    return fs::path(path).parent_path() / "assets";
#else
    return fs::path(GetApplicationDirectory()) / "assets";
#endif
}

fs::path exportResults(const std::string &json) {
#ifdef _WIN32
    const auto *home = _wgetenv(L"USERPROFILE");
#else
    const auto *home = std::getenv("HOME");
#endif
    if (!home || !*home) throw std::runtime_error("Home directory unavailable");
    const auto folder = fs::path(home) / "Orbit Lab";
    fs::create_directories(folder);
    const auto stamp = std::chrono::system_clock::now().time_since_epoch().count();
    auto file = folder / ("results-" + std::to_string(stamp) + ".json");
    if (fs::exists(file)) throw std::runtime_error("Report already exists");
    saveJson(file, json);
    return file;
}

bool renderedCase(std::string_view id) {
    return id == "G01" || id == "G02" || id == "G03" || id == "G04" || id == "G07" || id == "G10";
}

int suiteStatus(const orbit::Suite &suite) {
    if (suite.complete()) return 0;
    bool cancelled = false;
    for (const auto &row : suite.snapshot()) {
        if (row.status == "fail") return 1;
        if (row.status == "cancelled") cancelled = true;
    }
    return cancelled ? 4 : 3;
}

namespace {
template<class Integer>
bool number(const fs::path &text, Integer &value) {
    const auto digits = text.u8string();
    auto end = digits.data() + digits.size();
    auto parsed = std::from_chars(digits.data(),end,value);
    return parsed.ec == std::errc{} && parsed.ptr == end;
}

// Read exactly one bounded record. Binary output belongs in a file or pipe.
int transformStream() {
#ifdef _WIN32
    const bool terminal = _isatty(_fileno(stdin)) || _isatty(_fileno(stdout));
#else
    const bool terminal = isatty(STDIN_FILENO) || isatty(STDOUT_FILENO);
#endif
    if (terminal) {
        std::cerr << "Redirect both input and output before transforming binary data.\n";
        return 2;
    }
#ifdef _WIN32
    if (_setmode(_fileno(stdin),_O_BINARY) == -1 || _setmode(_fileno(stdout),_O_BINARY) == -1) return 2;
#endif
    std::vector<std::uint8_t> data(orbit::mediaSize);
    if (!std::cin.read(reinterpret_cast<char *>(data.data()), data.size()) ||
        std::cin.peek() != std::char_traits<char>::eof() || std::cin.bad() ||
        !std::equal(orbit::mediaHeader.begin(), orbit::mediaHeader.end(), data.begin()) ||
        !orbit::transformMedia(data)) {
        std::cerr << "Expected one complete 2000-byte media record.\n";
        return 2;
    }
    std::cout.write(reinterpret_cast<const char *>(data.data()), data.size()).flush();
    return std::cout ? 0 : 2;
}

bool applyAction(orbit::Tally& tally, std::string_view event) {
    if (event == "add") tally.change(1);
    else if (event == "undo") tally.change(-1);
    else if (event == "reset") tally.change(0);
    else return false;
    return true;
}

// The first line tells a client that this counter is ready. Each complete
// command gets one response. EOF between commands ends the session.
int streamCounts(orbit::Tally tally) {
    char line[8];
    while (std::cout << tally.count << '\n' << std::flush) {
        if (!std::cin.getline(line, sizeof(line)))
            return std::cin.eof() && !std::cin.bad() && !std::cin.gcount() ? 0 : 2;
        if (std::cin.eof()) return 2;
        std::string_view event(line, static_cast<std::size_t>(std::cin.gcount() - 1));
        if (!event.empty() && event.back() == '\r') event.remove_suffix(1);
        if (!applyAction(tally, event)) return 2;
    }
    return 2;
}

int usage() {
    std::cerr << "Usage: orbit [--watch | --check | --suite full [--case ID] [--seed N]]"
                 " [--jobs 1..8] [--report FILE] [--evidence DIR]\n"
                 "       orbit --tui | --try-lock FILE | --transform INPUT OUTPUT | --transform-stdio | --probe-loopback PORT\n"
                 "       orbit --count INITIAL add|undo|reset [...] | --count INITIAL --stream\n";
    return 2;
}

int isolatedCase(const Options &options, orbit::Suite &suite) {
    using namespace std::chrono;
    suite.start(options.seed, options.selection, options.jobs);
    const auto deadline = steady_clock::now() + seconds(90);
    while (suite.running()) {
        if (steady_clock::now() >= deadline) {
            suite.cancel();
            return 5;
        }
        std::this_thread::sleep_for(milliseconds(5));
    }
    if (options.selection == "G06") suite.record(checkPng());
    if (options.selection == "G09") suite.record(checkFormats());
    return suiteStatus(suite);
}
}

#ifdef _WIN32
int wmain(int argc, wchar_t **argv) {
#else
int main(int argc, char **argv) {
#endif
    Options options;
    Result result;
    orbit::Suite suite(orbit::checkChildren);
    int status = 0;
    try {
        if (argc == 2 && fs::path(argv[1]) == "--tui") return orbit::terminal(suite);
        if (argc == 3 && fs::path(argv[1]) == "--try-lock") return orbit::tryFileLock(argv[2]);
        if (argc >= 2 && fs::path(argv[1]) == "--count") {
            unsigned initial = 0;
            if (argc < 4 || !number(argv[2],initial) || initial > 999) return 2;
            orbit::Tally tally{999, static_cast<int>(initial)};
#ifdef _WIN32
            if (_setmode(_fileno(stdout),_O_BINARY) == -1) return 2;
#endif
            if (argc == 4 && fs::path(argv[3]) == "--stream") {
#ifdef _WIN32
                if (_setmode(_fileno(stdin),_O_BINARY) == -1) return 2;
#endif
                return streamCounts(tally);
            }
            for (int i = 3; i < argc; ++i)
                if (!applyAction(tally, fs::path(argv[i]).u8string())) return 2;
            std::cout << tally.count << '\n' << std::flush;
            return std::cout ? 0 : 2;
        }
        if (argc == 2 && fs::path(argv[1]) == "--transform-stdio") return transformStream();
        if (argc == 4 && fs::path(argv[1]) == "--transform")
            return orbit::transformFile(argv[2],argv[3]);
        if (argc == 3 && fs::path(argv[1]) == "--probe-loopback") {
            std::uint16_t port = 0;
            if (!number(argv[2],port) || !port) return 2;
            auto bytes = orbit::probeLoopback(port);
            if (bytes.size() != 8) return 2;
#ifdef _WIN32
            if (_setmode(_fileno(stdout),_O_BINARY) == -1) return 2;
#endif
            std::cout.write(bytes.data(),8).flush();
            return std::cout ? 0 : 2;
        }
        bool seeded = false;
        for (int i = 1; i < argc; ++i) {
            const fs::path arg(argv[i]);
            if (arg == "--check") options.smoke = true;
            else if (arg == "--watch") options.watch = true;
            else if (arg == "--suite" && i+1 < argc && fs::path(argv[i+1]) == "full") {
                options.full = true;
                ++i;
            } else if (arg == "--case" && i+1 < argc) {
                options.selection = fs::path(argv[++i]).u8string();
                if (orbit::title(options.selection).empty()) return usage();
            } else if (arg == "--jobs" && i+1 < argc) {
                if (options.jobs || !number(argv[++i], options.jobs) || options.jobs == 0 ||
                    options.jobs > orbit::Suite::maxWorkers) return usage();
            } else if (arg == "--seed" && i+1 < argc) {
                if (!number(argv[++i],options.seed)) return usage();
                seeded = true;
            } else if (arg == "--evidence" && i+1 < argc) options.evidence = argv[++i];
            else if (arg == "--report" && i+1 < argc) options.report = argv[++i];
            else return usage();
        }
        if (options.watch && (options.full || options.smoke || !options.report.empty() || !options.evidence.empty()))
            return usage();
        if ((options.jobs && options.smoke) || (options.full && options.smoke) || (!options.full && (seeded || !options.selection.empty())))
            return usage();
        if (options.full && !options.selection.empty() && !renderedCase(options.selection)) {
            status = isolatedCase(options,suite);
        } else {
            const auto assets = assetDirectory();
            const int limit = orbit::parseLimit(readAsset(assets / "limit.txt"));
            if (!limit) throw std::runtime_error("Invalid assets/limit.txt");
            status = run(assets,orbit::Tally{limit},options,suite,result);
        }
    } catch (const std::exception &e) {
        std::cerr << e.what() << '\n';
        status = 1;
        if (options.full && (options.selection.empty() || renderedCase(options.selection)))
            suite.record({options.selection.empty() ? "G01" : options.selection,
                          "fail","OpenGL scene available",e.what()});
    }
    if (!options.report.empty()) {
        try {
            if (options.full) saveJson(options.report,suite.json());
            else writeReport(options.report,result);
        } catch (const std::exception &e) {
            std::cerr << "Could not write report: " << e.what() << '\n';
            return 2;
        }
    }
    return status;
}
