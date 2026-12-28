#include "profile.hpp"
#include "storage.hpp"
#include <cstdlib>
#include <cerrno>
#include <iostream>
#include <stdexcept>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#else
#include <fcntl.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>
#endif

namespace fs = std::filesystem;

namespace {
fs::path profilePath() {
#ifdef _WIN32
    const auto *local = _wgetenv(L"LOCALAPPDATA");
    if (local && fs::path(local).is_absolute()) return fs::path(local) / "Orbit Lab";
#else
#ifndef __APPLE__
    const auto *xdg = std::getenv("XDG_DATA_HOME");
    if (xdg && fs::path(xdg).is_absolute()) return fs::path(xdg) / "orbit-lab";
#endif
    const auto *home = std::getenv("HOME");
    if (home && fs::path(home).is_absolute()) {
#ifdef __APPLE__
        return fs::path(home) / "Library/Application Support/Orbit Lab";
#else
        return fs::path(home) / ".local/share/orbit-lab";
#endif
    }
#endif
    throw std::runtime_error("No application data directory");
}
}

Profile::Profile(orbit::Tally &tally, bool interactive) {
    if (!interactive) return;
    try {
        directory = profilePath();
        fs::create_directories(directory.parent_path());
#ifdef _WIN32
        fs::create_directory(directory);
        if (!fs::is_directory(fs::symlink_status(directory)))
            throw std::runtime_error("Invalid profile directory");
        auto lock = CreateFileW((directory / "profile.lock").c_str(), GENERIC_READ | GENERIC_WRITE,
            0, nullptr, OPEN_ALWAYS, FILE_FLAG_OPEN_REPARSE_POINT, nullptr);
        if (lock == INVALID_HANDLE_VALUE) throw std::runtime_error("Cannot lock profile");
        handle = reinterpret_cast<std::intptr_t>(lock);
#else
        if (::mkdir(directory.c_str(), 0700) && errno != EEXIST)
            throw std::runtime_error("Cannot create profile");
        handle = ::open(directory.c_str(), O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
        struct stat info{};
        if (handle < 0 || fstat(int(handle), &info) || info.st_uid != geteuid() ||
            (info.st_mode & 0022) || flock(int(handle), LOCK_EX | LOCK_NB))
            throw std::runtime_error("Cannot lock a private profile");
#endif
        if (fs::exists(fs::symlink_status(directory / "tally.sav"))) {
            const int count = orbit::loadTally(directory);
            if (count > tally.limit) throw std::runtime_error("Saved count exceeds this limit");
            tally.count = count;
        }
        writable = true;
    } catch (const std::exception &error) {
        std::cerr << "Session-only tally: " << error.what() << '\n';
    }
}

Profile::~Profile() {
    if (handle == -1) return;
#ifdef _WIN32
    CloseHandle(reinterpret_cast<HANDLE>(handle));
#else
    ::close(int(handle));
#endif
}

void Profile::store(int count) {
    if (!writable) return;
    try {
        orbit::saveTally(directory, count);
    } catch (const std::exception &error) {
        writable = false;
        std::cerr << "Session-only tally: " << error.what() << '\n';
    }
}
