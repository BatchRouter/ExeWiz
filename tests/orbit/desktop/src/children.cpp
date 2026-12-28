#include "children.hpp"
#include "scratch.hpp"
#include "storage.hpp"
#include <array>
#include <chrono>
#include <cstdlib>
#include <thread>
#include <vector>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#else
#include <csignal>
#include <fcntl.h>
#include <spawn.h>
#include <sys/socket.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>
#ifdef __APPLE__
#include <mach-o/dyld.h>
#endif
#endif

namespace orbit {
namespace {
namespace fs = std::filesystem;
using namespace std::chrono_literals;

void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

struct Deadline {
    const std::atomic<bool>& stop;
    std::chrono::steady_clock::time_point end = std::chrono::steady_clock::now() + 15s;
    void check() const {
        require(!stop, "Cancelled while waiting for a count");
        require(std::chrono::steady_clock::now() < end, "Child exceeded 15 seconds");
    }
    void pause() const {
        check();
        std::this_thread::sleep_for(2ms);
    }
};

#ifdef _WIN32
struct Handle {
    HANDLE value = nullptr;
    Handle() = default;
    Handle(const Handle&) = delete;
    void close() {
        if (value) CloseHandle(value);
        value = nullptr;
    }
    ~Handle() { close(); }
};

struct Child {
    Handle process, input, output;
    ~Child() {
        if (process.value && WaitForSingleObject(process.value, 0) == WAIT_TIMEOUT) {
            TerminateProcess(process.value, 1);
            WaitForSingleObject(process.value, 5000);
        }
    }

    void start(const fs::path& home, unsigned initial, bool stream, const fs::path& lock = {}) {
        Handle reader, writer;
        SECURITY_ATTRIBUTES security{sizeof(SECURITY_ATTRIBUTES), nullptr, TRUE};
        require(CreatePipe(&reader.value, &input.value, &security, 4096) &&
                CreatePipe(&output.value, &writer.value, &security, 4096) &&
                SetHandleInformation(input.value, HANDLE_FLAG_INHERIT, 0) &&
                SetHandleInformation(output.value, HANDLE_FLAG_INHERIT, 0), "Cannot create count pipes");

        std::wstring exe(32768, L'\0');
        auto n = GetModuleFileNameW(nullptr, exe.data(), static_cast<DWORD>(exe.size()));
        require(n && n < exe.size(), "Cannot locate application");
        exe.resize(n);
        auto command = L"\"" + exe + L"\" --count " + std::to_wstring(initial) +
                       (stream ? L" --stream" : L" add unknown");
        if (!lock.empty()) command = L"\"" + exe + L"\" --try-lock \"" + lock.wstring() + L"\"";
        std::wstring environment = L"LOCALAPPDATA=" + home.wstring() + L'\0';
        if (const auto* system = _wgetenv(L"SystemRoot"))
            environment += std::wstring(L"SystemRoot=") + system + L'\0';
        environment += L"USERPROFILE=" + home.wstring() + L'\0';

        STARTUPINFOEXW info{};
        info.StartupInfo.cb = sizeof(info);
        info.StartupInfo.dwFlags = STARTF_USESTDHANDLES;
        info.StartupInfo.hStdInput = reader.value;
        info.StartupInfo.hStdOutput = info.StartupInfo.hStdError = writer.value;
        SIZE_T bytes = 0;
        InitializeProcThreadAttributeList(nullptr, 1, 0, &bytes);
        std::vector<unsigned char> storage(bytes);
        info.lpAttributeList = reinterpret_cast<LPPROC_THREAD_ATTRIBUTE_LIST>(storage.data());
        require(InitializeProcThreadAttributeList(info.lpAttributeList, 1, 0, &bytes),
                "Cannot initialize handle list");
        // Several checks may launch simultaneously. Only these two handles can
        // cross the process boundary, so each client receives its own EOF.
        HANDLE handles[] = {reader.value, writer.value};
        PROCESS_INFORMATION launched{};
        bool ok = UpdateProcThreadAttribute(info.lpAttributeList, 0, PROC_THREAD_ATTRIBUTE_HANDLE_LIST,
                    handles, sizeof(handles), nullptr, nullptr) &&
                  CreateProcessW(exe.c_str(), command.data(), nullptr, nullptr, TRUE,
                    EXTENDED_STARTUPINFO_PRESENT | CREATE_NO_WINDOW | CREATE_UNICODE_ENVIRONMENT,
                    environment.data(), home.c_str(), &info.StartupInfo, &launched);
        DeleteProcThreadAttributeList(info.lpAttributeList);
        require(ok, "Cannot start count process");
        process.value = launched.hProcess;
        CloseHandle(launched.hThread);
    }

    void send(std::string_view action) {
        DWORD n = 0;
        require(WriteFile(input.value, action.data(), static_cast<DWORD>(action.size()), &n, nullptr)
                && n == action.size(), "Child stopped reading commands");
    }

    int next(const Deadline& deadline) {
        for (;;) {
            DWORD available = 0;
            if (!PeekNamedPipe(output.value, nullptr, 0, nullptr, &available, nullptr)) {
                if (GetLastError() == ERROR_BROKEN_PIPE) return -1;
                throw std::runtime_error("Cannot poll child");
            }
            if (available) {
                unsigned char byte = 0;
                DWORD n = 0;
                require(ReadFile(output.value, &byte, 1, &n, nullptr) && n == 1, "Cannot read count");
                return byte;
            }
            deadline.pause();
        }
    }

    void finish(const Deadline& deadline, int expected) {
        input.close();
        require(next(deadline) == -1, "Unexpected child output");
        while (WaitForSingleObject(process.value, 0) == WAIT_TIMEOUT) deadline.pause();
        DWORD code = 0;
        require(GetExitCodeProcess(process.value, &code) && code == static_cast<DWORD>(expected),
                "Unexpected child exit");
        process.close();
    }
};
#else
struct Descriptor {
    int value;
    ~Descriptor() { if (value >= 0) close(value); }
};

struct Child {
    Descriptor channel{-1};
    pid_t pid = -1;
    Child() = default;
    Child(const Child&) = delete;
    ~Child() {
        if (pid > 0) {
            kill(pid, SIGKILL);
            while (waitpid(pid, nullptr, 0) < 0 && errno == EINTR) {}
        }
    }

    void start(const fs::path& home, unsigned initial, bool stream, const fs::path& lock = {}) {
#ifdef __APPLE__
        std::uint32_t length = 0;
        _NSGetExecutablePath(nullptr, &length);
        std::vector<char> path(length);
        require(length && !_NSGetExecutablePath(path.data(), &length), "Cannot locate application");
        auto exe = fs::canonical(path.data()).string();
#else
        std::string exe = "/proc/self/exe";
#endif
        std::array<std::string, 5> args{exe, "--count", std::to_string(initial),
                                       stream ? "--stream" : "add", "unknown"};
        if (!lock.empty()) args = {exe, "--try-lock", lock.string()};
        char* argv[] = {args[0].data(), args[1].data(), args[2].data(), args[3].data(),
                        stream ? nullptr : args[4].data(), nullptr};
        if (!lock.empty()) argv[3] = nullptr;
        auto user = "HOME=" + home.string(), data = "XDG_DATA_HOME=" + home.string();
        char* env[] = {user.data(), data.data(), nullptr};
        int pair[2];
#ifdef __APPLE__
        require(socketpair(AF_UNIX, SOCK_STREAM, 0, pair) == 0, "Cannot create socket pair");
#else
        require(socketpair(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0, pair) == 0, "Cannot create socket pair");
#endif
        channel.value = pair[0];
        Descriptor remote{pair[1]};
        // Keep the source descriptor out of the three standard streams, even
        // when a desktop launcher has closed one or more of them.
        if (remote.value < 3) {
            int copy = fcntl(remote.value, F_DUPFD_CLOEXEC, 3);
            require(copy >= 0, "Cannot duplicate socket");
            close(remote.value);
            remote.value = copy;
        }
        posix_spawn_file_actions_t actions;
        require(!posix_spawn_file_actions_init(&actions), "Cannot initialize child streams");
        int error = 0;
        for (int i = 0; i < 3 && !error; ++i)
            error = posix_spawn_file_actions_adddup2(&actions, remote.value, i);
#if defined(__GLIBC__) && defined(__GLIBC_PREREQ)
#if __GLIBC_PREREQ(2,34)
        if (!error) error = posix_spawn_file_actions_addclosefrom_np(&actions, 3);
#endif
#endif
#ifdef __APPLE__
        posix_spawnattr_t attr;
        if (posix_spawnattr_init(&attr)) {
            posix_spawn_file_actions_destroy(&actions);
            throw std::runtime_error("Cannot initialize spawn attributes");
        }
        if (!error) error = posix_spawnattr_setflags(&attr, POSIX_SPAWN_CLOEXEC_DEFAULT);
        auto attributes = &attr;
#else
        const posix_spawnattr_t* attributes = nullptr;
#endif
        pid_t child = -1;
        if (!error) error = posix_spawn(&child, exe.c_str(), &actions, attributes, argv, env);
#ifdef __APPLE__
        posix_spawnattr_destroy(&attr);
#endif
        posix_spawn_file_actions_destroy(&actions);
        if (error) throw std::system_error(error, std::generic_category(), "Cannot start count process");
        pid = child;
    }

    void send(std::string_view action) {
        require(::send(channel.value, action.data(), action.size(), MSG_NOSIGNAL | MSG_DONTWAIT)
                == static_cast<ssize_t>(action.size()), "Child stopped reading commands");
    }

    int next(const Deadline& deadline) {
        for (;;) {
            unsigned char byte = 0;
            auto n = recv(channel.value, &byte, 1, MSG_DONTWAIT);
            if (n == 1) return byte;
            if (!n) return -1;
            require(errno == EINTR || errno == EAGAIN || errno == EWOULDBLOCK, "Cannot read count");
            deadline.pause();
        }
    }

    void finish(const Deadline& deadline, int expected) {
        shutdown(channel.value, SHUT_WR);
        require(next(deadline) == -1, "Unexpected child output");
        int status = 0;
        for (;;) {
            auto done = waitpid(pid, &status, WNOHANG);
            if (done == pid) { pid = -1; break; }
            if (done < 0 && errno == ECHILD) pid = -1;
            require(done == 0 || errno == EINTR, "Cannot wait for child");
            deadline.pause();
        }
        require(WIFEXITED(status) && WEXITSTATUS(status) == expected, "Unexpected child exit");
    }
};
#endif

// Opening an existing file must succeed on both attempts. Only a native
// lock conflict counts as contention. Closing the handle releases the lock.
struct FileLock {
#ifdef _WIN32
    Handle file;
    bool acquire(const fs::path &path) {
        file.value = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
            nullptr, OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT, nullptr);
        if (file.value == INVALID_HANDLE_VALUE) {
            file.value = nullptr;
            throw std::runtime_error("Cannot open lock target");
        }
        BY_HANDLE_FILE_INFORMATION info{};
        require(GetFileType(file.value) == FILE_TYPE_DISK && GetFileInformationByHandle(file.value, &info) &&
                !(info.dwFileAttributes & (FILE_ATTRIBUTE_REPARSE_POINT | FILE_ATTRIBUTE_DIRECTORY)),
                "Invalid lock target");
        OVERLAPPED range{};
        if (LockFileEx(file.value, LOCKFILE_EXCLUSIVE_LOCK | LOCKFILE_FAIL_IMMEDIATELY, 0, 1, 0, &range))
            return true;
        require(GetLastError() == ERROR_LOCK_VIOLATION, "Cannot lock first byte");
        return false;
    }
#else
    Descriptor file{-1};
    bool acquire(const fs::path &path) {
        file.value = open(path.c_str(), O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
        struct stat info{};
        require(file.value >= 0 && !fstat(file.value, &info) && S_ISREG(info.st_mode), "Invalid lock target");
        if (flock(file.value, LOCK_EX | LOCK_NB) == 0) return true;
        require(errno == EWOULDBLOCK, "Cannot lock file");
        return false;
    }
#endif
};

constexpr int busy = 3;

void verifyLock(const fs::path &path, const Deadline &deadline) {
    auto probe = [&](int expected) {
        deadline.check();
        Child child;
        child.start(path.parent_path(), 0, false, fs::absolute(path));
        child.finish(deadline, expected);
    };
    {
        FileLock owner;
        require(owner.acquire(path), "Initial file lock refused");
        probe(busy);
    }
    probe(0);
}

void expectCount(Child& child, const Deadline& deadline, unsigned expected, unsigned index) {
    for (char c : std::to_string(expected) + "\n") {
        int byte = child.next(deadline);
        if (byte != c) throw std::runtime_error("Counter " + std::to_string(index) +
            " expected " + std::to_string(expected) + ", got byte " + std::to_string(byte));
    }
}

void counters(const fs::path& home, const Deadline& deadline, std::uint32_t seed) {
    for (unsigned base = 0; base < 12; base += 4) {
        std::array<Child, 4> children;
        std::array<unsigned, 4> values{};
        for (unsigned i = 0; i < 4; ++i) {
            deadline.check();
            values[i] = (seed % 970 + (base + i) * 53) % 970;
            if (!base && i < 2) values[i] = i ? 999 : 0;
            children[i].start(home, values[i], true);
        }
        // All four must reply while their inputs are still open. Interleave
        // distinct mutations and read replies in reverse order.
        for (unsigned i = 0; i < 4; ++i) expectCount(children[i], deadline, values[i], base + i);
        for (unsigned step = 0; step < 3; ++step) {
            deadline.check();
            for (unsigned i = 0; i < 4; ++i) {
                switch ((i + step) % 4) {
                    case 0: children[i].send("undo\n"); if (values[i]) --values[i]; break;
                    case 2: children[i].send("reset\n"); values[i] = 0; break;
                    default: children[i].send("add\n"); if (values[i] < 999) ++values[i];
                }
            }
            for (int i = 3; i >= 0; --i) expectCount(children[i], deadline, values[i], base + i);
        }
        for (auto& child : children) child.finish(deadline, 0);
    }
}
}

int tryFileLock(const fs::path &path) {
    return FileLock{}.acquire(path) ? 0 : busy;
}

Check checkChildren(std::string_view id, std::uint32_t seed, const std::atomic<bool>& stop) {
    if (id == "S06")
        return checkStorage(id, seed, [&](const fs::path &path) { verifyLock(path, Deadline{stop}); });
    const bool invalid = id == "P01";
    Check result{std::string(id), "fail", invalid ? "Exit 2, empty output and unchanged saved tally"
        : "12 independent counts, four live at once, 48 exact lines and clean exits", ""};
    try {
        Deadline deadline{stop};
        Scratch home;
#ifdef _WIN32
        auto profile = home.dir / "Orbit Lab";
#elif defined(__APPLE__)
        auto profile = home.dir / "Library/Application Support/Orbit Lab";
#else
        auto profile = home.dir / "orbit-lab";
#endif
        fs::create_directories(profile);
        saveTally(profile, 37);
        auto file = profile / "tally.sav";
        auto saved = fs::last_write_time(file);
        if (invalid) {
            Child child;
            child.start(home.dir, 41, false);
            child.finish(deadline, 2);
            result.observed = "Unknown action after add returned 2, no bytes written";
        } else {
            counters(home.dir, deadline, seed);
            result.observed = "12 children in 3 groups of 4, 48 replies matched, all exited 0";
        }
        require(fs::last_write_time(file) == saved && fs::file_size(file) == 7 &&
                !fs::exists(profile / "tally.pending") && !fs::exists(profile / "tally.previous") &&
                loadTally(profile) == 37, "Saved tally changed");
        result.observed += ", saved tally unchanged";
        result.status = "pass";
    } catch (const std::exception& error) {
        result.observed = error.what();
    }
    return result;
}
}
