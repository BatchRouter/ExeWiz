#pragma once
#include "model.hpp"
#include <cstdint>
#include <filesystem>

// Only interactive windows open the user's profile. A second window can still
// use its own tally without replacing the first window's saved value.
class Profile {
    std::filesystem::path directory;
    std::intptr_t handle = -1;
    bool writable = false;
public:
    Profile(orbit::Tally &tally, bool interactive);
    ~Profile();
    Profile(const Profile &) = delete;
    Profile &operator=(const Profile &) = delete;
    bool canSave() const { return writable; }
    void store(int count);
};
