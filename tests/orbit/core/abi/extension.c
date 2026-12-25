#include "provider.h"
#include "caller.h"

#if defined(_WIN32)
#define EXPORTED __declspec(dllexport)
#else
#define EXPORTED __attribute__((visibility("default")))
#endif

// External linkage, intentionally absent from the dynamic export table.
int orbit_private_invoke(Callback callback, void *context, int value) {
    return callback(context, value);
}

EXPORTED const Extension *orbit_extension_v1(void) {
    static const Extension api = {1, &provider, check_calls, orbit_private_invoke};
    return &api;
}
