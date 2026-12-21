#include "cpp/exewiz_sdk.hpp"
#include <algorithm>
#include <iostream>
#include <string>

int main(int argc, char **argv) {
    if (argc != 3 || exewiz::save_path("tally").filename() != "slot-tally.txt") return 2;
    try { exewiz::save_path("../escape"); return 2; }
    catch (const std::runtime_error &) {}
    int count = std::stoi(argv[1]);
    std::string action(argv[2]);
    if (action == "add") count = std::min(count + 1, 999);
    else if (action == "undo") count = std::max(count - 1, 0);
    else if (action == "reset") count = 0;
    else return 2;
    std::cout << count << '\n';
}
