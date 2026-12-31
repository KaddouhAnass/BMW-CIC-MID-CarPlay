#!/usr/bin/env python3
"""Independent byte oracle for trusted fixture and synthetic transaction log."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

W,H,N=800,480,800*480
YUV=N*3//2
RGB=N*2
FRAMES=30
HEADER=struct.Struct("<12I")
TRAILER=struct.Struct("<22I")

def checked(cond, reason):
    if not cond:
        raise ValueError(reason)

def run(actual, reference_yuv, reference_rgb, fixture, priority, pointer_size, extra_bytes=0):
    checked(reference_yuv.stat().st_size==FRAMES*YUV,"wrong YUV reference size")
    checked(reference_rgb.stat().st_size==FRAMES*RGB,"wrong ARGB reference size")
    checked(actual.stat().st_size==FRAMES*(HEADER.size+YUV+RGB)+TRAILER.size+extra_bytes,"wrong capture size")
    visible=skips=priority_seen=0
    yhash=hashlib.sha256()
    rgbhash=hashlib.sha256()
    with actual.open("rb") as log,reference_yuv.open("rb") as yr,reference_rgb.open("rb") as rr:
        for i in range(FRAMES):
            early=int(priority and i%5==2)
            late=int(priority and i%5==3)
            pub=1-early
            want=(i,pub,early,late,1,pub,pub,1,1,10,i+1,i+100)
            y=log.read(YUV);r=log.read(RGB)
            checked(HEADER.unpack(log.read(HEADER.size))==want,f"frame {i}: bad transaction record")
            checked(y==yr.read(YUV),f"frame {i}: decoded YUV differs from FFmpeg")
            checked(r==rr.read(RGB),f"frame {i}: candidate ARGB1555 differs from scalar oracle")
            yhash.update(y);rgbhash.update(r)
            visible+=pub;skips+=early;priority_seen+=late
        t=TRAILER.unpack(log.read(TRAILER.size))
        checked(t[:8]==(0x59323052,1,priority,FRAMES,visible,skips,visible,priority_seen),"bad summary")
        cap,peak,reserved,live,blocks,allocations,failures,faults,ptr,sz,front,stage,scratch,fixture_bytes=t[8:]
        checked(cap==5*1024*1024 and 0<peak<=reserved<=cap,"arena capacity exceeded")
        checked(live==blocks==failures==faults==0 and allocations>0,"arena lifetime failure")
        checked((ptr,sz)==(pointer_size,pointer_size),"unexpected architecture width")
        checked((front,stage,scratch)==(16+1664*H+16,16+1728*H+16,W*2*16),"unexpected storage")
        checked(fixture_bytes==fixture.stat().st_size,"compressed input length mismatch")
    return dict(frames=FRAMES,mode=priority,fixture_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),
                decoded_yuv_sha256=yhash.hexdigest(),candidate_argb1555_sha256=rgbhash.hexdigest(),
                pixels_compared=FRAMES*N,simulated_published=visible,priority_prepublication_stops=skips,
                priority_during_candidate_confirmation=priority_seen,simulated_restored=visible,
                fully_retired=FRAMES,arena_capacity=cap,arena_peak_live=peak,arena_reserved=reserved,
                arena_allocations=allocations,arena_failures=failures,arena_faults=faults,
                live_bytes_after=live,front_bytes=front,stage_bytes=stage,scratch_bytes=scratch,
                pointer_size=ptr,actual_target_runtime_tested=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("actual","reference_yuv","reference_rgb","fixture"):
        p.add_argument(name,type=Path)
    p.add_argument("priority",type=int,choices=(0,1))
    p.add_argument("pointer_size",type=int,choices=(4,8))
    a=p.parse_args()
    try:
        print(json.dumps(run(a.actual,a.reference_yuv,a.reference_rgb,a.fixture,a.priority,a.pointer_size),sort_keys=True))
    except (OSError,ValueError,struct.error) as exc:
        p.exit(1,f"FAIL: {exc}\n")
if __name__=="__main__":
    main()
