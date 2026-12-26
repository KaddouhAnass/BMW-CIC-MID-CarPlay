#!/usr/bin/env python3
"""Exact-reference isolated SH4 probes; synthetic service and mutex outcomes only."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile
from probe_gf_transactions import (
    Fixture, BASE, DATA, OUT, DEV, SEQ, RESULT, RECORDS, RECORD_SIZE,
    SENTINEL, emit, eq, word, load_input, symbol_extent, u16, u32,
)

EXTENTS = {"gf_layer_attach": (0xf960,0x17c),
           "gf_layer_detach": (0xfb20,0xbc),
           "gf_layer_update_multi": (0x100a0,0xf0),
           "iod_layer_query_state": (0xf100,0x78),
           "gf_display_wait_vsync": (0x8b40,0x50)}
DISPLAY=DATA+0x200
OTHER=DATA+0x280
LAYER=DATA+0x900
OLD=DATA+0xa00
ARRAY=DATA+0x100
COPY=DATA+0x1800
REPLY=DATA+0x1900

class SyncFixture(Fixture):
    def __init__(self,e,n):
        super().__init__(e,n,EXTENTS[n])
        self.words(DISPLAY,[DEV,16])
        self.words(DISPLAY+12,[800|(480<<16)])
        self.words(DISPLAY+48,[0x23,OLD])
        self.words(OTHER,[DEV,16])
        self.words(OTHER+48,[0x24,0])
        self.words(DEV+0x32c,[0x77])
        self.words(OUT,[SENTINEL]*32)

    def capture(self,label,ret,operation):
        slot=len(self.records)
        off=0x400+slot*0x100
        self.reserve(off,0x100)
        addr=RECORDS+slot*RECORD_SIZE
        self.records[label]=addr
        ops=[(0,addr),(1,SEQ),0x6212,0x7201,0x2122,0x2022,
             0x1041,0x1052,0x1063,0x1074,0x51f0,0x1015,0x51f1,0x1016]
        if operation in ("query","vsync"):
            # Read only initialized request words at offsets 8 and 12.
            ops.extend([0x5152,0x1017])
            if operation=="query":
                ops.extend([0x5153,0x1018,(1,REPLY),0x6273,0xe31f,
                            0x6016,0x2202,0x7204,0x4310,0x8bfa])
        elif operation=="multi":
            # Copy arrays of the verified bounded count (0..16).
            for reg,dest in ((6,COPY),(7,COPY+64)):
                ops.extend([0x53f0,0x2338,0x8906,(2,dest),0x6103|(reg<<4),
                            0x6016,0x2202,0x7204,0x4310,0x8bfa])
        else:
            raise ValueError("unknown capture operation")
        ops.extend([(0,ret),0x000b,0x0009])
        emit(self.image,off,off+0xc0,ops)
        return BASE+off

    def redirects(self,items):
        for label,site,target,ptr in items:
            self.redirect(label,site,target,ptr)

def attach(e,q,p):
    for name,flags,idx,alloc,service,lock,unlock in [
        ("normal",0,3,1,0,0,0),("service_error",0,3,1,19,0,0),
        ("local_only_bit1",1,3,1,19,0,0),("bit2_without_bit1",2,3,1,0,0,0),
        ("bits1_and2",3,3,1,19,0,0),("index_out_of_range",0,16,1,0,0,0),
        ("allocation_failure",0,3,0,0,0,0),
        ("service_success_lock_failure",0,3,1,0,7,0),
        ("unlock_failure_ignored",0,3,1,0,0,9),
        ("local_only_lock_failure",1,3,1,0,7,0)]:
        f=SyncFixture(e,"gf_layer_attach")
        f.words(LAYER,[0]*36)
        ptr={k:f.stub(k,v) for k,v in (("alloc",LAYER if alloc else 0),
            ("error",0),("service",service),("lock",lock),("unlock",unlock),("free",0))}
        f.redirects([(k,s,t,ptr[k]) for k,s,t in [
            ("alloc",0xf98a,"calloc"),("error",0xf99c,"_gf_dev_set_error"),
            ("service",0xf9e0,"iod_layer_attach"),("lock",0xf9f4,"pthread_mutex_lock"),
            ("unlock",0xfa4c,"pthread_mutex_unlock"),("error",0xfa8e,"_gf_dev_set_error"),
            ("free",0xfa96,"free")]])
        f.entry([OUT,DISPLAY,idx,flags]); m=f.run(p,q)
        calls=["alloc"]
        status=1 if not alloc else 7 if idx>=16 else 0
        if alloc and not status:
            if not flags&1:
                calls+=["service"];status=service
            if not status:
                calls+=["lock"];status=1 if lock else 0
                if not status:calls+=["unlock"]
        if status:calls+=["error"]+(["free"] if alloc else [])
        eq(m.order(),calls,name)
        eq(m.get(RESULT)[0],status,"attach status")
        eq(m.get(OUT,2),(LAYER if not status else SENTINEL,SENTINEL),"attach output")
        eq(m.get(DISPLAY+52)[0],LAYER if not status else OLD,"list head")
        eq(m.args("alloc",2),(1,144),"allocation size")
        if "service" in calls:eq(m.args("service",4),(0x77,0x23,idx,flags),"service args")
        if not status:
            eq(m.get(LAYER,2),(DISPLAY,idx),"local identity")
            eq(m.get(LAYER+140)[0],OLD,"next link")
            eq(m.get(LAYER+12)[0],0 if flags&3 else 25,"pending bits")
        yield dict(case=name,return_status=status,calls=calls,
                   handle_published=not status,service_called="service" in calls,
                   local_pending=m.get(LAYER+12)[0])

def detach(e,q,p):
    for name,flags,service,lock,unlock,head in [
        ("head",0,0,0,0,True),("service_error_ignored",0,19,0,0,True),
        ("local_only",1,19,0,0,True),("mutex_failure",0,0,7,0,True),
        ("unlock_error",0,0,0,9,True),("non_head",0,0,0,0,False)]:
        f=SyncFixture(e,"gf_layer_detach")
        f.words(LAYER,[DISPLAY,3]); f.words(LAYER+136,[flags,0])
        f.words(OLD,[DISPLAY,2]);f.words(OLD+140,[0 if head else LAYER])
        f.words(DISPLAY+52,[LAYER if head else OLD])
        ptr={k:f.stub(k,v) for k,v in [("service",service),("lock",lock),("cleanup",0),("unlock",unlock)]}
        f.redirects([(k,s,t,ptr[k]) for k,s,t in [
            ("service",0xfb4e,"iod_layer_detach"),("lock",0xfb5a,"pthread_mutex_lock"),
            ("cleanup",0xfb9e,"_gf_layer_detach"),("unlock",0xfbaa,"pthread_mutex_unlock")]])
        f.entry([LAYER]);m=f.run(p,q)
        calls=([] if flags&1 else ["service"])+["lock"]+([] if lock else ["cleanup","unlock"])
        eq(m.order(),calls,name)
        eq(m.get(DISPLAY+52)[0],(LAYER if lock else 0) if head else OLD,"head link")
        if not head:eq(m.get(OLD+140)[0],0 if not lock else LAYER,"nonhead link")
        if "service" in calls:eq(m.args("service",3),(0x77,0x23,3),"detach service")
        yield dict(case=name,calls=calls,service_status=service if "service" in calls else None,
                   local_cleanup_called="cleanup" in calls,linked_after=bool(lock))

def multi(e,q,p):
    for name,count,mixed,status,mask in [
        ("single",1,False,0,0x79),("two",2,False,0,0x79),
        ("sixteen",16,False,0,0x79),("zero",0,False,0,0x79),
        ("zero_pending",2,False,0,0),("service_failure",2,False,19,0x79),
        ("mixed_display_rejected",2,True,0,0x79)]:
        f=SyncFixture(e,"gf_layer_update_multi")
        layers=[LAYER+i*16 for i in range(16)]
        f.words(ARRAY,layers)
        for i,a in enumerate(layers):f.words(a,[OTHER if mixed and i else DISPLAY,0x100+i,0,mask])
        f.words(COPY,[SENTINEL]*32)
        u=f.capture("service",status,"multi");err=f.stub("error",0)
        f.redirect("service",0x10136,"iod_layer_update",u)
        f.redirect("error",0x10148,"_gf_dev_set_error",err)
        # The early mixed-display branch uses r9 rather than r1; verify it
        # resolves to the already redirected error PLT before executing.
        eq(u16(e.data,0x100c8)>>8,0xd9,"early call literal")
        eq(u16(e.data,0x100de),0x0903,"early call instruction")
        eq(0x100e2+struct.unpack_from("<i",e.data,0x10184)[0],0x3e34,"early error target")
        f.entry([ARRAY,count,0x5a]);m=f.run(p,q)
        calls=["error"] if mixed else ["service"]+(["error"] if status else [])
        eq(m.order(),calls,name);eq(m.get(RESULT)[0],7 if mixed else status,"multi status")
        if not mixed:
            a=m.args("service",6)
            eq(a[:2],(0x77,0x23),"service identity");eq(a[3]-a[2],64,"arrays")
            eq(a[4:],(count,0x5a),"count and flag")
            eq(m.get(COPY,16),tuple(0x100+i for i in range(count))+(SENTINEL,)*(16-count),"IDs")
            eq(m.get(COPY+64,16),tuple(a+12 for a in layers[:count])+(SENTINEL,)*(16-count),"pending pointers")
        for i,a in enumerate(layers):eq(m.get(a+12)[0],0 if i<count and not mixed else mask,"pending word")
        yield dict(case=name,calls=calls,return_status=7 if mixed else status,count=count,
                   pending_cleared=count>0 and not mixed)

def ipc(e,q,p,name):
    for status in (0,7,19,-1):
        f=SyncFixture(e,name)
        query=name=="iod_layer_query_state"
        if query:
            f.words(REPLY,[0x12340000+i for i in range(31)])
            # Verify the indirect relative copy-helper relocation, then replace
            # it with a recording shim. No vendor copy routine is executed.
            eq(u16(e.data,0xf140),0xc70c,"copy address")
            eq(u16(e.data,0xf142),0xd70c,"copy displacement")
            eq(u16(e.data,0xf14c),0x470b,"copy call")
            t=0xf174+struct.unpack_from("<i",e.data,0xf174)[0]
            eq(t,0x3ec4,"copy helper target")
            eq(e.data[t:t+8],bytes.fromhex("01d0ce002b400900"),"copy PLT")
            got=e.one(3)+u32(e.data,t+8)
            ro=e.offset(e.one(23),e.one(2))
            matches=[e.symbols[i>>8]["name"] for d,i,_ in struct.iter_unpack("<III",e.data[ro:ro+e.one(2)]) if d==got and i&255==164]
            eq(matches,["__movstr_i4_odd"],"copy relocation")
            ptr=f.stub("copy_helper",0)
            f.reserve(t,12);emit(f.image,t,t+8,[(1,ptr),0x412b,0x0009])
        ptr=f.capture("iod_msg",status,"query" if query else "vsync")
        f.redirect("iod_msg",0xf134 if query else 0x8b6c,"iod_msg",ptr)
        f.entry([0x77,0x23,0x456,OUT] if query else [DISPLAY]);m=f.run(p,q)
        eq(m.order(),["iod_msg"]+(["copy_helper"] if query and status==0 else []),"IPC path")
        eq(m.get(RESULT)[0],word(status),"IPC status")
        a=m.args("iod_msg",8)
        eq(a[0],0x77,"connection");eq(a[2],16 if query else 12,"request size")
        eq(a[4:7],(124,37,0x23) if query else (0,33,0x23),"request metadata")
        if query:
            eq(a[7],0x456,"layer ID")
            if not status:eq(m.args("copy_helper",3),(OUT,a[3],14),"reply copy helper")
        else:eq(a[3],0,"no reply buffer")
        eq(m.get(OUT,32),(SENTINEL,)*32,"output unchanged with recording helper")
        yield dict(case="status_"+str(status),return_status=status,calls=m.order(),
                   request_bytes=a[2],reply_bytes=a[4],message_selector=a[5],
                   copy_helper_invoked=query and not status)

def run(library,qemu):
    e=load_input(library)
    for n,extent in EXTENTS.items():eq(symbol_extent(e,n),extent,"function extent")
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/"fixture.elf"
        fs={}
        for n,fn in zip(EXTENTS,[attach,detach,multi,
                                lambda e,q,p:ipc(e,q,p,"iod_layer_query_state"),
                                lambda e,q,p:ipc(e,q,p,"gf_display_wait_vsync")]):
            a,b=EXTENTS[n]
            fs[n]=dict(function_sha256=hashlib.sha256(e.data[a:a+b]).hexdigest(),cases=list(fn(e,qemu,p)))
    return dict(scope="isolated SH4 caller wrappers, synthetic services and locks; copy helper recorded only",
                library_sha256=e.sha256,qemu_version=subprocess.check_output([qemu,"--version"],text=True).splitlines()[0],
                functions=fs,case_count=sum(len(x["cases"]) for x in fs.values()),
                target_runtime_tested=False,actual_ownership_proven=False,actual_completion_proven=False,independent_readback_proven=False)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("library",type=Path);p.add_argument("--qemu",default="qemu-sh4")
    a=p.parse_args()
    try:print(json.dumps(run(a.library,a.qemu),indent=2))
    except (OSError,ValueError,RuntimeError,struct.error,subprocess.SubprocessError) as exc:p.exit(1,f"Probe failed: {exc}\n")
