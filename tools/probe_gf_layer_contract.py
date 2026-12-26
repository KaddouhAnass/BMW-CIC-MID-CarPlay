#!/usr/bin/env python3
"""R02V: exact-reference isolated layer allocation and query-wrapper probes.

Authorized private reference input only. Selected original code runs in a
temporary SH4 Linux fixture. All external functions are synthetic shims.
No QNX services, device allocations, hardware operations, or vendor binaries
are supplied. Numeric observations are not vendor API declarations.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile

from probe_gf_transactions import (
    BASE, DATA, RESULT, SEQ, RECORDS, RECORD_SIZE, OUT, DEV, SURFACE,
    SENTINEL, Fixture, symbol_extent, load_input, eq, word, emit,
)

EXTENTS = {
    "gf_surface_create_layer": (0x12680, 0x26c),
    "gf_layer_query_state": (0x104a0, 0x2fa),
}
CREATE_CALLS = (
    ("local_alloc", 0x126de, 0x122c0),
    ("service_alloc", 0x1278a, "iod_surface_alloc"),
    ("core_lookup", 0x127b4, "_gf_dev_get_corefuncs"),
    ("local_init", 0x12834, 0x123c0),
    ("service_free", 0x1288a, "iod_surface_free"),
    ("local_free", 0x12892, "free"),
    ("error", 0x128a6, "_gf_dev_set_error"),
)
QUERY_CALLS = (
    ("query", 0x104ca, "iod_layer_query_state"),
    ("error", 0x104da, "_gf_dev_set_error"),
)
LAYER_LIST = DATA + 0x100
LAYERS = DATA + 0x160
DISPLAY = DATA + 0x280
OTHER_DISPLAY = DATA + 0x2c0
QUERY_LAYER = DATA + 0x200
COPY_IDS = DATA + 0x1800
COPY_LAYERS = DATA + 0x1840
REPLY = DATA + 0x1900
PALETTE = DATA + 0x1e00


class LayerFixture(Fixture):
    """Only bounded synthetic argument arrays or synthetic reply bytes."""
    def __init__(self, elf, name):
        super().__init__(elf, name, EXTENTS[name])

    def special_stub(self, label, ret, operation):
        if label in self.records or operation not in ("arrays", "reply"):
            raise ValueError("unsupported special shim")
        slot = len(self.records)
        if slot >= 16:
            raise ValueError("no recording slots")
        off = 0x400 + slot * 0x100
        addr = RECORDS + slot * RECORD_SIZE
        self.reserve(off, 0x100)
        self.records[label] = addr
        ops = [(0,addr),(1,SEQ),0x6212,0x7201,0x2122,0x2022,
               0x1041,0x1052,0x1063,0x1074]
        if operation == "arrays":
            # Caller count is observed from r7. Copy just the valid prefix
            # (bounded by 16); zero/negative count does not read the array.
            # Nine stack arguments, then two arrays of up to 16 words.
            for i in range(9):
                ops.extend([0x51f0|i,0x1015+i])
            # r3=count, destination r2, source r1, scratch r0.
            # Signed count <= 0 skips all copying. The wrapper itself
            # clamps positive count to 16; the synthetic cases verify it.
            for reg,dest in ((5,COPY_IDS),(6,COPY_LAYERS)):
                ops.extend([0x6373,0xe110,0x3317,0x8b00,0x6313,0x4315,0x8b06,
                            (2,dest),0x6103|(reg<<4),
                            0x6016,0x2202,0x7204,0x4310,0x8bfa])
        else:
            # Service stub fills the complete 124-byte local reply buffer.
            ops.extend([(1,REPLY),0x6273,0xe31f,
                        0x6016,0x2202,0x7204,0x4310,0x8bfa])
        ops.extend([(0,ret),0x000b,0x0009])
        emit(self.image,off,off+0xc0,ops)
        return BASE+off


def create_cases():
    defaults = dict(count=1, flags=0, cap=4, fmt=0x1510, sflags=0,
                    alloc=SURFACE, service=0, core=0, init=0, mixed=False)
    for case in [
        dict(name="one_layer"), dict(name="four_layers",count=4),
        dict(name="sixteen_layers",count=16), dict(name="clamp_seventeen",count=17),
        dict(name="zero_count_still_allocates",count=0),
        dict(name="negative_count_forwarded",count=-1),
        dict(name="mixed_display_forwarded",count=2,mixed=True),
        dict(name="translated_flags",flags=0x7e,sflags=0x1020),
        dict(name="flag_without_capability",flags=2,cap=0),
        dict(name="standalone_flag8",flags=8),
        dict(name="local_alloc_fails",alloc=0),
        dict(name="service_alloc_fails",service=19),
        dict(name="required_core_lookup_fails",flags=1,core=23),
        dict(name="optional_core_lookup_fails",core=23),
        dict(name="local_init_fails",init=7),
    ]:
        yield defaults | case


def run_create(elf,qemu,path,c):
    f=LayerFixture(elf,"gf_surface_create_layer")
    f.words(OUT,[SENTINEL]*3)
    f.words(DEV+0x354,[3]); f.words(DEV+0xe8,[c["cap"]])
    f.words(DEV+0x32c,[0x77])
    f.words(DISPLAY,[DEV]); f.words(DISPLAY+48,[0x23])
    f.words(OTHER_DISPLAY,[DEV]); f.words(OTHER_DISPLAY+48,[0x24])
    f.words(SURFACE+4,[0x55]); f.words(SURFACE+28,[c["sflags"]])
    f.words(SURFACE+88,[SENTINEL]*5)
    f.words(LAYER_LIST,[LAYERS+8*i for i in range(17)])
    for i in range(17):
        f.words(LAYERS+8*i,[OTHER_DISPLAY if c["mixed"] and i else DISPLAY,0x100+i])
    f.words(COPY_IDS,[SENTINEL]*16); f.words(COPY_LAYERS,[SENTINEL]*16)
    ptrs={}
    for label,ret in (
        ("local_alloc",c["alloc"]),("service_alloc",c["service"]),
        ("core_lookup",c["core"]),("local_init",c["init"]),
        ("service_free",-99),("local_free",-99),("error",-99),
    ):
        if label=="service_alloc":
            ptrs[label]=f.special_stub(label,ret,"arrays")
        else:
            writes=((6,0x12345),(7,0x45678)) if label=="core_lookup" and not c["core"] else ()
            ptrs[label]=f.stub(label,ret,writes=writes)
    for label,call,target in CREATE_CALLS:
        f.redirect(label,call,target,ptrs[label])
    f.entry([OUT,LAYER_LIST,c["count"],0x42],[800,480,c["fmt"],PALETTE,c["flags"]])
    m=f.run(path,qemu)
    order=["local_alloc"]
    status=1
    if c["alloc"]:
        order+=["service_alloc"]
        status=c["service"]
        if status:
            order+=["local_free"]
        else:
            order+=["core_lookup"]
            if c["core"] and c["flags"]&1:
                status=c["core"]
                order+=["service_free","local_free"]
            else:
                order+=["local_init"]
                status=1 if c["init"] else 0
                if status:
                    order+=["service_free","local_free"]
    if status:
        order+=["error"]
    eq(m.order(),order,c["name"]+" call order")
    eq(m.get(RESULT)[0],status,c["name"]+" return")
    eq(m.get(OUT,3),(SURFACE if not status else SENTINEL,SENTINEL,SENTINEL),"output canaries")
    eq(m.args("local_alloc",1),(PALETTE,),"palette passed")
    translated=None
    forwarded=None
    if "service_alloc" in order:
        flags=c["flags"]
        count=min(16,c["count"])
        forwarded=count
        translated=0x03000000|(0x50 if flags&2 and c["cap"]&4 else 0)
        translated|=(6 if flags&4 else 0)|(0x8000 if flags&16 else 0)|(0x400 if flags&32 else 0)|(0x20000 if flags&64 else 0)
        args=m.args("service_alloc",13)
        eq(args[0],DEV,"first layer device")
        eq(args[2]-args[1],64,"two local arrays")
        eq(args[3:],(word(count),0x42,SURFACE,800,480,c["fmt"],translated,
                       (4 if flags&2 else 1) if flags&8 else 0,flags,0),"allocation args")
        n=max(0,count)
        eq(m.get(COPY_IDS,16),tuple(0x24 if c["mixed"] and i else 0x23 for i in range(n))+(SENTINEL,)*(16-n),"display IDs")
        eq(m.get(COPY_LAYERS,16),tuple(0x100+i for i in range(n))+(SENTINEL,)*(16-n),"layer IDs")
    if "core_lookup" in order:
        eq(m.args("core_lookup",2),(DEV,0x55),"core args")
    if "local_init" in order:
        eq(m.args("local_init",2),(DEV,SURFACE),"init args")
    if "service_free" in order:
        eq(m.args("service_free",3),(0x77,SURFACE,0),"service cleanup")
    if "local_free" in order:
        eq(m.args("local_free",1),(SURFACE,),"local cleanup")
    if "error" in order:
        eq(m.args("error",2),(DEV,status),"error status")
    final=None
    if not status:
        final=(c["fmt"]&~0x300)|(0x200 if c["sflags"]&0x1000 else 0x100) if c["fmt"]&0x300 else c["fmt"]
        eq(m.get(SURFACE+88)[0],final,"normalized format")
        if not c["core"]:
            eq(m.get(SURFACE+96,3),(0x12345 if c["sflags"]&0x20 else 0x45678,0x45678,DEV+(0x130 if c["sflags"]&0x20 else 0x190)),"core fields")
        else:
            eq(m.get(SURFACE+96,3),(SENTINEL,)*3,"no core fields")
    return dict(case=c["name"],calls=order,return_status=status,
                requested_count=c["count"],forwarded_count=forwarded,
                mixed_display_forwarded=c["mixed"] and "service_alloc" in order,
                output_published=not status,
                allocation_flags=hex(translated) if translated is not None else None,
                surface_format_word=hex(final) if final is not None else None,
                all_assertions_matched=True)


# Reply offsets -> output offsets. These are observed numeric slots, not a
# reconstructed vendor struct. Five pending-field groups can overwrite the reply.
GROUPS = {
    1: (16,4,1), 8: (44,32,4), 16: (60,48,4),
    32: (76,64,4), 64: (92,80,4),
}
# 5 recognized mask bits. Other tested bits do not change the observed output.
MAPPING = [(4,0)] + [(s,s-16) for s in range(32,80,4)] + [(s,s) for s in range(80,96,4)]


def query_cases():
    for name,mask,ret,unaligned in [
        ("service_only",0,0,False), ("local_word",1,0,False),
        ("local_group_a",8,0,False), ("local_group_b",16,0,False),
        ("local_group_c",32,0,False), ("local_group_d",64,0,False),
        ("all_pending",0x79,0,False), ("unrecognized_mask_bits",0x86,0,False),
        ("unaligned_output",0x79,0,True), ("service_failure",0x79,19,False),
    ]:
        yield name,mask,ret,unaligned


def run_query(elf,qemu,path,case):
    name,mask,ret,unaligned=case
    f=LayerFixture(elf,"gf_layer_query_state")
    reply=[0x11220000+i for i in range(31)]
    local=[0x33440000+i for i in range(28)]
    local[0]=DISPLAY; local[1]=0x456; local[3]=mask
    f.words(DEV+0x32c,[0x77]); f.words(DISPLAY,[DEV]); f.words(DISPLAY+48,[0x23])
    f.words(QUERY_LAYER,local); f.words(REPLY,reply)
    out=OUT+8+int(unaligned)
    f.words(OUT,[SENTINEL]*28)
    ptrs={ "query":f.special_stub("query",ret,"reply"),
           "error":f.stub("error",-99) }
    for label,call,target in QUERY_CALLS:
        f.redirect(label,call,target,ptrs[label])
    f.entry([QUERY_LAYER,out])
    m=f.run(path,qemu)
    eq(m.order(),["query","error"] if ret else ["query"],"query order")
    eq(m.get(RESULT)[0],ret,"query return")
    eq(m.args("query",3),(0x77,0x23,0x456),"query forwarding")
    expected=bytearray([0xa5]*112)
    updated=[]
    overlay=reply[:]
    if not ret:
        for bit,(src,dst,n) in GROUPS.items():
            if mask&bit:
                overlay[dst//4:dst//4+n]=local[src//4:src//4+n]
                updated.append(bit)
        for src,dst in MAPPING:
            struct.pack_into("<I",expected,out-OUT+dst,overlay[src//4])
    else:
        eq(m.args("error",2),(DEV,ret),"query error")
    actual=m.data[OUT-DATA:OUT-DATA+len(expected)]
    eq(actual,bytes(expected),"complete output and canaries")
    return dict(case=name,pending_mask=hex(mask),return_status=ret,
                overwritten_pending_groups=updated,
                output_write_spans=[[0,4],[16,64],[80,96]] if not ret else [],
                unaligned_output=unaligned,canaries_intact=True,all_assertions_matched=True)


def run(library,qemu):
    elf=load_input(library)
    for name,extent in EXTENTS.items():
        eq(symbol_extent(elf,name),extent,"extent")
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"fixture.elf"
        functions={}
        for name,cases,fn in (("gf_surface_create_layer",create_cases,run_create),
                              ("gf_layer_query_state",query_cases,run_query)):
            off,size=EXTENTS[name]
            functions[name]=dict(function_sha256=hashlib.sha256(elf.data[off:off+size]).hexdigest(),
                                 cases=[fn(elf,qemu,path,c) for c in cases()])
    return dict(scope="isolated caller-side SH4; all external calls synthetic",
                library_sha256=elf.sha256,
                qemu_version=subprocess.check_output([qemu,"--version"],text=True).splitlines()[0],
                functions=functions,case_count=sum(len(f["cases"]) for f in functions.values()),
                actual_layer_ownership_proven=False,physical_allocation_proven=False,
                independent_layer_readback_proven=False,target_runtime_tested=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("library",type=Path)
    p.add_argument("--qemu",default="qemu-sh4")
    args=p.parse_args()
    try:
        print(json.dumps(run(args.library,args.qemu),indent=2))
    except (OSError,ValueError,RuntimeError,struct.error,subprocess.SubprocessError) as exc:
        p.exit(1,f"Probe failed: {exc}\n")

if __name__=="__main__":
    main()
