#pragma once
#include "model.hpp"
#include <filesystem>
#include <string>

struct Result {
    orbit::Trial trial;
    std::string renderer, glVersion;
    double setupMs = 0;
    bool software = false;
};

std::string readAsset(const std::filesystem::path &asset);
void run(const std::filesystem::path &assets, orbit::Tally tally, bool check, Result &result);
void writeReport(const std::filesystem::path &path, const Result &result);
