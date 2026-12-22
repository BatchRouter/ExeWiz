#pragma once
#include <cerrno>
#include <filesystem>
#include <random>
#include <stdexcept>
#include <string_view>
#ifndef _WIN32
#include <sys/stat.h>
#endif

namespace orbit {
struct Scratch {
    std::filesystem::path dir;
    explicit Scratch(const std::filesystem::path &base = std::filesystem::temp_directory_path()) {
        std::random_device random;
        for (int i = 0; i != 16; ++i) {
            dir = base / ("orbit-" + std::to_string(random()) + "-" + std::to_string(random()));
#ifdef _WIN32
            if (std::filesystem::create_directory(dir)) return;
#else
            if (::mkdir(dir.c_str(), 0700) == 0) return;
            if (errno != EEXIST) throw std::system_error(errno, std::generic_category());
#endif
        }
        throw std::runtime_error("Unable to create a private test directory");
    }
    Scratch(const Scratch &) = delete;
    ~Scratch() {
        std::error_code ec;
        std::filesystem::remove_all(dir, ec);
    }
    std::filesystem::path slot(std::string_view name) const {
        if (name.empty() || name.size() > 32 ||
            name.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789_-") != name.npos)
            throw std::invalid_argument("Invalid slot");
        // A fixed prefix also avoids OS-reserved device filenames.
        auto path = dir / ("slot-" + std::string(name) + ".sav");
        if (std::filesystem::is_symlink(path)) throw std::invalid_argument("Linked slot");
        return path;
    }
};
}
