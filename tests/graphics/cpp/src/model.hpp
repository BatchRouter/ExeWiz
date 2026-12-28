#pragma once
#include <optional>
#include <string_view>

std::optional<int> parse_limit(std::string_view text);

class Tally {
    int value_ = 0;
    int limit_;
public:
    explicit Tally(int limit) : limit_(limit) {}
    void add() { if (value_ < limit_) ++value_; }
    void undo() { if (value_) --value_; }
    void reset() { value_ = 0; }
    int value() const { return value_; }
    int limit() const { return limit_; }
};

struct Motion {
    float angle, morph, x, y;
    explicit Motion(double seconds);
};
bool verify_model();
