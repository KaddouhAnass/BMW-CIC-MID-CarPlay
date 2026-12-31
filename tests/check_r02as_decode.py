#!/usr/bin/env python3
"""Verify two sessions' frames against different FFmpeg/scalar oracles."""
import argparse
import hashlib
import json
import struct
from pathlib import Path
from check_r02y_decode import checked, YUV, RGB, HEADER, N

SUMMARY=struct.Struct("<32I")
CASES=("boundary_abort","partial_header_abort","partial_payload_finish",
       "invalid_length","invalid_nal","consumer_refusal","partial_picture_abort","clean_finish")
def signed(x):
    return x if x<2**31 else x-2**32

def verify_frames(log, yuv, rgb, count, epoch, fixture_frames=30):
    checked(yuv.stat().st_size==fixture_frames*YUV and rgb.stat().st_size==fixture_frames*RGB,"bad oracle size")
    yh,rh=hashlib.sha256(),hashlib.sha256()
    publications=stops=late_count=0
    with yuv.open("rb") as yref,rgb.open("rb") as rref:
        for i in range(count):
            early=int(i%5==2);late=int(i%5==3);pub=1-early
            generation=epoch*1000+i+1
            y,r=log.read(YUV),log.read(RGB)
            checked(y==yref.read(YUV),f"epoch {epoch} frame {i}: wrong/stale YUV")
            checked(r==rref.read(RGB),f"epoch {epoch} frame {i}: wrong/stale candidate")
            checked(HEADER.unpack(log.read(HEADER.size))==
                    (i,pub,early,late,1,pub,pub,1,1,10,generation,generation+99),
                    f"epoch {epoch} frame {i}: wrong retirement or generation")
            yh.update(y);rh.update(r);publications+=pub;stops+=early;late_count+=late
    return dict(frames=count,yuv_sha256=yh.hexdigest(),argb_sha256=rh.hexdigest(),
                simulated_published=publications,priority_prepublication_stops=stops,
                priority_late=late_count,fully_retired=count)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("actual","old_yuv","old_rgb","old_fixture","new_yuv","new_rgb","new_fixture","manifest"):
        p.add_argument(name,type=Path)
    p.add_argument("case",type=int,choices=range(len(CASES)))
    p.add_argument("pointer_size",type=int,choices=(4,8))
    a=p.parse_args()
    try:
        m=json.loads(a.manifest.read_text())
        for k,fixture in (("old",a.old_fixture),("new",a.new_fixture)):
            checked(hashlib.sha256(fixture.read_bytes()).hexdigest()==m[k]["fixture_sha256"],"fixture digest mismatch")
        old_count=30 if a.case==7 else 8
        checked(a.actual.stat().st_size==(old_count+30)*(YUV+RGB+HEADER.size)+SUMMARY.size,
                "wrong capture length: extra, missing or stale frame")
        with a.old_yuv.open("rb") as f, a.new_yuv.open("rb") as g:
            checked(f.read(YUV)!=g.read(YUV),"restart oracle not visually independent")
        with a.actual.open("rb") as log:
            old=verify_frames(log,a.old_yuv,a.old_rgb,old_count,10)
            new=verify_frames(log,a.new_yuv,a.new_rgb,30,11)
            t=SUMMARY.unpack(log.read(SUMMARY.size))
        magic,version,case,old_frames,new_frames,opens,closes,flushes,old_rc,old_end,old_records,new_records,old_calls,new_calls,rejects,stale,base,base_blocks,ol,ob,nl,nb,live,blocks,failures,faults,cap,peak,reserved,ptr,new_retries,old_retries=t
        checked((magic,version,case,old_frames,new_frames,opens,closes,flushes)==
                (0x53413230,1,a.case,old_count,30,2,2,2 if a.case==7 else 1),"session lifecycle mismatch")
        checked(signed(old_rc)==(-4 if a.case==2 else 0),"wrong stop result")
        expected_end=-4 if a.case in (1,2) else -1 if a.case in (3,4,5) else 0
        checked(signed(old_end)==expected_end,"unexpected framing termination result")
        want_records=m["old"]["records"] if a.case==7 else m["partial_records"] if a.case==6 else m["prefix_records"]
        checked((old_records,old_calls,new_records,new_calls)==(want_records,want_records,m["new"]["records"],m["new"]["records"]),"record/decoder counts mismatch")
        checked(rejects==int(a.case==5) and stale==4,"rejection/stale probes mismatch")
        checked(base==65536+32+65536+64+32+800*2*16+16+1664*480+16+16+1728*480+16,
                "persistent baseline incorrect")
        checked(base_blocks==ob==nb==5 and base==ol==nl,"decoder allocations not released between sessions")
        checked(live==blocks==failures==faults==0 and ptr==a.pointer_size and cap==5*1024*1024 and base<peak<=reserved<=cap,"arena lifetime error")
        checked(0<new_retries<=new_records*4 and 0<old_retries<=old_records*4,"unexpected decode retry counts")
        report=dict(case=CASES[a.case],old=old,new=new,frames=old_count+30,
            pixels_compared=(old_count+30)*N,opens=opens,closes=closes,flushes=flushes,
            old_stop_result=signed(old_rc),old_framing_end=signed(old_end),old_records=old_records,
            new_records=new_records,stale_rejections=stale,consumer_refusals=rejects,
            persistent_arena_bytes=base,live_bytes_after_old=ol,live_bytes_after_new=nl,
            live_bytes_after_cleanup=live,arena_failures=failures,arena_faults=faults,
            arena_peak_live=peak,arena_reserved=reserved,arena_capacity=cap,
            pointer_size=ptr,old_fixture_sha256=m["old"]["fixture_sha256"],
            new_fixture_sha256=m["new"]["fixture_sha256"],actual_target_runtime_tested=False)
        print("R02AS_RESULT "+json.dumps(report,sort_keys=True))
    except (OSError,ValueError,struct.error,KeyError,TypeError) as exc:
        p.exit(1,f"FAIL: {exc}\n")
if __name__=="__main__":
    main()
