#include "graphics.hpp"
#include <fstream>
#include <iostream>
#include <iterator>
#include <raylib.h>

int main(int argc, char **argv) {
    const auto assets = std::filesystem::path(GetApplicationDirectory()) / "assets";
    std::ifstream input(assets / "limit.txt", std::ios::binary);
    const std::string text(std::istreambuf_iterator<char>{input}, {});
    const auto limit = parse_limit(text);
    if (!limit) {
        std::cerr << "Missing or invalid assets/limit.txt\n";
        return 2;
    }
    Tally tally(*limit);
    return run(assets, tally, argc == 2 && std::string_view(argv[1]) == "--check");
}
