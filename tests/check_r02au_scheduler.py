#!/usr/bin/env python3
"""Independent executable specification and workload accounting for R02AU.
No frame bytes, real time, thread, native hardware or transport are simulated.
The C trace includes every accepted/rejected operation and complete state."""
import argparse
import hashlib
import json
from dataclasses import dataclass, asdict
from pathlib import Path

IDLE,ACTIVE,DRAINING,BLOCKED=range(4)
OK,WAIT,REPLACED,DROPPED=range(4)
INVALID,STALE,STATE,CLOCK,UNCERTAIN,GAP=range(-1,-7,-1)
KEEP,AGE,PRIORITY,EVIDENCE,STOP,REPLACE,ENDDROP,BLOCKDROP=range(8)
INIT,BEGIN,TICK,OBSERVE,CLAIM,DONE,OFFER,TAKE,RETIRE,END,CLOSE=range(11)

@dataclass
class Model:
    phase:int=IDLE
    epoch:int=0
    now:int=0
    max_age:int=0
    evidence_age:int=0
    last_record:int=0
    decoding:int=0
    last_frame:int=0
    last_capture:int=0
    observation:int=0
    observed_ms:int=0
    priority:int=0
    stop:int=0
    pending:tuple=(0,0)
    active:tuple=(0,0)
    discarded:tuple=(0,0)
    discard_reason:int=KEEP
    input_drop:int=KEEP

    def vector(self):
        d=asdict(self)
        row=[]
        for v in d.values():
            row.extend(v if isinstance(v,tuple) else (v,))
        return row

    def reset_notices(self):
        self.discarded=(0,0)
        self.discard_reason=self.input_drop=KEEP

    def suppression(self):
        if self.phase==DRAINING: return ENDDROP
        if not self.observation or self.now>self.observed_ms+self.evidence_age: return EVIDENCE
        if self.priority: return PRIORITY
        if self.stop: return STOP
        return KEEP

    def cancel_waiting(self,reason):
        if self.pending[0]:
            self.discarded,self.discard_reason=self.pending,reason
            self.pending=(0,0)

    def reconcile(self):
        # An active transaction is never dropped: hold it until matching proof.
        if self.active[0] and (self.suppression()!=KEEP or self.now>self.active[1]+self.max_age):
            self.stop=1
        if self.pending[0]:
            why=self.suppression()
            if why==KEEP and self.now>self.pending[1]+self.max_age: why=AGE
            if why: self.cancel_waiting(why)

    def uncertainty(self,code):
        self.phase=BLOCKED
        self.cancel_waiting(BLOCKDROP)
        self.stop=int(bool(self.active[0]))
        return code

    def apply(self,op,ep,now,a,b,c):
        if op==INIT:
            if not a or not b: return INVALID
            self.__dict__.update(Model(max_age=a,evidence_age=b).__dict__)
            return OK
        if not self.max_age or not ep: return INVALID
        if op==BEGIN:
            if ep<=self.epoch: return STALE
            if self.phase==BLOCKED: return UNCERTAIN
            if self.phase!=IDLE: return STATE
            if now<self.now:
                self.reset_notices()
                return self.uncertainty(CLOCK)
            self.__dict__.update(Model(phase=ACTIVE,epoch=ep,now=now,
                max_age=self.max_age,evidence_age=self.evidence_age).__dict__)
            return OK
        if ep!=self.epoch: return STALE
        if self.phase==BLOCKED: return UNCERTAIN
        if self.phase==IDLE: return STATE

        # Validate operation identity before accepting its clock sample.
        if op==OBSERVE:
            if not a or b not in (0,1): return INVALID
            if a<=self.observation: return STALE
        elif op==CLAIM:
            if not a: return INVALID
            if self.phase!=ACTIVE: return STATE
            if a<=self.last_record: return STALE
            if a!=self.last_record+1: return GAP
        elif op==DONE:
            if not a or b not in (0,1): return INVALID
            if a!=self.decoding: return STALE
        elif op==OFFER:
            if not a or not b or c>now: return INVALID
            if a!=self.decoding or b<=self.last_frame or c<self.last_capture: return STALE
        elif op==RETIRE:
            if not a or b not in (0,1): return INVALID
            if a!=self.active[0]: return STALE
        elif op in (TAKE,END):
            if self.phase!=ACTIVE: return STATE
        elif op==CLOSE:
            if a not in (0,1): return INVALID
            if self.phase!=DRAINING: return STATE
        elif op!=TICK:
            raise ValueError("unknown operation")

        self.reset_notices()
        if now<self.now: return self.uncertainty(CLOCK)
        self.now=now
        # The old observation must still be valid up to this boundary.
        self.reconcile()
        if op==TICK: return OK
        if op==OBSERVE:
            self.observation,self.observed_ms,self.priority=a,now,b
            self.reconcile()
        elif op==CLAIM:
            if self.decoding or self.suppression(): return WAIT
            self.last_record=self.decoding=a
        elif op==DONE:
            self.decoding=0
            if not b:
                self.phase=DRAINING
                self.reconcile()
        elif op==OFFER:
            self.last_frame,self.last_capture=b,c
            why=self.suppression()
            if not why and now>c+self.max_age: why=AGE
            if why:
                self.input_drop=why
                return DROPPED
            replaced=bool(self.pending[0])
            if replaced: self.cancel_waiting(REPLACE)
            self.pending=(b,c)
            return REPLACED if replaced else OK
        elif op==TAKE:
            if self.suppression() or self.active[0] or not self.pending[0]: return WAIT
            self.active,self.pending=self.pending,(0,0)
        elif op==RETIRE:
            if not b: return self.uncertainty(UNCERTAIN)
            self.active=(0,0)
            self.stop=0
        elif op==END:
            self.phase=DRAINING
            self.reconcile()
        elif op==CLOSE:
            if not a: return self.uncertainty(UNCERTAIN)
            if self.active[0] or self.decoding: return WAIT
            self.phase=IDLE
        return OK

def require(ok,msg):
    if not ok: raise ValueError(msg)

def metrics():
    return dict(events=0,claims=0,decode_completions=0,source_waits=0,
        decoder_busy_waits=0,offers=0,input_dropped=0,waiting_evicted=0,
        replaced=0,present_started=0,retired=0,retired_with_stop=0,
        maximum_start_age_ms=0,peak_pending=0,peak_active=0,peak_decode_credit=0,
        close_confirmed=0,priority_drops=0,evidence_drops=0,age_drops=0,
        stop_drops=0,end_drops=0)

def verify(path):
    m=Model();counts={};total=0;footer=None;previous_scenario=0
    digest=hashlib.sha256()
    with path.open("rb") as fp:
        for line in fp:
            digest.update(line)
            v=list(map(int,line.strip().split(b",")))
            if v[0]==999: raise ValueError(f"C assertion failure: {v}")
            if v[0]==998:
                require(len(v)==4 and footer is None,"invalid footer")
                footer=v
                continue
            require(footer is None and len(v)==29,"malformed trace")
            scenario,op,ep,now,a,b,c,encoded=v[:8]
            if scenario!=previous_scenario:
                require(scenario>previous_scenario and op==INIT,"scenario sequence")
                previous_scenario=scenario
            q=counts.setdefault(scenario,metrics())
            before_stop=m.stop
            before_decoding=m.decoding
            want=m.apply(op,ep,now,a,b,c)
            require(encoded==want+16 and v[8:]==m.vector(),
                f"event {total+1} scenario {scenario}, operation {op}: expected {want} {m.vector()}, got {encoded-16} {v[8:]}")
            total+=1;q["events"]+=1
            if scenario<10: continue
            if op==CLAIM:
                if want==OK:q["claims"]+=1
                if want==WAIT:
                    q["source_waits"]+=1
                    if before_decoding:q["decoder_busy_waits"]+=1
            if op==DONE and want==OK:q["decode_completions"]+=1
            if op==OFFER:
                q["offers"]+=1
                if want==DROPPED:q["input_dropped"]+=1
                if want==REPLACED:q["replaced"]+=1
            if want>=0 and m.discarded[0]:q["waiting_evicted"]+=1
            for why in (m.discard_reason if want>=0 else KEEP,m.input_drop if want==DROPPED else KEEP):
                for code,name in ((PRIORITY,"priority_drops"),(EVIDENCE,"evidence_drops"),
                                  (AGE,"age_drops"),(STOP,"stop_drops"),(ENDDROP,"end_drops")):
                    if why==code:q[name]+=1
            if op==TAKE and want==OK:
                q["present_started"]+=1
                age=now-m.active[1]
                require(age<=m.max_age and not m.stop and m.suppression()==KEEP,"unsafe candidate start")
                q["maximum_start_age_ms"]=max(q["maximum_start_age_ms"],age)
            if op==RETIRE and want==OK:
                q["retired"]+=1
                q["retired_with_stop"]+=int(bool(before_stop))
            if op==CLOSE and want==OK:q["close_confirmed"]+=1
            q["peak_pending"]=max(q["peak_pending"],int(bool(m.pending[0])))
            q["peak_active"]=max(q["peak_active"],int(bool(m.active[0])))
            q["peak_decode_credit"]=max(q["peak_decode_credit"],int(bool(m.decoding)))
    require(footer is not None and footer[1]==total and footer[2]>total*7 and footer[3]==0,"trace footer")
    require(set(counts)==set(range(1,7))|set(range(10,18)),"missing scenarios")
    work={str(k):v for k,v in counts.items() if k>=10}
    for scenario,q in work.items():
        require(q["claims"]==q["decode_completions"]>0,"unretired decode credit")
        require(q["present_started"]==q["retired"]>0,"unretired presenter")
        require(q["offers"]==q["input_dropped"]+q["waiting_evicted"]+q["present_started"],"frame conservation")
        require(q["close_confirmed"]==1 and q["peak_pending"]==q["peak_active"]==q["peak_decode_credit"]==1,
                "unclosed or unbounded workload")
    aggregate={k:sum(q[k] for q in work.values()) for k in metrics()
               if not k.startswith("peak_") and k!="maximum_start_age_ms"}
    require(all(aggregate[k]>0 for k in ("decoder_busy_waits","replaced","priority_drops","evidence_drops",
                "age_drops","retired_with_stop")),"workload matrix misses important branches")
    return dict(trace_events=total,c_assertions=footer[2],directed_cases=6,workload_cases=8,
                trace_sha256=digest.hexdigest(),workloads=work,totals=aggregate,
                maximum_start_age_ms=max(q["maximum_start_age_ms"] for q in work.values()),
                max_waiting_candidates=1,max_active_candidates=1,max_outstanding_decode_credits=1,
                actual_target_runtime_tested=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("trace",type=Path)
    p.add_argument("report",type=Path)
    a=p.parse_args()
    try:
        report=verify(a.trace)
        a.report.write_text(json.dumps(report,sort_keys=True)+"\n")
        print("R02AU_RESULT "+json.dumps(report,sort_keys=True))
    except (OSError,ValueError,TypeError,IndexError) as exc:
        p.exit(1,f"FAIL: {exc}\n")
if __name__=="__main__":
    main()
