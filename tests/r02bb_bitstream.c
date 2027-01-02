/* Offline deterministic reader boundary test. No external media or vehicle use. */
#include "h264bsd_stream.h"
#ifdef R02E_HOST
#include <stdlib.h>
#endif

/* Independent bit-by-bit oracle. It reads no byte beyond the input length.
 * Failed flush intentionally retains the pointer, as in the upstream API. */
static u32 oracle_show(const u8 *buf, u32 count, u32 read)
{
    u32 k, word = 0;
    for (k = 0; k < 32u; ++k) {
        u32 index = read + k;
        word <<= 1;
        if (index < count * 8u)
            word |= ((u32)buf[index >> 3] >> (7u - (index & 7u))) & 1u;
    }
    return word;
}

static int same(const strmData_t *a, const strmData_t *b)
{
    return a->pStrmBuffStart == b->pStrmBuffStart &&
           a->pStrmCurrPos == b->pStrmCurrPos &&
           a->strmBuffSize == b->strmBuffSize &&
           a->strmBuffReadBits == b->strmBuffReadBits &&
           a->bitPosInWord == b->bitPosInWord;
}

static int check_buffer(u8 *buf, u32 count, u32 pattern)
{
    u32 j, pos, n;
    for (j = 0; j < count; ++j)
        buf[j] = (u8)((j * 113u + pattern * 197u) ^ (j >> 2));
    /* Cover exact 32-bit boundary, 5-byte unaligned path, zero-length
     * buffers, all bit offsets, every short tail and past-end state. */
    for (pos = 0; pos <= count * 8u + 8u; ++pos) {
        strmData_t original, fast, expected, slow;
        u32 result, want, capped;
        capped = pos <= count * 8u ? pos >> 3 : count;
        original.pStrmBuffStart = buf;
        original.pStrmCurrPos = buf + capped;
        original.bitPosInWord = pos & 7u;
        original.strmBuffSize = count;
        original.strmBuffReadBits = pos;
        fast = original;
        slow = original;
        want = oracle_show(buf, count, pos);
        /* Parenthesized symbol suppresses function-like candidate macro. */
        if (h264bsdShowBits32(&fast) != want ||
            (h264bsdShowBits32)(&slow) != want ||
            !same(&fast, &original) || !same(&slow, &original))
            return 1;
        for (n = 0; n <= 40u; ++n) {
            fast = original;
            slow = original;
            expected = original;
            expected.strmBuffReadBits += n;
            expected.bitPosInWord = expected.strmBuffReadBits & 7u;
            want = 0xffffffffu;
            if (expected.strmBuffReadBits <= count * 8u) {
                expected.pStrmCurrPos = buf + (expected.strmBuffReadBits >> 3);
                want = 0u;
            }
            result = h264bsdFlushBits(&fast, n);
            if (result != want || (h264bsdFlushBits)(&slow, n) != want ||
                !same(&fast, &expected) || !same(&slow, &expected))
                return 2;
            if (h264bsdShowBits32(&fast) != oracle_show(buf, count, pos+n))
                return 3;
        }
    }
    return 0;
}

int smoke_main(void)
{
    static const u32 extra[] = {63u,64u,65u,127u,128u};
    u32 i, prefix, pattern;
    for (i = 0; i < 38u; ++i) {
        u32 count = i <= 32u ? i : extra[i-33u];
        for (prefix = 0; prefix < 4u; ++prefix) {
            for (pattern = 0; pattern < 2u; ++pattern) {
                int rc;
#ifdef R02E_HOST
                /* Allocate to the exact end for ASan over-read checks. */
                u8 *raw = malloc(count + prefix + (count == 0u));
                if (!raw) return 4;
#else
                u8 storage[132];
                u8 *raw = storage;
#endif
                rc = check_buffer(raw + prefix, count, pattern);
#ifdef R02E_HOST
                free(raw);
#endif
                if (rc) return rc;
            }
        }
    }
    return 0;
}
#ifdef R02E_HOST
int main(void) { return smoke_main(); }
#endif
