#!/usr/bin/env python3
"""Prepare an optional C99 inline bitstream candidate from verified decoder sources."""
import argparse
from pathlib import Path
from prepare_h264bsd import prepare

# Only stable full-word reads and successful cursor advances are inlined.
# Tail, end/error and unusual cases retain the unmodified external functions.
INLINE = b"""
/* R02BB optional portable C99 fast paths, generated after source-lock verification.
 * Keep the original out-of-line symbols and the original debug/NEON behavior.
 * The caller uses the same strmData_t invariants as the upstream reader. */
#if defined(R02BB_INLINE_BITS) && !defined(R02BB_STREAM_IMPL) && !defined(H264DEC_NEON) && !defined(_ASSERT_USED)
static inline u32 r02bbShowBits32(strmData_t *s)
{
    u32 pos = s->bitPosInWord;
    u32 bytes_read = s->strmBuffReadBits >> 3;
    u32 need = 4u + (pos != 0u);
    if (pos < 8u && bytes_read <= s->strmBuffSize &&
            s->strmBuffSize - bytes_read >= need)
    {
        const u8 *p = s->pStrmCurrPos;
        u32 word = ((u32)p[0] << 24) | ((u32)p[1] << 16) |
                   ((u32)p[2] << 8) | (u32)p[3];
        if (pos != 0u)
            word = (word << pos) | ((u32)p[4] >> (8u - pos));
        return word;
    }
    return h264bsdShowBits32(s);
}
static inline u32 r02bbFlushBits(strmData_t *s, u32 n)
{
    u32 next = s->strmBuffReadBits + n;
    /* Preserve the upstream unsigned addition and state transition. */
    if (next <= 8u * s->strmBuffSize)
    {
        s->strmBuffReadBits = next;
        s->bitPosInWord = next & 7u;
        s->pStrmCurrPos = s->pStrmBuffStart + (next >> 3);
        return 0u; /* HANTRO_OK */
    }
    return h264bsdFlushBits(s, n);
}
#define h264bsdShowBits32(s) r02bbShowBits32(s)
#define h264bsdFlushBits(s,n) r02bbFlushBits((s),(n))
#endif
"""


def prepare_candidate(upstream, output):
    prepare(upstream, output, "patched")
    header = output / "src/h264bsd_stream.h"
    data = header.read_bytes()
    anchor = b"u32 h264bsdIsByteAligned(strmData_t *);"
    if data.count(anchor) != 1:
        raise ValueError("R02BB header anchor mismatch")
    header.write_bytes(data.replace(anchor, anchor + b"\n" + INLINE))
    stream = output / "src/h264bsd_stream.c"
    data = stream.read_bytes()
    anchor = b'#include "h264bsd_util.h"'
    if data.count(anchor) != 1:
        raise ValueError("R02BB implementation anchor mismatch")
    stream.write_bytes(data.replace(anchor, b"#define R02BB_STREAM_IMPL 1\n" + anchor))
    print("PASS R02BB: verified candidate generated; only stream header and implementation guard changed")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("upstream", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    prepare_candidate(a.upstream.resolve(), a.output.resolve())


if __name__ == "__main__":
    main()
