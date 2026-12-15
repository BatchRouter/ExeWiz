#ifndef EXEWIZ_SDK_H
#define EXEWIZ_SDK_H

#include <stddef.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#include <wchar.h>
typedef wchar_t ewiz_char;
#define EWIZ_TEXT(s) L##s
#define ewiz_env _wgetenv
#define ewiz_strlen wcslen
#define ewiz_strcmp wcscmp
#define EWIZ_SEPARATOR L'\\'
#else
typedef char ewiz_char;
#define EWIZ_TEXT(s) s
#define ewiz_env getenv
#define ewiz_strlen strlen
#define ewiz_strcmp strcmp
#define EWIZ_SEPARATOR '/'
#endif

static inline int ewiz_sdk_v1(void) {
    const ewiz_char *version = ewiz_env(EWIZ_TEXT("EXEWIZ_SDK_VERSION"));
    return version && ewiz_strcmp(version, EWIZ_TEXT("1")) == 0;
}

/* Return a borrowed environment value. */
static inline const ewiz_char *ewiz_get(const ewiz_char *name) {
    return ewiz_sdk_v1() ? ewiz_env(name) : NULL;
}

static inline int ewiz_slot_valid(const char *slot) {
    if (!slot) return 0;
    for (size_t i = 0; i <= 64; ++i) {
        char c = slot[i];
        if (!c) return i > 0;
        if (!((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') ||
              (i > 0 && (c == '-' || c == '_')))) return 0;
    }
    return 0;
}

/* Capacity is measured in ewiz_char elements, including the terminator. */
static inline int ewiz_save_path(const char *slot, ewiz_char *output, size_t capacity) {
    const ewiz_char *folder = ewiz_get(EWIZ_TEXT("EXEWIZ_SAVE_DIR"));
    if (!folder || !*folder || !output || !ewiz_slot_valid(slot)) return 0;

    size_t count = ewiz_strlen(folder);
    size_t slot_len = strlen(slot);
    const ewiz_char prefix[] = EWIZ_TEXT("slot-");
    const ewiz_char suffix[] = EWIZ_TEXT(".txt");
    size_t prefix_len = sizeof(prefix) / sizeof(*prefix) - 1;
    size_t suffix_len = sizeof(suffix) / sizeof(*suffix);
    size_t extra = 1 + prefix_len + slot_len + suffix_len;
    if (count > capacity || extra > capacity - count) return 0;

    memcpy(output, folder, count * sizeof(*output));
    output[count++] = EWIZ_SEPARATOR;
    memcpy(output + count, prefix, prefix_len * sizeof(*output));
    count += prefix_len;
    for (size_t i = 0; i < slot_len; ++i) output[count++] = (ewiz_char)slot[i];
    memcpy(output + count, suffix, sizeof(suffix));
    return 1;
}

#endif
