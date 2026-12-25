#include "model.hpp"
#include <cassert>

int main() {
    assert(verify_model());
    assert(parse_limit("999\n") == 999);
    assert(!parse_limit("+2"));
    assert(!parse_limit("7\n\n"));
    assert(!parse_limit("1000"));
    assert(!parse_limit(""));
    assert(Motion(2.5).x == 0.75f);
    assert(Motion(2.25).y == 0.5f);
}
