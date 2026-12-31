#!/usr/bin/env python3
"""Streamed independent scheduler and byte-level fixture oracle; no hardware."""
import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from check_r02au_scheduler import (Model, OK, WAIT, REPLACED, DROPPED, STALE,
    INIT, BEGIN, TICK, OBSERVE, CLAIM, DONE, OFFER, TAKE, RETIRE, END, CLOSE,
    AGE, PRIORITY, REPLACE, IDLE, require)
from check_r02y_decode import YUV, RGB, HEADER, N
from r02ar_fixture import make
from r02as_fixtures import scan

EVENT, FRAME, PRESENT, SESSION, FINAL = 0x45564132, 0x46564132, 0x50564132, 0x53564132, 0x5a564132
BASE=2361056
CAP=5*1024*1024

def verify(manifest, case, ptr, fp):
    m=Model()
    manifest_data=json.loads(manifest.read_text())
    fixtures={10:"multislice",11:"motion"}
    limits={10:manifest_data["prefix_records"] if case==3 else manifest_data["old"]["records"],
            11:manifest_data["new"]["records"]}
    fragment_counts={}
    for ep,name in fixtures.items():
        key="old" if ep==10 else "new"
        fixture=(manifest.parent/(name+".h264")).read_bytes()
        wire,meta=make(fixture)
        require(meta==manifest_data[key],"fixture manifest mismatch")
        records=scan(wire)[:limits[ep]]
        require(len(records)==limits[ep],"record count")
        fragment_counts[ep]=sum(2+(end-start-4+4092)//4093 for start,end,_ in records)+2*int(case==3 and ep==10)
        for suffix,size in (("yuv",YUV),("argb",RGB)):
            require((manifest.parent/(name+"."+suffix)).stat().st_size==30*size,"oracle length")
    digest=hashlib.sha256()
    total_bytes=events=stale=0
    def read(n):
        nonlocal total_bytes
        data=fp.read(n)
        require(len(data)==n,f"truncated capture at byte {total_bytes}, event {events}, epoch {m.epoch}")
        digest.update(data);total_bytes+=n
        return data
    def words(n):
        return struct.unpack("<"+"I"*n,read(n*4))
    def expected(ep,id,suffix,size):
        with (manifest.parent/(fixtures[ep]+"."+suffix)).open("rb") as ref:
            ref.seek((id-1)*size)
            return ref.read(size)
    reports=[]
    owned=record=real=0
    frame_due=present_due=None
    appeared=False
    q=None
    while True:
        magic,=words(1)
        if magic==EVENT:
            require(frame_due is None and present_due is None,"missing payload before scheduler call")
            v=words(28)
            op,ep,now,a,b,c,encoded=v[:7]
            if op==BEGIN:
                require(m.phase==IDLE and ep==10+len(reports),"unexpected epoch")
                q=dict(epoch=ep,decoded=0,claims=0,done=0,copies=0,discards=0,selected=[],
                      retired=0,delayed=0,waits=0,flushes=0,partial=0,replacements=0,
                      priority_drops=0,age_drops=0,model_published=0,model_skips=0,model_late=0,max_age_ms=0)
                owned=record=real=0
            want=m.apply(op,ep,now,a,b,c);events+=1
            require(encoded==want+16 and list(v[7:])==m.vector(),f"event {events} op {op}: policy mismatch")
            if want<0:
                require(want==STALE and op==CLAIM and ep==10 and m.epoch==11,"unexpected rejection")
                stale+=1
                continue
            if m.discarded[0]:
                require(q is not None and owned==m.discarded[0],"wrong waiting payload discarded")
                owned=record=0;q["discards"]+=1
                for reason,key in ((AGE,"age_drops"),(PRIORITY,"priority_drops"),(REPLACE,"replacements")):
                    q[key]+=int(m.discard_reason==reason)
            if op==CLAIM:
                if want==OK: q["claims"]+=1
                elif want==WAIT: q["waits"]+=1
            if op==DONE and want==OK:
                q["done"]+=1
                if a<=limits[ep]:
                    require(b==1 and a==real+1,"lost or reordered real record")
                    real+=1
                else:
                    require(a==limits[ep]+1,"extra terminal credit")
                    if b: q["flushes"]+=1
                    else: q["partial"]+=1
            if op==OFFER:
                require(want in (OK,REPLACED,DROPPED) and b==q["decoded"]+1 and a==m.decoding,
                        "unexpected decoder output")
                frame_due=(ep,b,a,now,want)
                if want==DROPPED:
                    q["priority_drops"]+=int(m.input_drop==PRIORITY)
                    q["age_drops"]+=int(m.input_drop==AGE)
                else:
                    require(not owned,"accepted overwrite without eviction")
            if op==TAKE:
                require(want==OK and owned==m.active[0] and not appeared,"wrong owned candidate")
                present_due=(ep,owned,record,real,now)
                q["max_age_ms"]=max(q["max_age_ms"],now-m.active[1])
            if op==RETIRE:
                require(want==OK and b==1 and a==owned and appeared,"unconfirmed payload retirement")
                owned=record=0;appeared=False;q["retired"]+=1
            if op not in (OFFER,TAKE) and q is not None:
                require(owned==(m.pending[0] or m.active[0]),"payload ownership mismatch")
        elif magic==FRAME:
            v=words(6)
            ep,id,rec,now,rc,slot=v
            require(tuple(v[:5])==frame_due,"output identity mismatch")
            require(read(YUV)==expected(ep,id,"yuv",YUV),f"epoch {ep} decoded frame {id} YUV mismatch")
            q["decoded"]+=1
            if rc in (OK,REPLACED):
                owned=id;record=rec;q["copies"]+=1
            require(slot==owned==m.pending[0],"slot does not match accepted frame")
            frame_due=None
        elif magic==PRESENT:
            v=words(5)
            require(v==present_due,"presentation payload provenance")
            ep,id,rec,done,now=v
            require(read(YUV)==expected(ep,id,"yuv",YUV),f"epoch {ep} delayed YUV frame {id} mismatch")
            require(read(RGB)==expected(ep,id,"argb",RGB),f"epoch {ep} candidate pixels {id} mismatch")
            early=int((id-1)%5==2);late=int((id-1)%5==3);pub=1-early
            gen=ep*1000+id
            require(HEADER.unpack(read(HEADER.size))==(id-1,pub,early,late,1,pub,pub,1,1,10,gen,gen+99),
                    "guarded transaction mismatch")
            q["selected"].append(id);q["delayed"]+=int(done>rec)
            q["model_published"]+=pub;q["model_skips"]+=early;q["model_late"]+=late
            present_due=None;appeared=True
        elif magic==SESSION:
            v=words(31)
            version,profile,ep,frames,records,calls,claims,done,copies,discards,presented,retired,delayed,waits,flushes,partial,end,base,bb,live,blocks,peak,reserved,failures,faults,pointer,pubs,skips,restores,late,feeds=v
            aborted=int(case==3 and ep==10)
            require(q is not None and ep==q["epoch"]==10+len(reports) and version==1 and profile==case,"session identity")
            require(frames==q["decoded"]==(8 if aborted else 30),"frame count")
            require(records==calls==real==limits[ep] and claims==done==q["claims"]==q["done"]==real+1,"record conservation")
            require((copies,discards,presented,retired,delayed,waits,flushes,partial)==
                (q["copies"],q["discards"],len(q["selected"]),q["retired"],q["delayed"],q["waits"],q["flushes"],q["partial"]),
                "payload counter mismatch")
            require(copies==discards+retired and presented==retired and 0<presented<=frames,"payload retirement")
            require((flushes,partial,end)==(1-aborted,aborted,0xfffffffc if aborted else 0),"termination policy")
            require((base,bb,live,blocks)==(BASE,6,BASE,6) and BASE<peak<=reserved<=CAP and failures==faults==0 and pointer==ptr,"arena accounting")
            require((pubs,skips,restores,late)==(q["model_published"],q["model_skips"],q["model_published"],q["model_late"]),"presentation accounting")
            require(feeds==fragment_counts[ep] and m.phase==IDLE and not owned and not appeared and frame_due is None and present_due is None,"incomplete session")
            require(q["selected"]==sorted(set(q["selected"])) and q["max_age_ms"]<=100,"candidate order/age")
            if case==0: require(presented==frames and not discards and not delayed,"immediate path")
            if case in (1,3):
                require(q["replacements"]>0,"waiting replacement not exercised")
                if ep==10: require(delayed>0,"multislice cross-record hold not exercised")
            if case==2: require(waits>0 and q["priority_drops"]>0 and q["age_drops"]>0,"priority/age profile incomplete")
            q.update(real_records=real,fragments=feeds,arena_peak_live=peak,arena_reserved=reserved)
            reports.append(q);q=None
        elif magic==FINAL:
            v=words(17)
            version,profile,opens,closes,live,blocks,failures,faults,capacity,peak,reserved,allocations,pointer,base,bb,yuv,guard=v
            require((version,profile,opens,closes,live,blocks,failures,faults,capacity,pointer,base,bb,yuv,guard)==
                    (1,case,2,2,0,0,0,0,CAP,ptr,BASE,6,YUV,16),"final arena/accounting")
            require(len(reports)==2 and stale==1 and q is None and peak==reports[-1]["arena_peak_live"] and reserved==reports[-1]["arena_reserved"] and allocations>6,"final trace closure")
            require(fp.read(1)==b"","trailing capture")
            return dict(case=case,pointer_size=ptr,frames=sum(x["decoded"] for x in reports),
                presented=sum(x["retired"] for x in reports),candidate_pixels=sum(x["retired"] for x in reports)*N,
                events=events,trace_sha256=digest.hexdigest(),capture_bytes=total_bytes,sessions=reports,
                arena_capacity=CAP,arena_peak_live=peak,arena_reserved=reserved,arena_allocations=allocations,
                persistent_arena_bytes=BASE,live_bytes_after_cleanup=live,arena_failures=failures,arena_faults=faults,
                actual_target_runtime_tested=False)
        else:
            raise ValueError(f"unknown marker {magic:x} at byte {total_bytes}")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    p.add_argument("case",type=int,choices=range(4))
    p.add_argument("pointer_size",type=int,choices=(4,8))
    p.add_argument("report",type=Path)
    a=p.parse_args()
    try:
        result=verify(a.manifest,a.case,a.pointer_size,sys.stdin.buffer)
        a.report.write_text(json.dumps(result,sort_keys=True)+"\n")
        print("R02AV_RESULT "+json.dumps(result,sort_keys=True))
    except (OSError,ValueError,struct.error,TypeError,KeyError,IndexError) as exc:
        p.exit(1,f"FAIL: {exc}\n")
if __name__=="__main__":
    main()
