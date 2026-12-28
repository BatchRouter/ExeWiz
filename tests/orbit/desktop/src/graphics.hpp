#pragma once
#include "model.hpp"
#include "suite.hpp"
#include <filesystem>
#include <string>

struct Options {
    bool smoke = false, full = false, watch = false;
    std::uint32_t seed = 42;
    unsigned jobs = 0;
    std::string selection;
    std::filesystem::path evidence, report;
};

struct Result {
    orbit::Trial trial;
    std::string renderer, glVersion;
    double setupMs = 0;
    bool software = false;
};

std::string readAsset(const std::filesystem::path &asset);
bool renderedCase(std::string_view id);
int suiteStatus(const orbit::Suite &suite);
int run(const std::filesystem::path &assets, orbit::Tally tally, const Options &options,
        orbit::Suite &suite, Result &result);
void writeReport(const std::filesystem::path &path, const Result &result);
void saveJson(const std::filesystem::path &path, const std::string &json);
std::filesystem::path exportResults(const std::string &json);
