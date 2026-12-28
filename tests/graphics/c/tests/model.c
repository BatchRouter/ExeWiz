#include <assert.h>
#include "model.h"

int main(void) {
    assert(check_model());
    assert(parse_limit(NULL, 0) == 0);
    assert(parse_limit("999\n", 4) == 999);
    assert(!parse_limit("1\n\n", 3));
    assert(!parse_limit("7\0", 2));
    assert(pose(2.5).x == 0.75f);
    assert(pose(2.25).y == 0.5f);
}
