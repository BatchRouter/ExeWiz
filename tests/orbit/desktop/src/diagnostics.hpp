#pragma once
#include "check.hpp"
#include <filesystem>

orbit::Check checkPng();
orbit::Check checkFormats();
orbit::Check checkPipeline(bool shapeMatched, bool software, const std::filesystem::path &evidence);
orbit::Check checkContext(unsigned planet);
