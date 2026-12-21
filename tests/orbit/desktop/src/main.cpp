#include "graphics.hpp"
#include <fstream>
#include <iostream>
#include <iterator>
#include <stdexcept>

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#else
#include <raylib.h>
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

#ifdef _WIN32
int wmain(int argc, wchar_t **argv) {
#else
int main(int argc, char **argv) {
#endif
    fs::path report;
    bool check = false;
    for (int i = 1; i < argc; ++i) {
        const fs::path arg(argv[i]);
        if (arg == "--check") check = true;
        else if (arg == "--report" && i + 1 < argc) report = argv[++i];
        else {
            std::cerr << "Usage: orbit [--check] [--report FILE]\n";
            return 2;
        }
    }

    Result result;
    try {
        const auto assets = assetDirectory();
        const int limit = orbit::parseLimit(readAsset(assets / "limit.txt"));
        if (!limit) throw std::runtime_error("Invalid assets/limit.txt");
        run(assets, orbit::Tally{limit}, check, result);
    } catch (const std::exception &e) {
        std::cerr << e.what() << '\n';
        if (report.empty()) return 2;
        check = true;
    }
    if (!report.empty()) {
        try {
            writeReport(report, result);
        } catch (const std::exception &e) {
            std::cerr << "Could not write report: " << e.what() << '\n';
            return 2;
        }
    }
    return check && (!result.trial.done || result.trial.passed != 4);
}
