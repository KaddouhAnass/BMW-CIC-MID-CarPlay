#!/usr/bin/env python3
"""Fingerprint-gated GF control-flow evidence under Linux SH4 user emulation.

Only the selected original functions are mapped into temporary isolated SH4
ELFs. All external calls and selected private helpers are replaced with
synthetic recording shims. No device handles, real allocation, layer access,
native QNX calls, copied library bytes, or deployable executable are published.
The positive paths are simulated caller-side behavior only.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile

from audit_qnx_imports import Elf
from probe_gf_surface_info import SAMPLES
from probe_gf_wrappers import BASE, DATA, RX_SIZE, RW_SIZE, emit, u16, u32, patch32, word

ENTRY = BASE + 0x100
SEQ = DATA + 0x1000
RESULT = SEQ + 4
RECORDS = DATA + 0x1100
RECORD_SIZE = 64
OUT = DATA
DEV = DATA + 0x400
SURFACE = DATA + 0x900
CORE = DATA + 0xc00
TABLE = DATA + 0xf00
FMT_LIST = DATA + 0x1a00
REQS = DATA + 0x1b00
FORMATS_OUT = DATA + 0x1c00
SENTINEL = 0xa5a5a5a5
FUNCTIONS = {
    "gf_surface_create": (0x12440, 564),
    "gf_draw_finish": (0x9a40, 176),
    "gf_layer_choose_format": (0x103c0, 200),
    "_gf_get_disp_format": (0xcaa0, 992),
    "gf_layer_set_surfaces": (0xfc80, 136),
    "gf_layer_update": (0x10020, 128),
}
LOCAL_HELPER = (0x101a0, 0x220)
CREATE_CALLS = [
    ("format_lookup", 0x1247a, "_gf_get_disp_format"),
    ("core_lookup", 0x12496, "_gf_dev_get_corefuncs"),
    ("error", 0x124b2, "_gf_dev_set_error"),
    ("local_alloc", 0x12536, 0x122c0),
    ("service_alloc", 0x1256e, "iod_surface_alloc"),
    ("local_init", 0x125ae, 0x123c0),
    ("service_free", 0x1262a, "iod_surface_free"),
    ("local_free", 0x12632, "free"),
    ("error", 0x12646, "_gf_dev_set_error"),
]
FINISH_CALLS = [("context_error", 0x9ac4, "gf_context_set_error")]
LAYER_CALLS = [("layer_query", 0x10458, "gf_layer_query")]
SET_SURFACES_CALL = ("format_lookup", 0xfca6, "_gf_get_disp_format")
UPDATE_CALLS = [("update", 0x10060, "iod_layer_update"),
                ("error", 0x10072, "_gf_dev_set_error")]


def symbol_extent(elf, name):
    indices = [i for i,s in enumerate(elf.symbols)
               if s["name"] == name and s["defined"] and s["kind"] == 2]
    if len(indices) != 1 or len(list(elf.lookup(name))) != 1:
        raise ValueError("unexpected function inventory: " + name)
    symtab = elf.offset(elf.one(6), len(elf.symbols)*16)
    start, size = struct.unpack_from("<II", elf.data, symtab+16*indices[0]+4)
    if not size or elf.offset(start,size)!=start:
        raise ValueError("unexpected function mapping")
    return start,size


def load_input(path):
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    if digest not in SAMPLES:
        raise ValueError("unknown library fingerprint; refusing input")
    elf=Elf(path)
    if elf.sha256 != digest or elf.flags != 9:
        raise ValueError("not expected fingerprinted base SH4 library")
    for name,extent in FUNCTIONS.items():
        if symbol_extent(elf,name)!=extent:
            raise ValueError("unexpected function extent")
    return elf


def call_target(elf, call, expected, extent):
    """Validate relative call and exact dynamic PLT relocation, or private target."""
    start, length=extent
    b=elf.data
    op=u16(b,call)
    if not start<=call<start+length-4 or op>>8!=0xd1 or u16(b,call+2)!=0x0103:
        raise ValueError("unknown relative call")
    literal=((call+4)&~3)+(op&255)*4
    if not start<=literal<=start+length-4:
        raise ValueError("invalid call literal")
    target=call+6+struct.unpack_from("<i",b,literal)[0]
    if not 0x1000<=target<RX_SIZE-12 or elf.offset(target,12)!=target:
        raise ValueError("invalid call target")
    if isinstance(expected,int):
        if target!=expected:
            raise ValueError("unexpected private target")
    else:
        if b[target:target+8]!=bytes.fromhex("01d0ce002b400900"):
            raise ValueError("unknown PLT entry")
        got=elf.one(3)+u32(b,target+8)
        if elf.one(20)!=7 or elf.one(2)%12:
            raise ValueError("unknown PLT relocation format")
        ro=elf.offset(elf.one(23),elf.one(2))
        names=[]
        for p in range(ro,ro+elf.one(2),12):
            dest,info,_=struct.unpack_from("<III",b,p)
            if dest==got and info&255==164:
                names.append(elf.symbols[info>>8]["name"])
        if names!=[expected]:
            raise ValueError("unexpected PLT symbol")
    return target


class Fixture:
    def __init__(self,elf,name,extent=None):
        self.elf=elf
        self.extent=FUNCTIONS[name] if extent is None else extent
        self.name=name
        self.image=bytearray(RX_SIZE+RW_SIZE)
        self.image[:16]=b"\x7fELF\x01\x01\x01"+bytes(9)
        struct.pack_into("<HHIIIIIHHHHHH",self.image,16,2,42,1,ENTRY,
                         52,0,9,52,32,2,0,0,0)
        struct.pack_into("<8I",self.image,52,1,0,BASE,BASE,RX_SIZE,RX_SIZE,5,0x1000)
        struct.pack_into("<8I",self.image,84,1,RX_SIZE,DATA,DATA,RW_SIZE,RW_SIZE,6,0x1000)
        self.regions=[(0,0x300)]
        self.records={}
        self.targets={}
        self.copy_region(*self.extent)
        self.words(SEQ,[0,SENTINEL])

    def reserve(self,start,size):
        if start<0 or start+size>RX_SIZE or any(start<e and s<start+size for s,e in self.regions):
            raise ValueError("overlapping executable regions")
        self.regions.append((start,start+size))

    def copy_region(self,start,size):
        self.reserve(start,size)
        if self.elf.offset(start,size)!=start:
            raise ValueError("not a simple code mapping")
        self.image[start:start+size]=self.elf.data[start:start+size]

    def words(self,address,values):
        if address<DATA or address+4*len(values)>DATA+RW_SIZE or address%4:
            raise ValueError("invalid synthetic data write")
        for i,v in enumerate(values):
            patch32(self.image,RX_SIZE+address-DATA+4*i,v)

    def stub(self,label,ret,stack=0,writes=(),read_r7=False):
        if label in self.records:
            raise ValueError("duplicate stub")
        slot=len(self.records)
        if slot>=16 or stack>9:
            raise ValueError("too many captured calls")
        off=0x400+slot*0x100
        addr=RECORDS+slot*RECORD_SIZE
        self.reserve(off,0x100)
        self.records[label]=addr
        # Sequence counter plus r4..r7 and at most nine stack words.
        ops=[(0,addr),(1,SEQ),0x6212,0x7201,0x2122,0x2022,
             0x1041,0x1052,0x1063,0x1074]
        for i in range(stack):
            ops.extend([0x51f0|i,0x1015+i])
        if read_r7:
            ops.extend([0x6172,0x101e])  # capture one word through r7
        # Optional output writes through captured argument registers.
        for reg,value in writes:
            if reg not in (5,6,7):
                raise ValueError("invalid output register")
            ops.extend([(1,value),0x2002|(reg<<8)|(1<<4)])
        ops.extend([(0,ret),0x000b,0x0009])
        emit(self.image,off,off+0xc0,ops)
        return BASE+off

    def redirect(self,label,call,expected,ptr):
        target=call_target(self.elf,call,expected,self.extent)
        if target in self.targets:
            if self.targets[target]!=(label,ptr):
                raise ValueError("inconsistent target replacement")
            return
        self.reserve(target,12)
        self.targets[target]=(label,ptr)
        emit(self.image,target,target+8,[(1,ptr),0x412b,0x0009])

    def entry(self,regs,stack=()):
        ops=[]
        if stack:
            if len(stack)>7:
                raise ValueError("unsupported entry stack")
            ops.append(0x7fe0)
            for i,v in enumerate(stack):
                ops.extend([(0,v),0x1f00|i])
        ops.extend((i+4,v) for i,v in enumerate(regs))
        ops.extend([(1,BASE+self.extent[0]),0x410b,0x0009,
                    (1,RESULT),0x2102,
                    0xe304,0xe401,(5,DATA),(6,RW_SIZE),0xc313,
                    0xe301,0xe400,0xc311])
        emit(self.image,0x100,0x200,ops)

    def run(self,path,qemu):
        path.write_bytes(self.image)
        path.chmod(0o700)
        p=subprocess.run([qemu,str(path)],capture_output=True,timeout=5)
        if p.returncode or len(p.stdout)!=RW_SIZE:
            raise RuntimeError(f"{self.name}: emulator exit {p.returncode}, {len(p.stdout)} bytes")
        return Memory(p.stdout,self.records)


class Memory:
    def __init__(self,data,records):
        self.data=data
        self.records=records

    def get(self,address,n=1):
        if address<DATA or address+4*n>DATA+RW_SIZE:
            raise ValueError("invalid result range")
        return struct.unpack_from("<"+"I"*n,self.data,address-DATA)

    def order(self):
        stamped=[(self.get(addr)[0],name) for name,addr in self.records.items()]
        calls=sorted((stamp,name) for stamp,name in stamped if stamp)
        eq([s for s,_ in calls],list(range(1,len(calls)+1)),"distinct ordered calls")
        eq(self.get(SEQ)[0],len(calls),"call counter")
        return [name for _,name in calls]

    def args(self,label,n):
        return self.get(self.records[label]+4,n)


def eq(got,want,label):
    if got!=want:
        raise RuntimeError(f"{label}: got {got!r}, wanted {want!r}")


def create_cases():
    # The fields, pointers, statuses and capabilities below are deliberately
    # synthetic, not claims about a physical device or available GPU format.
    specs=[
        dict(name="nominal"),
        dict(name="flag_translation",flags=0x7e,cap=4,sflags=0x1020),
        dict(name="linear_flag_without_cap",flags=2,cap=0),
        dict(name="format_lookup_fails",fmt_ret=9),
        dict(name="required_core_lookup_fails",flags=1,core_ret=23),
        dict(name="optional_core_lookup_fails",core_ret=23),
        dict(name="local_allocation_fails",local_ret=0),
        dict(name="service_allocation_fails",service_ret=19),
        dict(name="post_allocation_init_fails",init_ret=12),
        dict(name="real_format_lookup",real_format=True),
        dict(name="real_format_rejection",real_format=True,fmt=0xdeadbeef,fmt_ret=2),
    ]
    for a in specs:
        defaults=dict(flags=0,cap=0,sflags=0,fmt_ret=0,core_ret=0,
                      local_ret=SURFACE,service_ret=0,init_ret=0,
                      fmt=0x1510,width=800,height=480,real_format=False)
        defaults.update(a)
        yield defaults


def run_create(elf,qemu,path,case):
    f=Fixture(elf,"gf_surface_create")
    c=case
    f.words(OUT,[SENTINEL])
    f.words(DEV+0x354,[3])
    f.words(DEV+0xe8,[c["cap"]])
    f.words(DEV+0x32c,[0x77])
    f.words(SURFACE+28,[c["sflags"]])
    f.words(SURFACE+88,[SENTINEL]*5)
    a,b=DATA+0x1800,DATA+0x1840
    returns={"format_lookup":c["fmt_ret"],"core_lookup":c["core_ret"],
             "error":-99,"local_alloc":c["local_ret"],"service_alloc":c["service_ret"],
             "local_init":c["init_ret"],"service_free":-99,"local_free":-99}
    ptrs={}
    for label,ret in returns.items():
        if c["real_format"] and label=="format_lookup":
            f.copy_region(*FUNCTIONS["_gf_get_disp_format"])
            ptrs[label]=BASE+FUNCTIONS["_gf_get_disp_format"][0]
            continue
        writes={"format_lookup":((5,0x42),),"core_lookup":((6,a),(7,b))}.get(label,())
        ptrs[label]=f.stub(label,ret,stack=9 if label=="service_alloc" else 0,writes=writes)
    for label,site,target in CREATE_CALLS:
        f.redirect(label,site,target,ptrs[label])
    palette=DATA+0x1e00
    f.entry([OUT,DEV,c["width"],c["height"]],[c["fmt"],palette,c["flags"]])
    m=f.run(path,qemu)
    order=[] if c["real_format"] else ["format_lookup"]
    expect_status=7 if c["fmt_ret"] else 0
    if not c["fmt_ret"]:
        order+=["core_lookup"]
        if c["core_ret"] and c["flags"]&1:
            order+=["error"];expect_status=c["core_ret"]
        else:
            order+=["local_alloc"]
            if not c["local_ret"]:
                order+=["error"];expect_status=1
            else:
                order+=["service_alloc"]
                if c["service_ret"]:
                    order+=["local_free","error"];expect_status=c["service_ret"]
                else:
                    order+=["local_init"]
                    if c["init_ret"]:
                        order+=["service_free","local_free","error"];expect_status=1
    eq(m.order(),order,c["name"]+" calls")
    eq(m.get(RESULT)[0],expect_status,c["name"]+" return")
    eq(m.get(OUT)[0],SURFACE if not expect_status else SENTINEL,c["name"]+" output")
    if not c["real_format"]:
        eq(m.args("format_lookup",1),(c["fmt"],),"format forwarded")
        eq(m.args("format_lookup",3)[2],0,"lookup third word")
    if "core_lookup" in order:
        eq(m.args("core_lookup",2),(DEV,0x10000002 if c["real_format"] else 0x42),"core lookup capture")
    if "local_alloc" in order:
        eq(m.args("local_alloc",1),(palette,),"palette pointer forwarded")
    translated=None
    if "service_alloc" in order:
        flags=c["flags"]
        translated=0x03000000|(0x50 if flags&2 and c["cap"]&4 else 0)
        translated|=(6 if flags&4 else 0)|(0x8000 if flags&16 else 0)|(0x400 if flags&32 else 0)|(0x20000 if flags&64 else 0)
        want=(DEV,0,0,0,0,SURFACE,c["width"],c["height"],c["fmt"],translated,1 if flags&8 else 0,flags,0)
        eq(m.args("service_alloc",13),want,"allocation argument contract")
    if "local_init" in order:
        eq(m.args("local_init",2),(DEV,SURFACE),"init args")
    if "service_free" in order:
        eq(m.args("service_free",3),(0x77,SURFACE,0),"service cleanup args")
    if "local_free" in order:
        eq(m.args("local_free",1),(SURFACE,),"local cleanup args")
    if "error" in order:
        eq(m.args("error",2),(DEV,expect_status),"error args")
    final_format=None
    if not expect_status:
        final_format=c["fmt"]
        if final_format&0x300:
            final_format=(final_format&~0x300)|(0x200 if c["sflags"]&0x1000 else 0x100)
        eq(m.get(SURFACE+88)[0],final_format,"final format field")
        if not c["core_ret"]:
            eq(m.get(SURFACE+96,3),(a if c["sflags"]&0x20 else b,b,DEV+(0x130 if c["sflags"]&0x20 else 0x190)),"core dispatch fields")
        else:
            eq(m.get(SURFACE+96,3),(SENTINEL,)*3,"optional core lookup cleared")
    return {"case":c["name"],"calls":order,"return":expect_status,
            "output_published":not expect_status,"original_format_lookup":c["real_format"],
            "allocation_flags":hex(translated) if translated is not None else None,
            "surface_format_word":hex(final_format) if final_format is not None else None,
            "all_assertions_matched":True}


def finish_cases():
    for a in [
        ("no_lock",0,False,False,0),
        ("negative_lock_all_hooks",-1,True,True,0),
        ("negative_lock_mandatory_only",-1,False,False,0),
        ("negative_lock_first_hook",-2,True,False,0),
        ("negative_lock_optional_rect",-2,False,True,0),
        ("negative_callback_return_ignored",-1,True,True,-37),
    ]:
        yield a


def run_finish(elf,qemu,path,case):
    name,lock,first,rect,ret=case
    f=Fixture(elf,"gf_draw_finish")
    ctx=DATA
    if CORE+0x228>=SEQ:
        raise ValueError("synthetic context layout overlaps results")
    f.words(ctx+0xf4,[lock])
    f.words(ctx+0x114,[SURFACE,1,2,17,21])
    f.words(SURFACE+0x5c,[CORE,TABLE])
    initial=f.stub("first_callback",ret)
    rectangle=f.stub("rectangle_callback",ret,stack=1)
    final=f.stub("mandatory_callback",ret)
    err=f.stub("context_error",-99)
    f.words(CORE+0x228,[initial if first else 0])
    f.words(CORE+0x210,[rectangle if rect else 0])
    f.words(TABLE,[final])
    f.redirect(*FINISH_CALLS[0],err)
    f.entry([ctx,0,0,0])
    m=f.run(path,qemu)
    order=["context_error"] if lock>=0 else ((["first_callback"] if first else [])+
              (["rectangle_callback"] if rect else [])+["mandatory_callback"])
    expected_ret=11 if lock>=0 else 0
    eq(m.order(),order,name+" calls")
    eq(m.get(RESULT)[0],expected_ret,name+" return")
    if lock>=0:
        eq(m.args("context_error",2),(ctx,11),"context error args")
    else:
        if first: eq(m.args("first_callback",1),(CORE+40,),"first callback context")
        if rect: eq(m.args("rectangle_callback",5),(ctx,1,2,17,21),"rectangle args")
        eq(m.args("mandatory_callback",1),(ctx,),"mandatory callback context")
    return {"case":name,"calls":order,"synthetic_callback_return":ret,
            "wrapper_return":expected_ret,"all_assertions_matched":True}


def layer_cases():
    candidates=[0x1510,0x1710,0x1310,0x1420,0x1018,0x808]
    for name,limit,req,out,queries in [
        ("zero_output_capacity",0,[],[],0),
        ("empty_requirements_reject",3,[],[],7),
        ("bounded_listed_filter",3,[(1,0xffffffff)],candidates[1:4],4),
        ("listed_format_filter_synthetic",8,[(1,0xffffffff)],candidates[1:],7),
        ("type2_minimum_six",8,[(2,6)],[0x1420,0x1018],7),
        ("type5_minimum_one",8,[(5,1)],[0x1710,0x1420],7),
        ("combined_requirements",8,[(2,6),(5,1)],[0x1420],7),
        ("unknown_requirement_nonzero_accepted",8,[(99,0)],candidates,7),
        ("type1_zero_selects_unlisted",8,[(1,0)],[0x1510],7),
    ]:
        yield name,candidates,limit,req,out,queries


def run_layer(elf,qemu,path,case):
    name,formats,limit,req,expected,queries=case
    f=Fixture(elf,"gf_layer_choose_format")
    f.copy_region(*LOCAL_HELPER)
    # Verify the private helper call uses the expected local relative target.
    b=elf.data
    if u16(b,0x10404)>>8!=0xda or u16(b,0x1042c)!=0x0a03:
        raise ValueError("unexpected format helper relative call")
    lit=((0x10404+4)&~3)+(u16(b,0x10404)&255)*4
    if not 0x103c0<=lit<=0x10484 or 0x1042c+4+struct.unpack_from("<i",b,lit)[0]!=LOCAL_HELPER[0]:
        raise ValueError("unexpected format helper target")
    f.words(FMT_LIST,formats)
    f.words(REQS,[v for pair in req for v in pair]+[0,0])
    f.words(FORMATS_OUT,[SENTINEL]*10)
    query=0x400
    f.reserve(query,0x100)
    # Increment count and record last query index; synthetic finite output table.
    ops=[(0,SEQ),0x6102,0x7101,0x2012,0x1052,
         (1,len(formats)),0x3512]
    branch=len(ops)
    # Every op (including literal loads) emits one instruction.
    ops += [0, (0,FMT_LIST),0x6153,0x4108,0x301c,0x6102,0x2612,
            0xe000,0x000b,0x0009]
    fail=len(ops)
    delta=fail-branch-2
    if not -128<=delta<=127:
        raise ValueError("query branch out of range")
    ops[branch]=0x8900|(delta&255)
    ops += [0xe007,0x000b,0x0009]
    emit(f.image,query,query+0xc0,ops)
    f.redirect(*LAYER_CALLS[0],BASE+query)
    f.entry([DEV,FORMATS_OUT,limit,REQS])
    m=f.run(path,qemu)
    eq(m.get(SEQ)[0],queries,name+" query count")
    eq(m.get(RESULT)[0],len(expected),name+" return count")
    eq(m.get(FORMATS_OUT,10),tuple(expected+[SENTINEL]*(10-len(expected))),name+" outputs")
    if queries:
        eq(m.get(SEQ+8)[0],queries-1,name+" last query index")
    return {"case":name,"synthetic_input_formats":[hex(x) for x in formats],
            "requirements":req,"maximum":limit,"query_count":queries,
            "selected_formats":[hex(x) for x in expected],"output_canary_unchanged":True,
            "all_assertions_matched":True}


# Numeric internal mapping outputs observed in the fingerprinted leaf,
# deliberately not named as hardware capabilities or public GF constants.
FORMAT_MAP = {
    0x8:(0x08000000,6),0x808:(0x08000001,0),
    0x1018:(0x18000004,3),
    0x1110:(0x10000003,2),0x1210:(0x10000003,2),0x1310:(0x10000003,2),
    0x1420:(0x20000005,4),
    0x1510:(0x10000002,1),0x1610:(0x10000002,1),0x1710:(0x10000002,1),
    0x01002088:(0x08000000,0x20000),
    0x02002088:(0x08000000,0x20001),
    0x03002088:(0x08000000,0x20002),
}
for group,second in enumerate((0x10001,0x10000,0x10002,0x10003),start=1):
    for prefix in (0x2110,0x2210,0x2310):
        FORMAT_MAP[(group<<24)|prefix]=(0x1040000b+group,second)


def format_cases():
    for fmt,values in sorted(FORMAT_MAP.items()):
        yield fmt,True,True,values
    for fmt in (0,0x9999,0xdeadbeef,0xffffffff):
        yield fmt,True,True,None
    for valid in (True,False):
        fmt=0x1510 if valid else 0xdeadbeef
        for first,second in ((False,True),(True,False),(False,False)):
            yield fmt,first,second,FORMAT_MAP.get(fmt)


def run_format(elf,qemu,path,case):
    fmt,first,second,values=case
    f=Fixture(elf,"_gf_get_disp_format")
    f.words(OUT,[SENTINEL]*4)
    f.entry([fmt,OUT+4 if first else 0,OUT+8 if second else 0,0])
    m=f.run(path,qemu)
    status=0 if values is not None else (2 if first else 0)|(1 if second else 0)
    expected=[SENTINEL,values[0] if first and values else SENTINEL,
              values[1] if second and values else SENTINEL,SENTINEL]
    eq(m.get(RESULT)[0],status,"format lookup status")
    eq(m.get(OUT,4),tuple(expected),"format output and canaries")
    return {"format_word":hex(fmt),"requested_outputs":[first,second],
            "return":status,"translated_words":[hex(x) if x!=SENTINEL else None for x in expected[1:3]],
            "all_assertions_matched":True}


def set_surfaces_cases():
    for a in [(1,0x1510),(0,0x1510),(4,0x1710),(5,0x1420),(2,0xdeadbeef)]:
        yield a


def run_set_surfaces(elf,qemu,path,case):
    count,fmt=case
    f=Fixture(elf,"gf_layer_set_surfaces")
    f.copy_region(*FUNCTIONS["_gf_get_disp_format"])
    f.redirect(*SET_SURFACES_CALL,BASE+FUNCTIONS["_gf_get_disp_format"][0])
    layer=OUT
    surface_list=DATA+0x1800
    surface_ptrs=[DATA+0x400+i*0x180 for i in range(5)]
    f.words(layer+12,[0x10,SENTINEL,SENTINEL]+[SENTINEL]*5+[SENTINEL])
    f.words(surface_list,surface_ptrs)
    for i,p in enumerate(surface_ptrs):
        f.words(p+88,[fmt])
        f.words(p+108,[0x101+i])
    f.entry([layer,surface_list,count,0])
    m=f.run(path,qemu)
    staged=min(max(count,1),4) if fmt in FORMAT_MAP else 0
    if staged:
        eq(m.get(layer+12)[0],0x14,"pending bit set")
        eq(m.get(layer+20)[0],FORMAT_MAP[fmt][1],"staged internal format")
        eq(m.get(layer+24,4),tuple([0x101+i for i in range(staged)]+[SENTINEL]*(4-staged)),"staged IDs")
        eq(m.get(layer+40)[0],staged,"staged surface count")
    else:
        eq(m.get(layer+12,8),(0x10,)+(SENTINEL,)*7,"invalid format leaves fields unchanged")
    eq(m.get(layer+44)[0],SENTINEL,"layer extent canary")
    return {"supplied_count":count,"synthetic_format":hex(fmt),"staged_count":staged,
            "pending_word":hex(m.get(layer+12)[0]),"all_assertions_matched":True}


def update_cases():
    yield 0,0,0
    yield 4,0,0x20
    yield 4,19,0x40
    yield 0x14,-9,0


def run_update(elf,qemu,path,case):
    pending,ret,flags=case
    f=Fixture(elf,"gf_layer_update")
    layer=OUT
    display=DATA+0x200
    f.words(layer,[display,0x51,0,pending])
    f.words(display,[DEV])
    f.words(display+48,[0x35])
    f.words(DEV+0x32c,[0x77])
    f.words(layer+16,[SENTINEL])
    up=f.stub("update",ret,stack=2,read_r7=True)
    err=f.stub("error",-99)
    f.redirect(*UPDATE_CALLS[0],up)
    f.redirect(*UPDATE_CALLS[1],err)
    f.entry([layer,flags,0,0])
    m=f.run(path,qemu)
    expected=[] if not pending else ["update"]+(["error"] if ret else [])
    eq(m.order(),expected,"layer update call order")
    eq(m.get(RESULT)[0],word(ret if pending else 0),"update return")
    eq(m.get(layer+12)[0],0,"pending cleared")
    eq(m.get(layer+16)[0],SENTINEL,"layer extent canary")
    if pending:
        # r7 is a synthetic stack pointer; check pointed-to value separately.
        eq(m.args("update",3),(0x77,0x35,layer+4),"update arguments")
        eq(m.get(m.records["update"]+20,2),(1,flags),"update stack words")
        eq(m.get(m.records["update"]+56)[0],layer+12,"pending pointer forwarded")
    if pending and ret:
        eq(m.args("error",2),(DEV,word(ret)),"update error forwarded")
    return {"initial_pending_word":hex(pending),"synthetic_service_return":ret,
            "flags":hex(flags),"calls":expected,"final_pending_word":0,
            "wrapper_return":word(ret if pending else 0),"all_assertions_matched":True}


def run(library,qemu):
    elf=load_input(library)
    out={"sample":SAMPLES[elf.sha256],"library_sha256":elf.sha256,
         "qemu_version":subprocess.check_output([qemu,"--version"],text=True).splitlines()[0],
         "scope":"synthetic caller-side control flow, no real GF or QNX execution",
         "functions":{},"target_runtime_tested":False,"actual_format_support_tested":False}
    with tempfile.TemporaryDirectory(prefix="r02u-") as tmp:
        path=Path(tmp)/"fixture.elf"
        for name,cases,runner in [
            ("gf_surface_create",create_cases,run_create),
            ("gf_draw_finish",finish_cases,run_finish),
            ("gf_layer_choose_format",layer_cases,run_layer),
            ("_gf_get_disp_format",format_cases,run_format),
            ("gf_layer_set_surfaces",set_surfaces_cases,run_set_surfaces),
            ("gf_layer_update",update_cases,run_update),
        ]:
            off,size=FUNCTIONS[name]
            out["functions"][name]={
                "function_sha256":hashlib.sha256(elf.data[off:off+size]).hexdigest(),
                "cases":[runner(elf,qemu,path,c) for c in cases()]
            }
    out["case_count"]=sum(len(x["cases"]) for x in out["functions"].values())
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("library",type=Path)
    p.add_argument("--qemu",default="qemu-sh4")
    args=p.parse_args()
    try:
        print(json.dumps(run(args.library,args.qemu),indent=2))
    except (AssertionError,ValueError,OSError,RuntimeError,subprocess.SubprocessError) as e:
        p.exit(1,f"Probe failed: {e}\n")


if __name__=="__main__":
    main()
