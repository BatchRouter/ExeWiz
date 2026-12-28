#include "model.hpp"
#include <charconv>
#include <cmath>

std::optional<int> parse_limit(std::string_view text) {
    if (!text.empty() && text.back() == '\n') {
        text.remove_suffix(1);
        if (!text.empty() && text.back() == '\r') text.remove_suffix(1);
    }
    if (text.empty()) return std::nullopt;
    int value;
    const auto end = text.data() + text.size();
    const auto result = std::from_chars(text.data(), end, value);
    if (result.ec != std::errc{} || result.ptr != end || value < 1 || value > 999)
        return std::nullopt;
    return value;
}

Motion::Motion(double seconds) {
    auto wave = [seconds](double period) {
        return 1.0 - std::abs(std::fmod(seconds, period)*2/period-1);
    };
    angle = std::fmod(seconds, 6.0) * std::acos(-1.0) / 3;
    morph = (1-std::cos(angle))/2;
    x = wave(4);
    y = wave(3);
}

bool verify_model() {
    auto cap = parse_limit("7\r\n");
    if (cap != 7 || parse_limit("0") || parse_limit("999x")) return false;
    Tally t(*cap);
    for (int i = 0; i < 10; ++i) t.add();
    if (t.value() != 7) return false;
    t.undo();
    if (t.value() != 6) return false;
    t.reset();
    t.undo();
    return t.value() == 0 && Motion(3).morph == 1 && Motion(6).morph == 0
        && Motion(2).x == 1 && Motion(1.5).y == 1 && Motion(86400).angle == 0;
}
