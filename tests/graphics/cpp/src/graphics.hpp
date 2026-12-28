#pragma once
#include "model.hpp"
#include <filesystem>

int run(const std::filesystem::path &assets, Tally &tally, bool check);
