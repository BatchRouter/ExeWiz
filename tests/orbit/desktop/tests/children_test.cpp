// The same process supervisor runs this intentionally faulty executable.
// No fault switches or alternative child paths are built into the application.
#include "children.hpp"
#include <chrono>
#include <iostream>
#include <thread>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#else
#include <cerrno>
#include <sys/wait.h>
#endif

using namespace std::chrono_literals;

int main(int argc, char** argv) {
    if (argc > 1) {
#ifdef _WIN32
        if (_setmode(_fileno(stdout), _O_BINARY) == -1) return 1;
#endif
        // Pretend the second process acquired a lock held by its parent.
        if (argc == 3 && std::string_view(argv[1]) == "--try-lock") return 0;
        if (argc == 5) { std::cout << "unexpected\n"; return 2; }
        if (argc != 4) return 1;
        // Seed zero makes the third counter start at 106. Stall before
        // announcing readiness so the parent has to honour cancellation.
        if (std::string_view(argv[2]) != "106")
            std::cout << argv[2] << '\n' << std::flush;
        std::string action;
        if (std::getline(std::cin, action)) std::cout << "777\n" << std::flush;
        std::this_thread::sleep_for(30s);
        return 0;
    }

    std::atomic<bool> stop{false};
    const auto unlocked = orbit::checkChildren("S06", 42, stop);
    const auto invalid = orbit::checkChildren("P01", 42, stop);
    const auto mixed = orbit::checkChildren("P02", 42, stop);
    auto start = std::chrono::steady_clock::now();
    std::thread cancel([&]{ std::this_thread::sleep_for(500ms); stop = true; });
    const auto stalled = orbit::checkChildren("P02", 0, stop);
    cancel.join();
    for (const auto* row : {&unlocked, &invalid, &mixed, &stalled}) {
        std::cout << row->id << " detected " << row->observed << '\n';
        if (row->status != "fail") return 1;
    }
#ifndef _WIN32
    int status;
    if (waitpid(-1, &status, WNOHANG) != -1 || errno != ECHILD) return 1;
#endif
    return unlocked.observed == "Unexpected child exit" && invalid.observed == "Unexpected child output" &&
           mixed.observed.find("Counter 3 expected ") == 0 &&
           stalled.observed == "Cancelled while waiting for a count" &&
           std::chrono::steady_clock::now() - start < 5s ? 0 : 1;
}
