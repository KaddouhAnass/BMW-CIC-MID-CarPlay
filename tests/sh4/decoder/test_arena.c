#include "arena.h"
#include <assert.h>
#include <stdio.h>
#include <stdint.h>
int main(void)
{
    uint8_t *a=r02e_alloc(15), *b=r02e_alloc(17), *c;
    struct r02e_arena_stats s;
    assert(a && b && ((uintptr_t)a%16)==0 && ((uintptr_t)b%16)==0);
    a[14]=0x12; b[16]=0x34;
    s=r02e_stats(); assert(s.live==32 && s.peak_live==32 && s.reserved==48 && s.live_blocks==2);
    r02e_free(a); c=r02e_alloc(7); assert(c==a && b[16]==0x34);
    r02e_free(c); r02e_free(b); r02e_free(0);
    s=r02e_stats(); assert(s.live==0 && s.live_blocks==0 && s.reserved==48);
    assert(r02e_alloc(SIZE_MAX)==0);
    assert(r02e_alloc(s.capacity)==0);
    r02e_free(c); r02e_free(&s);
    s=r02e_stats();
    assert(s.faults==2 && s.failures==2 && s.allocations==3 && s.live==0);
    puts("PASS: bounded arena alignment, reuse, high-water, invalid/double free, overflow and exhaustion");
    return 0;
}
