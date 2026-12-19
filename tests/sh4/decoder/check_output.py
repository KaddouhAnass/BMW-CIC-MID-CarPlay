"""Require byte-for-byte parity of every frame, not merely matching checksums."""
import argparse
import hashlib
from pathlib import Path
import struct

W, H, FRAMES = 800, 480, 30
YUV = W * H * 3 // 2
PACKED = W * H * 2
TRAILER = struct.Struct("<16I")
MODES = ("reference", "fast", "band16")


def exact(a, b, label):
    if a != b:
        mismatch = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a),len(b)))
        raise ValueError(f"{label}: byte mismatch at {mismatch}, lengths {len(a)}/{len(b)}")


def check(output, yuv, packed, input_size, mode, ptrsize, capacity):
    yh, ph = hashlib.sha256(), hashlib.sha256()
    with output.open("rb") as actual, yuv.open("rb") as ref_y, packed.open("rb") as ref_p:
        for i in range(FRAMES):
            frame_y, frame_p = ref_y.read(YUV), ref_p.read(PACKED)
            if len(frame_y) != YUV or len(frame_p) != PACKED:
                raise ValueError(f"Short reference frame {i}")
            exact(actual.read(YUV), frame_y, f"frame {i} YUV")
            exact(actual.read(PACKED), frame_p, f"frame {i} ARGB1555")
            yh.update(frame_y)
            ph.update(frame_p)
        if ref_y.read(1) or ref_p.read(1):
            raise ValueError("Unexpected extra reference bytes")
        metadata = actual.read(TRAILER.size)
        if len(metadata) != TRAILER.size or actual.read(1):
            raise ValueError("Missing trailer or trailing bytes")
    magic, version, m, count, n, scratch, peak, reserve, cap, live, blocks, allocs, fails, faults, ptr, size = TRAILER.unpack(metadata)
    expected_scratch = W*2*16 if mode == 2 else PACKED
    if (magic,version,m,count,n,scratch,ptr,size)!=(0x31453252,1,mode,FRAMES,input_size,expected_scratch,ptrsize,ptrsize):
        raise ValueError("Incorrect metadata: " + repr(TRAILER.unpack(metadata)))
    if not (scratch+n+64 <= peak <= reserve <= cap == capacity and allocs>0 and live==blocks==fails==faults==0):
        raise ValueError("Invalid arena statistics: " + repr(TRAILER.unpack(metadata)))
    print(f"PASS: {MODES[mode]} {FRAMES} frames, {FRAMES*YUV} YUV bytes and {FRAMES*PACKED} packed bytes exactly match references")
    print(f"YUV_SHA256={yh.hexdigest()} ARGB1555_SHA256={ph.hexdigest()}")
    print(f"ARENA mode={MODES[mode]} scratch_bytes={scratch} peak_requested_bytes={peak} reserved_extent_bytes={reserve} capacity_bytes={cap} allocation_calls={allocs} live_after_shutdown={live} faults={faults}")
    return peak


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("yuv", type=Path)
    p.add_argument("packed", type=Path)
    p.add_argument("fixture", type=Path)
    p.add_argument("mode", type=int, choices=range(3))
    p.add_argument("pointer_bytes", type=int, choices=(4,8))
    p.add_argument("capacity", type=int, choices=(3*1024*1024,4*1024*1024,32*1024*1024))
    a = p.parse_args()
    try:
        check(a.output,a.yuv,a.packed,a.fixture.stat().st_size,a.mode,a.pointer_bytes,a.capacity)
    except (OSError,ValueError) as e:
        raise SystemExit(f"FAIL: {e}")

if __name__ == "__main__":
    main()
