#include "terminal.hpp"
#include "graphics.hpp"
#include <algorithm>
#include <cstdlib>
#include <iostream>
#include <stdexcept>
#include <utility>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#else
#include <cerrno>
#include <csignal>
#include <fcntl.h>
#include <poll.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>
#endif

namespace orbit {
namespace {
using Lines = std::vector<std::string>;
using Size = std::pair<int, int>;
constexpr int waitMs = 60;

std::string caption(const Check &item) {
    return item.id + "  " + std::string(title(item.id));
}

void paragraph(Lines &lines, const std::string &label, std::string_view text, int width) {
    // Wrap at a word boundary when possible. A long identifier must also advance.
    const std::size_t room = width - 11;
    bool first = true;
    do {
        auto n = std::min(room, text.size());
        if (n < text.size()) {
            const auto space = text.rfind(' ', n);
            if (space != text.npos && space > 0) n = space;
        }
        lines.push_back((first ? label : "          ") + std::string(text.substr(0, n)));
        first = false;
        text.remove_prefix(n);
        while (!text.empty() && text.front() == ' ') text.remove_prefix(1);
    } while (!text.empty());
}

Lines page(const std::vector<Check> &rows, int selected, Size size, const std::string &state) {
    const auto [width, height] = size;
    const auto &item = rows[selected];
    Lines lines;
    if (height < 7 || width < 40) {
        lines = {"> " + caption(item), item.status, state, "j/k move  q quit"};
    } else {
        const int count = static_cast<int>(rows.size());
        Lines details;
        paragraph(details, "Expected  ", item.expected, width);
        paragraph(details, "Observed  ", item.observed, width);
        if (int(details.size()) > height - 5) {
            details.resize(height - 5);
            details.back() = "... press e to export full results";
        }
        const int capacity = std::min(height - 4 - int(details.size()), count);
        const int first = std::clamp(selected - capacity/2, 0, count - capacity);
        lines = {"Orbit Lab   " + std::to_string(selected+1) + "/" + std::to_string(count) +
                 "   " + state, "j/k move   g/G first/last   q quit"};
        for (int i = first; i < first + capacity; ++i) {
            const auto &row = rows[i];
            lines.push_back(std::string(i == selected ? "> " : "  ") + row.id + "  " + row.status +
                std::string(11 - row.status.size(), ' ') + std::string(title(row.id)));
        }
        lines.insert(lines.end(), details.begin(), details.end());
        lines.push_back("r run checks   c cancel   e export");
        lines.push_back("Graphics need the desktop window");
    }
    if (int(lines.size()) > height) lines.resize(height);
    for (auto &line : lines) {
        // Keep one free column to avoid wrapping. Check diagnostics are data,
        // never terminal instructions.
        if (int(line.size()) >= width) line.resize(width - 1);
        for (char &c : line) if (c < ' ' || c > '~') c = '?';
    }
    return lines;
}

bool accent(const std::string &line) {
    return line.rfind("> ", 0) == 0 || line.rfind("Orbit Lab", 0) == 0;
}

#ifdef _WIN32
bool interactive() {
    DWORD mode;
    return GetConsoleMode(GetStdHandle(STD_INPUT_HANDLE), &mode) &&
           GetConsoleMode(GetStdHandle(STD_OUTPUT_HANDLE), &mode);
}

// Console input records need no changes to line editing, echo or VT modes.
// The private buffer disappears when its last handle closes, even on a crash.
struct Screen {
    HANDLE input = GetStdHandle(STD_INPUT_HANDLE);
    HANDLE previous = GetStdHandle(STD_OUTPUT_HANDLE);
    HANDLE buffer = CreateConsoleScreenBuffer(GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE,
                                              nullptr, CONSOLE_TEXTMODE_BUFFER, nullptr);
    Screen() {
        if (buffer == INVALID_HANDLE_VALUE) throw std::runtime_error("Cannot create console screen");
        if (!SetConsoleActiveScreenBuffer(buffer)) {
            CloseHandle(buffer);
            throw std::runtime_error("Cannot activate console screen");
        }
    }
    ~Screen() {
        SetConsoleActiveScreenBuffer(previous);
        CloseHandle(buffer);
    }
    SMALL_RECT window{};
    Size size() {
        CONSOLE_SCREEN_BUFFER_INFO info{};
        if (!GetConsoleScreenBufferInfo(buffer, &info)) throw std::runtime_error("Cannot read console size");
        window = info.srWindow;
        return {window.Right - window.Left + 1, window.Bottom - window.Top + 1};
    }
    void draw(const Lines &lines, Size size, bool color) {
        const auto [width, height] = size;
        std::vector<CHAR_INFO> cells(width * height);
        for (auto &cell : cells) {
            cell.Char.UnicodeChar = L' ';
            cell.Attributes = 7;
        }
        for (int y = 0; y < int(lines.size()); ++y) {
            const WORD ink = color && accent(lines[y]) ? 11 : 7;
            for (int x = 0; x < int(lines[y].size()); ++x) {
                auto &cell = cells[y * width + x];
                cell.Char.UnicodeChar = lines[y][x];
                cell.Attributes = ink;
            }
        }
        SMALL_RECT region = window;
        if (!WriteConsoleOutputW(buffer, cells.data(), {SHORT(width), SHORT(height)}, {0, 0}, &region))
            throw std::runtime_error("Cannot write console screen");
    }
    char key() {
        if (WaitForSingleObject(input, waitMs) == WAIT_TIMEOUT) return 0;
        INPUT_RECORD event{};
        DWORD n;
        if (!ReadConsoleInputW(input, &event, 1, &n) || !n) return 'q';
        if (event.EventType != KEY_EVENT || !event.Event.KeyEvent.bKeyDown) return 0;
        const auto &key = event.Event.KeyEvent;
        switch (key.wVirtualKeyCode) {
            case VK_UP: return 'k';
            case VK_DOWN: return 'j';
            case VK_HOME: return 'g';
            case VK_END: return 'G';
        }
        return key.uChar.UnicodeChar < 128 ? char(key.uChar.UnicodeChar) : 0;
    }
};
#else
bool interactive() {
    return isatty(STDIN_FILENO) && isatty(STDOUT_FILENO);
}

struct Screen {
    int writer = -1;
    pid_t guard = -1;
    int escape = 0;
    Screen() {
        termios original{};
        int channel[2];
        if (tcgetattr(STDIN_FILENO, &original) || pipe(channel))
            throw std::runtime_error("Cannot read terminal settings");
        // Start before any suite threads. EOF also reaches the guard after
        // SIGKILL. Executed children must never keep the write end alive.
        if (fcntl(channel[1], F_SETFD, FD_CLOEXEC) == 0) guard = fork();
        if (guard == 0) {
            close(channel[1]);
            for (int sig : {SIGINT, SIGHUP, SIGTERM, SIGTTOU}) signal(sig, SIG_IGN);
            char byte;
            while (read(channel[0], &byte, 1) < 0 && errno == EINTR) {}
            while (tcsetattr(STDIN_FILENO, TCSANOW, &original) && errno == EINTR) {}
            constexpr char leave[] = "\033[0m\033[?1049l";
            const auto ignored = write(STDOUT_FILENO, leave, sizeof(leave)-1);
            (void)ignored;
            _exit(0);
        }
        close(channel[0]);
        writer = channel[1];
        termios mode = original;
        mode.c_lflag &= ~(ICANON | ECHO);
        mode.c_cc[VMIN] = 1;
        mode.c_cc[VTIME] = 0;
        if (guard < 0 || tcsetattr(STDIN_FILENO, TCSANOW, &mode)) {
            finish();
            throw std::runtime_error("Cannot prepare terminal");
        }
        std::cout << "\033[?1049h";
    }
    void finish() {
        close(writer);
        if (guard > 0) while (waitpid(guard, nullptr, 0) < 0 && errno == EINTR) {}
    }
    ~Screen() { finish(); }
    Size size() {
        winsize size{};
        if (ioctl(STDOUT_FILENO, TIOCGWINSZ, &size)) throw std::runtime_error("Cannot read terminal size");
        return {size.ws_col ? size.ws_col : 80, size.ws_row ? size.ws_row : 24};
    }
    void draw(const Lines &lines, Size, bool color) {
        std::cout << "\033[H\033[2J";
        for (std::size_t i = 0; i < lines.size(); ++i) {
            if (i) std::cout << "\033[" << i + 1 << ";1H";
            if (color && accent(lines[i])) std::cout << "\033[96m" << lines[i] << "\033[0m";
            else std::cout << lines[i];
        }
        if (!std::cout.flush()) throw std::runtime_error("Cannot draw terminal");
    }
    char key() {
        pollfd input{STDIN_FILENO, POLLIN, 0};
        const int ready = poll(&input, 1, waitMs);
        if (!ready || (ready < 0 && errno == EINTR)) return 0;
        char c;
        if (ready < 0 || read(STDIN_FILENO, &c, 1) != 1) return 'q';
        if (c == '\033') { escape = 1; return 0; }
        if (escape == 1 && (c == '[' || c == 'O')) { escape = 2; return 0; }
        const int prior = std::exchange(escape, 0);
        if (prior != 2) return c;
        if (c == 'A') return 'k';
        if (c == 'B') return 'j';
        if (c == 'H') return 'g';
        if (c == 'F') return 'G';
        return 0;
    }
};
#endif
}

int terminal(Suite &suite) {
    const char *term = std::getenv("TERM");
    if (!interactive() || (term && std::string_view(term) == "dumb")) {
        for (const auto &row : suite.snapshot()) std::cout << caption(row) << '\n';
        return std::cout.flush() ? 0 : 1;
    }
    const char *noColor = std::getenv("NO_COLOR");
    Screen screen;
    Lines previous;
    Size last{};
    int selected = 0;
    std::string message = "Ready";
    for (;;) {
        auto size = screen.size();
        size.first = std::clamp(size.first, 1, 512);
        size.second = std::clamp(size.second, 1, 256);
        const bool running = suite.running();
        const auto rows = suite.snapshot();
        const int total = int(rows.size());
        const auto done = std::count_if(rows.begin(), rows.end(), [](const Check &row) {
            return row.observed != "Not run";
        });
        auto state = message;
        if (running) state = "Running " + std::to_string(done) + "/" + std::to_string(total);
        else if (state.empty()) {
            const auto passed = std::count_if(rows.begin(), rows.end(), [](const Check &r) { return r.status == "pass"; });
            const auto failed = std::count_if(rows.begin(), rows.end(), [](const Check &r) { return r.status == "fail"; });
            state = "Done  " + std::to_string(passed) + " pass  " + std::to_string(failed) + " fail  " +
                    std::to_string(total - passed - failed) + " open";
        }
        auto lines = page(rows, selected, size, state);
        if (lines != previous || size != last) {
            screen.draw(lines, size, !noColor || !*noColor);
            previous = std::move(lines);
            last = size;
        }
        switch (screen.key()) {
            case 'q': return 0;
            case 'j': selected = std::min(selected + 1, total - 1); break;
            case 'k': selected = std::max(selected - 1, 0); break;
            case 'g': selected = 0; break;
            case 'G': selected = total - 1; break;
            case 'r':
                if (!suite.running()) {
                    suite.start(42);
                    message.clear();
                }
                break;
            case 'c':
                if (suite.running()) {
                    suite.cancel();
                    message = "Cancelled";
                }
                break;
            case 'e':
                try {
                    const auto path = exportResults(suite.json());
                    message = "Saved " + path.filename().u8string();
                } catch (const std::exception &) { message = "Export failed"; }
                break;
        }
    }
}
}
