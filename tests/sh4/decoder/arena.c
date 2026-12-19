#include "arena.h"

#ifndef R02E_ARENA_SIZE
#define R02E_ARENA_SIZE (32u * 1024u * 1024u)
#endif
#ifndef R02E_MAX_SLOTS
#define R02E_MAX_SLOTS 256u
#endif
#define ALIGNMENT 16u

static uint8_t memory[R02E_ARENA_SIZE] __attribute__((aligned(ALIGNMENT)));
/* A freed extent can be reused but not split or coalesced. This makes the
 * high-water mark explicit; reserve is not a measurement of target RAM. */
struct extent { size_t offset, capacity, requested; int active; };
static struct extent extents[R02E_MAX_SLOTS];
static size_t count;
static struct r02e_arena_stats stats = {0,0,0,R02E_ARENA_SIZE,0,0,0,0};

void *r02e_alloc(size_t size)
{
    size_t i, needed;
    if (!size) size = 1;
    if (size > SIZE_MAX - (ALIGNMENT-1u)) goto fail;
    needed = (size + ALIGNMENT-1u) & ~(size_t)(ALIGNMENT-1u);
    for (i=0;i<count;i++) {
        if (!extents[i].active && extents[i].capacity >= needed) break;
    }
    if (i == count) {
        if (count == R02E_MAX_SLOTS || needed > stats.capacity - stats.reserved) goto fail;
        extents[i].offset = stats.reserved;
        extents[i].capacity = needed;
        stats.reserved += needed;
        count++;
    }
    extents[i].requested = size;
    extents[i].active = 1;
    stats.live += size;
    if (stats.live > stats.peak_live) stats.peak_live = stats.live;
    stats.live_blocks++;
    stats.allocations++;
    return memory + extents[i].offset;
fail:
    stats.failures++;
    return 0;
}

void r02e_free(void *ptr)
{
    size_t i;
    if (!ptr) return;
    for(i=0;i<count;i++) {
        if (ptr == memory + extents[i].offset) {
            if (!extents[i].active) break;
            stats.live -= extents[i].requested;
            stats.live_blocks--;
            extents[i].active=0;
            return;
        }
    }
    /* Invalid/double free is a sticky error; never dereference the pointer. */
    stats.faults++;
}

struct r02e_arena_stats r02e_stats(void) { return stats; }
