#ifndef MID_BOUNDS_H
#define MID_BOUNDS_H
#include <stddef.h>
#include <stdint.h>

/* With 32-bit operands, the full product always fits uint64_t. No
 * compiler division helper is needed. Keep the division form on hosts
 * having a wider size_t, where multiplication could overflow. */
static inline int mid_buffer_fits32(uint32_t len,uint32_t pitch,
                                   uint32_t cols,uint32_t rows)
{
    if (!rows || !cols || pitch<cols || len<cols) return 0;
    return (uint64_t)(rows-1)*(uint64_t)pitch <= (uint64_t)(len-cols);
}
static inline int mid_buffer_fits(size_t len,size_t pitch,size_t cols,size_t rows)
{
    if (sizeof(size_t)<=sizeof(uint32_t))
        return mid_buffer_fits32((uint32_t)len,(uint32_t)pitch,(uint32_t)cols,(uint32_t)rows);
    if (!rows || !cols || pitch<cols || len<cols) return 0;
    return rows==1 || rows-1<=(len-cols)/pitch;
}
#endif
