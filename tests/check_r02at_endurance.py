#!/usr/bin/env python3
"""Stream exact frame/metadata comparisons; never retain the full capture."""
import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from check_r02as_decode import signed, verify_frames
from check_r02y_decode import checked, YUV, RGB, HEADER, N

SESSION=struct.Struct("<32I")
FINAL=struct.Struct("<24I")
ROUNDS,SLOTS,FIRST=4,17,100
BASE=65536+32+65536+64+32+800*2*16+16+1664*480+16+16+1728*480+16
CAP=5*1024*1024
SIZES=(1,7,257,4093,65536,3,1021)

class DigestReader:
    def __init__(self, stream):
        self.stream=stream
        self.digest=hashlib.sha256()
        self.bytes=0
    def read(self,n):
        b=self.stream.read(n)
        self.digest.update(b)
        self.bytes+=len(b)
        return b

def feed_count(epoch,n):
    count=0
    while n:
        n-=min(n,SIZES[(epoch+count)%len(SIZES)])
        count+=1
    return count

def check(args,stream):
    m=json.loads(args.manifest.read_text())
    root=args.manifest.parent
    paths={"old":root/"multislice","new":root/"motion","long":root/"long"}
    for k,p in paths.items():
        checked(hashlib.sha256(p.with_suffix(".h264").read_bytes()).hexdigest()==m[k]["fixture_sha256"],
                f"{k} fixture hash")
    checked(m["long_frames"]==180,"long fixture length")
    first=[]
    for p in paths.values():
        with p.with_suffix(".yuv").open("rb") as x:
            first.append(hashlib.sha256(x.read(YUV)).digest())
    checked(len(set(first))==3,"fixtures must have distinct first frames")
    log=DigestReader(stream)
    groups=[]
    totals=dict(frames=0,opens=0,closes=0,flushes=0,stale_rejections=0,
                injected_refusals=0,feed_calls=0,records=0,fully_retired=0)
    previous_allocs=5
    previous_reserved=BASE
    previous_peak=BASE
    profiles={}
    plateau=None
    for rnd in range(ROUNDS):
        rd=dict(round=rnd+1,frames=0,session_count=0,allocations=0,
                reserved_first=previous_reserved,reserved_last=0,peak_last=0)
        for slot in range(SLOTS):
            kind=9 if slot==16 else 8 if slot%2 else slot//2
            epoch=FIRST+rnd*SLOTS+slot
            ordinal=rnd*SLOTS+slot+1
            key="long" if kind==9 else "new" if kind==8 else "old"
            count=180 if kind==9 else 30 if kind>=7 else 8
            p=paths[key]
            result=verify_frames(log,p.with_suffix(".yuv"),p.with_suffix(".argb"),
                                 count,epoch,180 if key=="long" else 30)
            data=SESSION.unpack(log.read(SESSION.size))
            magic,ver,r,s,e,k,frames,records,calls,rejects,stale,feeds,stop,end,flush,op,cl,live,blocks,allocs,res,peak,fail,fault,retries,opens,closes,ptr,cap,lastgen,limit,wire_len=data
            checked((magic,ver,r,s,e,k,frames)==(0x54413032,1,rnd,slot,epoch,kind,count),
                    "session sequence/frame count mismatch")
            want_records=m[key]["records"] if kind>=7 else m["partial_records"] if kind==6 else m["prefix_records"]
            n=m[key]["wire_bytes"] if kind>=7 else m["partial_slice"] if kind==6 else m["boundary"]+(2 if kind==1 else 5 if kind==2 else 0)
            expected_end=-4 if kind in (1,2) else -1 if kind in (3,4,5) else 0
            expected_stale=(4 if ordinal>1 else 0)+(4 if ordinal>2 else 0)
            checked((records,calls,rejects,stale,feeds,signed(stop),signed(end),flush,op,cl,opens,closes,lastgen,limit,wire_len)==
                    (want_records,want_records,int(kind==5),expected_stale,feed_count(epoch,n),
                     -4 if kind==2 else 0,expected_end,int(kind>=7),1,1,ordinal,ordinal,
                     epoch*1000+count,180 if kind==9 else 30,n),"session policy/count mismatch")
            checked(live==BASE and blocks==5 and allocs>previous_allocs and
                    BASE<peak<=res<=cap==CAP and peak>=previous_peak and res>=previous_reserved and
                    fail==fault==0 and ptr==args.pointer_size and 0<retries<=records*4,
                    "arena/accounting mismatch")
            alloc_delta=allocs-previous_allocs
            fingerprint=(result["yuv_sha256"],result["argb_sha256"],alloc_delta)
            if kind in profiles:
                checked(profiles[kind]==fingerprint,"repeated profile changed frames or allocation count")
            else:
                profiles[kind]=fingerprint
            if plateau is not None:
                checked((res,peak)==plateau,"arena grew after the first round")
            previous_allocs,previous_reserved,previous_peak=allocs,res,peak
            for key,value in (("frames",frames),("opens",op),("closes",cl),("flushes",flush),
                              ("stale_rejections",stale),("injected_refusals",rejects),
                              ("feed_calls",feeds),("records",records),("fully_retired",result["fully_retired"])):
                totals[key]+=value
            rd["frames"]+=frames;rd["session_count"]+=1;rd["allocations"]+=alloc_delta
            rd["reserved_last"]=res;rd["peak_last"]=peak
        if plateau is None: plateau=(previous_reserved,previous_peak)
        checked(rd["frames"]==506 and rd["session_count"]==SLOTS,"round length mismatch")
        groups.append(rd)
    t=FINAL.unpack(log.read(FINAL.size))
    expected=(0x46413032,1,ROUNDS,SLOTS,totals["frames"],totals["opens"],totals["closes"],
              totals["flushes"],totals["injected_refusals"],totals["stale_rejections"],totals["feed_calls"],
              BASE,5,previous_allocs,0,0,0,0,CAP,previous_reserved,previous_peak,*plateau,args.pointer_size)
    checked(t==expected,"final cleanup summary mismatch")
    checked(log.read(1)==b"","unexpected trailing data")
    checked(log.bytes==totals["frames"]*(YUV+RGB+HEADER.size)+ROUNDS*SLOTS*SESSION.size+FINAL.size,
            "capture size mismatch")
    checked(totals["frames"]==2024 and totals["opens"]==totals["closes"]==68 and
            totals["fully_retired"]==2024 and totals["flushes"]==40 and totals["stale_rejections"]==532,
            "endurance totals mismatch")
    return dict(**totals,rounds=groups,round_count=ROUNDS,session_count=ROUNDS*SLOTS,
                longest_session_frames=180,pixels_compared=totals["frames"]*N,
                persistent_arena_bytes=BASE,arena_capacity=CAP,arena_peak_live=previous_peak,
                arena_reserved=previous_reserved,reservation_growth_after_warmup=0,
                peak_growth_after_warmup=0,arena_allocations=previous_allocs,
                live_bytes_after_cleanup=0,arena_failures=0,arena_faults=0,
                full_capture_sha256=log.digest.hexdigest(),capture_bytes=log.bytes,
                fixture_sha256={k:m[k]["fixture_sha256"] for k in paths},
                per_profile_allocations={str(k):v[2] for k,v in profiles.items()},
                pointer_size=args.pointer_size,actual_target_runtime_tested=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    p.add_argument("pointer_size",type=int,choices=(4,8))
    p.add_argument("report",type=Path)
    a=p.parse_args()
    try:
        report=check(a,sys.stdin.buffer)
        a.report.write_text(json.dumps(report,sort_keys=True)+"\n")
        print("R02AT_RESULT "+json.dumps(report,sort_keys=True))
    except (OSError,ValueError,struct.error,KeyError,TypeError) as exc:
        p.exit(1,f"FAIL: {exc}\n")
if __name__=="__main__":
    main()
