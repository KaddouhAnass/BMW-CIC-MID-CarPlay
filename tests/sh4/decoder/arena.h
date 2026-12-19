#ifndef R02E_ARENA_H
#define R02E_ARENA_H
#include <stddef.h>
#include <stdint.h>
/* Bounded, deterministic fixture-only allocator; not a general-purpose heap. */
struct r02e_arena_stats {
    size_t live, peak_live, reserved, capacity, live_blocks;
    size_t allocations, failures, faults;
};
void *r02e_alloc(size_t size);
void r02e_free(void *ptr);
struct r02e_arena_stats r02e_stats(void);
#endif
