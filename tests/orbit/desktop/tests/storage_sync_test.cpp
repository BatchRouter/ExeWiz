// Link only this test with --wrap=fsync. Exercise the normal save path.
#include "scratch.hpp"
#include "storage.hpp"
#include <cerrno>
#include <csignal>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>
#include <system_error>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

namespace {
enum class Fault { none, interrupted, error, death };
Fault fault = Fault::none;
unsigned selected = 0;
std::string calls;

void expect(bool ok, const char *why) {
    if (!ok) throw std::runtime_error(why);
}

std::string bytes(const std::filesystem::path &path) {
    std::ifstream input(path, std::ios::binary);
    return {std::istreambuf_iterator<char>(input), {}};
}

void arm(Fault next, unsigned step) {
    calls.clear();
    fault = next;
    selected = step;
}

void trial(Fault next, unsigned step) {
    orbit::Scratch temp;
    const auto current = temp.dir / "tally.sav";
    const auto backup = temp.dir / "tally.previous";
    const auto pending = temp.dir / "tally.pending";
    arm(Fault::none, 0);
    orbit::saveTally(temp.dir, 0);
    const auto zero = bytes(current);
    orbit::saveTally(temp.dir, 1);
    const auto one = bytes(current);
    expect(calls == "FDFDFD" && zero != one && bytes(backup) == zero, "Missing initial sync");

    arm(next, step);
    if (next == Fault::death) {
        const auto child = fork();
        expect(child >= 0, "Cannot start writer");
        if (child == 0) {
            orbit::saveTally(temp.dir, 2);
            _exit(1);
        }
        int status = 0;
        pid_t result;
        do { result = waitpid(child, &status, 0); } while (result == -1 && errno == EINTR);
        expect(result == child && WIFSIGNALED(status) && WTERMSIG(status) == SIGKILL,
               "Writer did not stop at the selected sync");
        expect(std::filesystem::exists(pending) == (step % 2 == 1), "Wrong abandoned staging file");
    } else {
        bool failed = false;
        try { orbit::saveTally(temp.dir, 2); }
        catch (const std::system_error &error) {
            if (error.code() != std::errc::io_error) throw;
            failed = true;
        }
        expect(failed == (next == Fault::error), "Wrong save result");
        std::string sequence = "FDFD";
        if (failed) sequence.resize(step);
        else sequence.insert(step, 1, sequence[step - 1]);
        expect(calls == sequence, "Wrong sync order or retry");
    }

    arm(Fault::none, 0);
    const bool published = next == Fault::interrupted || step == 4;
    expect(orbit::loadTally(temp.dir) == (published ? 2 : 1), "Unexpected count after reopening");
    expect(!std::filesystem::exists(pending), "Abandoned staging file after restart");
    expect(bytes(backup) == (!published && step == 1 ? zero : one), "Changed backup");
    orbit::saveTally(temp.dir, 2);
    expect(calls == (published ? "D" : "FDFD"), "Retry skipped synchronization");
    expect(orbit::loadTally(temp.dir) == 2 && bytes(backup) == one, "Retry lost the previous value");
}
}

extern "C" int __real_fsync(int);
extern "C" int __wrap_fsync(int fd) {
    struct stat info{};
    if (fstat(fd, &info) != 0) return -1;
    calls += S_ISDIR(info.st_mode) ? 'D' : (S_ISREG(info.st_mode) && info.st_size == 7 ? 'F' : '?');
    if (calls.size() == selected) {
        if (fault == Fault::death) {
            kill(getpid(), SIGKILL);
            _exit(2);
        }
        errno = fault == Fault::error ? EIO : EINTR;
        return -1;
    }
    return __real_fsync(fd);
}

int main() {
    try {
        for (auto fault : {Fault::interrupted, Fault::error, Fault::death})
            for (unsigned step = 1; step <= 4; ++step) trial(fault, step);
        std::cout << "Four interruptions, four I/O errors and four writer deaths verified\n";
    } catch (const std::exception &error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
