#!/usr/bin/env python3
"""Generate isolated R02BB fast-path ablations from the verified upstream."""
import argparse
from pathlib import Path

from prepare_r02bb import prepare_candidate

MODES = ("baseline", "inline", "show-only", "flush-only")
SHOW = b"#define h264bsdShowBits32(s) r02bbShowBits32(s)\n"
FLUSH = b"#define h264bsdFlushBits(s,n) r02bbFlushBits((s),(n))\n"


def prepare_mode(upstream, output, mode):
    if mode not in MODES:
        raise ValueError("unknown R02BD mode")
    prepare_candidate(upstream, output)
    header = output / "src/h264bsd_stream.h"
    original = header.read_bytes()
    for mapping in (SHOW, FLUSH):
        if original.count(mapping) != 1:
            raise ValueError("R02BB mapping anchor mismatch")
    # All modes use the same verified tree. Only the selected mapping is
    # removed; the unused static inline definition is not called.
    if mode == "show-only":
        header.write_bytes(original.replace(FLUSH, b""))
    elif mode == "flush-only":
        header.write_bytes(original.replace(SHOW, b""))
    return [] if mode == "baseline" else ["-DR02BB_INLINE_BITS"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("upstream", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("mode", choices=MODES)
    a = p.parse_args()
    flags = prepare_mode(a.upstream.resolve(), a.output.resolve(), a.mode)
    print("R02BD mode:", a.mode, "flags:", " ".join(flags))


if __name__ == "__main__":
    main()
