#ifndef ORBIT_CONTRACT_H
#define ORBIT_CONTRACT_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct { uint8_t tag; uint64_t number; int16_t delta; } Record;
typedef struct { float x, y, z, w; } Quad;
typedef struct { int32_t integers; double doubles; } Sums;
typedef struct {
    size_t bytes, alignment, tag, number, delta, pointer_width, long_width, size_width;
} Layout;
typedef int (*Callback)(void *, int);
typedef struct { Callback function; void *context; } Slot;
typedef struct { unsigned allocated, released; } Counts;

// Keep the interface in C. Only the producer that allocated a buffer may free it.
typedef struct {
    Layout (*layout)(void);
    Record (*by_value)(Record);
    void (*by_pointer)(const Record *, Record *);
    Quad (*quad)(float);
    Sums (*mixed)(int32_t,double,int32_t,double,int32_t,double,int32_t,double,int32_t,double,
                  int32_t,double,int32_t,double,int32_t,double,int32_t,double,int32_t,double);
    uint8_t *(*create)(const uint8_t *, size_t, Counts *);
    int (*copy)(const uint8_t *, size_t, uint8_t *, size_t, size_t *);
    void (*release)(uint8_t *, Counts *);
    int (*add)(int, int);
    void (*bind)(Slot *, Callback, void *);
    int (*dispatch)(const Slot *, int);
} Operations;

typedef struct {
    uint32_t version;
    const Operations *operations;
    const char *(*check_caller)(const Operations *);
    int (*invoke)(Callback, void *, int);
} Extension;
typedef const Extension *(*OpenExtension)(void);

#ifdef __cplusplus
}
#endif
#endif
