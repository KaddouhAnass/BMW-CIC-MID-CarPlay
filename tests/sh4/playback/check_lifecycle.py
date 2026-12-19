"""Independent expected schedule and byte oracle, no linkage to playback code."""
import argparse
from pathlib import Path
import struct
from hashlib import sha256

W,H,FRAMES=800,480,30
YUV=W*H*3//2
PACKED=W*H*2
CAP=5*1024*1024
RECORD=struct.Struct("<12I")
TRAILER=struct.Struct("<30I")
U32MAX=2**32-1
# result, begins, writes, commits, aborts, cancellation checks, simulated ms, state
OK=(0,1,30,1,0,32,5,0)
LATE=(1,0,0,0,0,0,0,0)
BLOCKED=(-7,0,0,0,0,0,0,3)
FAULTS={
 4:LATE,6:(-3,0,0,0,0,1,0,0),8:(-3,1,7,0,1,9,2,0),9:LATE,
 11:(-3,1,30,0,1,32,5,0),13:(-4,1,0,0,0,1,1,0),
 15:(-5,1,12,0,1,13,3,0),17:(-6,1,30,1,1,32,6,0),
 25:(-7,1,3,0,1,4,2,3),
 26:BLOCKED,27:BLOCKED,28:BLOCKED,29:BLOCKED,
}

def read_exact(f,n,label):
    b=f.read(n)
    if len(b)!=n:raise ValueError(f"{label}: short read {len(b)}/{n}")
    return b

def exact(a,b,label):
    if a!=b:
        at=next((j for j,(x,y) in enumerate(zip(a,b)) if x!=y),min(len(a),len(b)))
        raise ValueError(f"{label}: mismatch at byte {at}")

def check(actual,yuv,packed,fixture,faults,ptr):
    front=b"\xa5"*PACKED;front_id=U32MAX
    counts=dict(attempts=0,presented=0,late=0,early=0,cancel=0,failed=0,blocked=0)
    total=maximum=0;yh,ph=sha256(),sha256()
    with actual.open("rb") as f,yuv.open("rb") as r,packed.open("rb") as rgb:
        for i in range(FRAMES):
            record=RECORD.unpack(read_exact(f,RECORD.size,"record"))
            result,b,w,c,a,k,ms,state=FAULTS.get(i,OK) if faults else OK
            py=read_exact(r,YUV,"reference YUV")
            prgb=read_exact(rgb,PACKED,"reference ARGB")
            if result==0:
                front=prgb;front_id=i;counts["presented"]+=1
            elif result==1:counts["late"]+=1
            elif b==w==c==a==k==0:counts["blocked"]+=1
            elif result==-3:counts["cancel"]+=1
            else:counts["failed"]+=1
            if result!=1 and not (result==-7 and b==w==c==a==k==0):
                counts["attempts"]+=1
            early=int(i in (2,22))
            counts["early"]+=early;total+=ms;maximum=max(maximum,ms)
            expected=(i,result&U32MAX,early,1+i//15,front_id,b,w,c,a,k,ms,state)
            if record!=expected:raise ValueError(f"frame {i}: metadata {record} != {expected}")
            exact(read_exact(f,YUV,"decoded YUV"),py,f"frame {i} YUV")
            exact(read_exact(f,PACKED,"visible front"),front,f"frame {i} front")
            yh.update(py);ph.update(front)
        trailing=TRAILER.unpack(read_exact(f,TRAILER.size,"trailer"))
        if f.read(1) or r.read(1) or rgb.read(1):raise ValueError("extra data")
    if faults:counts["blocked"]+=1 # rejected epoch-reset call
    expected=(0x31463252,2,faults,FRAMES,fixture.stat().st_size,counts["attempts"],
              counts["attempts"],counts["presented"],counts["late"],counts["early"],
              counts["cancel"],counts["failed"],counts["blocked"],0,2,total,maximum,1,17)
    if trailing[:19]!=expected:raise ValueError(f"trailer counts {trailing[:19]} != {expected}")
    peak,reserve,cap,live,blocks,allocs,fails,errors,p,s,blocked=trailing[19:]
    if not (2*PACKED+W*2*16+fixture.stat().st_size+64<=peak<=reserve<=cap==CAP and
            live==blocks==fails==errors==0 and allocs>0 and p==s==ptr and blocked==faults):
        raise ValueError(f"invalid heap/ABI/latch stats: {trailing[19:]}")
    print(f"PASS: lifecycle {'faults' if faults else 'normal'} {FRAMES} frames; YUV and visible front bytes exactly match independent references")
    print(f"OUTCOMES presented={counts['presented']} late={counts['late']} early_retries={counts['early']} cancelled={counts['cancel']} failed={counts['failed']} blocked_calls={counts['blocked']} epochs=2")
    print(f"SIM_CLOCK attempts={counts['attempts']} total_ms={total} max_ms={maximum} late_commits=1 max_commit_lateness_ms=17 (scripted costs, not target latency)")
    print(f"HEAP peak_requested_bytes={peak} reserved_extent_bytes={reserve} cap_bytes={cap} visible_surfaces_bytes={2*PACKED} scratch_bytes={W*2*16} live_after_shutdown={live}")
    print(f"YUV_SHA256={yh.hexdigest()} FRONT_SHA256={ph.hexdigest()}")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("output","yuv","packed","fixture"):p.add_argument(name,type=Path)
    p.add_argument("faults",type=int,choices=(0,1))
    p.add_argument("ptr",type=int,choices=(4,8))
    a=p.parse_args()
    try:check(a.output,a.yuv,a.packed,a.fixture,a.faults,a.ptr)
    except (OSError,ValueError) as e:raise SystemExit(f"FAIL: {e}")
if __name__=="__main__":main()
