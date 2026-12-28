#ifndef EXEWIZ_SDK_HPP
#define EXEWIZ_SDK_HPP

#include "../c/exewiz_sdk.h"
#include <filesystem>
#include <stdexcept>
#include <vector>

namespace exewiz {
inline bool available() { return ewiz_sdk_v1() != 0; }

inline std::filesystem::path directory(const ewiz_char* name) {
    auto value = ewiz_get(name);
    if (!value || !*value) throw std::runtime_error("ExeWiz SDK path is missing");
    return std::filesystem::path(value);
}

inline std::filesystem::path save_path(const char* slot) {
    auto folder = ewiz_get(EWIZ_TEXT("EXEWIZ_SAVE_DIR"));
    if (!folder || !*folder || !ewiz_slot_valid(slot))
        throw std::runtime_error("ExeWiz SDK save directory or slot is invalid");
    std::vector<ewiz_char> buffer(ewiz_strlen(folder) + strlen(slot) + 11);
    if (!ewiz_save_path(slot, buffer.data(), buffer.size()))
        throw std::runtime_error("Could not build ExeWiz SDK save path");
    return std::filesystem::path(buffer.data());
}
}

#endif
