#pragma once
#include <cstdint>
#include <string>
#include <string_view>

namespace orbit {
struct Check {
    std::string id;
    std::string status;
    std::string expected;
    std::string observed;
};
}
