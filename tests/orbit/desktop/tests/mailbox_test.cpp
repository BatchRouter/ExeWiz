#include "mailbox.hpp"
#include "transport.hpp"
#include <array>
#include "scratch.hpp"
#include <fstream>
#include <iostream>
#include <stdexcept>
#ifdef _WIN32
#include <windows.h>
#else
#include <dirent.h>
#endif

namespace {
void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

unsigned resources() {
#ifdef _WIN32
    DWORD count = 0;
    require(GetProcessHandleCount(GetCurrentProcess(), &count), "Cannot count process handles");
    return count;
#else
#ifdef __linux__
    const auto path = "/proc/self/fd";
#else
    const auto path = "/dev/fd";
#endif
    DIR* dir = opendir(path);
    require(dir != nullptr, "Cannot count process descriptors");
    unsigned count = 0;
    while (auto* entry = readdir(dir)) if (entry->d_name[0] != '.') ++count;
    closedir(dir);
    return count - 1; // Exclude the directory used for observation.
#endif
}

enum class Trial { normal, cancelProducer, cancelAll, error, wrong };

void run(Trial trial) {
    using namespace std::literals;
    std::atomic<bool> stop{false};
    std::array<unsigned, 4> next{};
    unsigned callbacks = 0;
    const auto receive = [&](unsigned id) -> unsigned {
        require(id < 1024 && id % 256 == next[id / 256]++, "Duplicate, reordered or invalid queue ticket");
        if (++callbacks == 8) {
            if (trial == Trial::cancelAll) stop = true;
            if (trial == Trial::error) throw std::runtime_error("Injected consumer failure");
            if (trial == Trial::wrong) return id ^ 1u;
        }
        return id;
    };
    // Exercise file, buffer and local-channel lifetimes around the callback and its unwind.
    std::filesystem::path temporary;
    try {
        orbit::Scratch scratch;
        temporary = scratch.dir;
        std::fstream file(scratch.slot("receipt"), std::ios::in | std::ios::out | std::ios::binary | std::ios::trunc);
        file.put(42).flush();
        file.seekg(0);
        require(file.get() == 42, "Scratch receipt mismatch");
        orbit::checkLocalFrame("\0\3A\0\xff"sv);
        const auto count = orbit::exerciseMailbox(stop, trial == Trial::cancelProducer, receive);
        require(trial == Trial::normal || trial == Trial::cancelProducer, "Failure went unreported");
        require(count == callbacks && count == (trial == Trial::normal ? 1024u : 769u), "Wrong receipt total");
        unsigned partial = 0;
        for (auto completed : next) {
            if (completed == 1) ++partial;
            else require(completed == 256, "Unfinished producer");
        }
        require(partial == unsigned(trial == Trial::cancelProducer), "Wrong producers stopped");
    } catch (const std::runtime_error& error) {
        const std::string_view message = error.what();
        if (callbacks != 8 || !((trial == Trial::error && message == "Injected consumer failure")
            || (trial == Trial::cancelAll && message == "Queue drain interrupted")
            || (trial == Trial::wrong && message == "Wrong queue receipt"))) throw;
    }
    require(!std::filesystem::exists(temporary), "Scratch directory survived queue drain");
}
}

int main() {
    unsigned cycle = 0;
    try {
        const Trial modes[] = {Trial::normal, Trial::cancelProducer, Trial::cancelAll, Trial::error, Trial::wrong};
        for (auto mode : modes) run(mode);
        const auto baseline = resources();
        for (cycle = 1; cycle <= 100; ++cycle) {
            for (auto mode : modes) {
                run(mode);
                require(resources() == baseline, "Open resource count changed after drain");
            }
        }
        run(Trial::normal);
        require(resources() == baseline, "Recovery resource count changed");
        std::cout << "100 cycles, 500 drains, 1024 normal, 769 after producer cancellation, "
                     "stop, exception, wrong receipt and recovery verified\n";
    } catch (const std::exception& e) {
        std::cerr << "Queue cycle " << cycle << " failed: " << e.what() << '\n';
        return 1;
    }
}
