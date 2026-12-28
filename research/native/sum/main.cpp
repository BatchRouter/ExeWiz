#include <charconv>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <string_view>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

static int invalid() {
    std::cerr << "invalid\n";
    return 2;
}

int main(int argc, char **argv) {
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
    _setmode(_fileno(stderr), _O_BINARY);
#endif
    if (argc > 2) return invalid();
    std::ifstream file;
    if (argc == 2) file.open(argv[1], std::ios::binary);
    std::istream &input = argc == 1 ? std::cin : file;
    char data[4097];
    input.read(data, sizeof data);
    if (input.bad() || input.gcount() > 4096) return invalid();
    std::string_view text(data, input.gcount());
    constexpr auto space = " \t\r\n";
    auto start = text.find_first_not_of(space);
    if (start == text.npos) return invalid();
    std::int64_t total = 0;
    while (start != text.npos) {
        auto end = text.find_first_of(space, start);
        auto field = text.substr(start, end - start);
        std::int32_t n;
        auto limit = field.data() + field.size();
        auto result = std::from_chars(field.data(), limit, n);
        if (result.ec != std::errc{} || result.ptr != limit) return invalid();
        total += n;
        start = text.find_first_not_of(space, end);
    }
    std::cout << total << '\n';
}
