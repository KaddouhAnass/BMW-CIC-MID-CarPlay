#!/usr/bin/env python3
"""R02W: fingerprint-gated SH4 caller-side graphics lifetime observations.

Authorized local reference only. All external calls are synthetic, including
allocation, locking, freeing, mapping, and driver calls. Selected original
function bodies execute inside temporary Linux SH4 fixtures. For global-list
paths only, a checked GOT-base literal is relocated to synthetic data. No
actual QNX runtime, graphics memory, device state or vendor code is distributed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile

from probe_gf_transactions import (
    RECORDS, RECORD_SIZE, call_target,
    BASE, DATA, RW_SIZE, ENTRY, SEQ, RESULT, OUT, DEV, SURFACE, SENTINEL,
    Fixture, symbol_extent, load_input, eq, word, emit, patch32, u32,
)

RX_EXT = 0x14000
CTX = DATA+0x100
CTX2 = DATA+0x240
SURFACE2 = DATA+0xb00
SCRATCH = DATA+0xd00
NEW_SCRATCH = DATA+0xe00
CORE = DATA+0xf00
HEAD = DATA+0x1a00
MUTEX = DATA+0x1a04
GOT = DATA+0x1c00
PALETTE = DATA+0x1b00
PIXELS = DATA+0x1b80
EXTENTS = {
    "gf_context_create": (0x6700,0xa8),
    "gf_context_free": (0x6860,0xf4),
    "gf_context_set_surface": (0x7980,0x194),
    "gf_context_unset_surface": (0x7b20,0x78),
    "gf_surface_attach": (0x12900,0x198),
    "gf_surface_reattach": (0x12aa0,0x10c),
    "gf_surface_get_info": (0x12d40,0x220),
    "gf_surface_free": (0x13020,0x94),
    "_gf_surface_free": (0x12f60,0xac),
    "iod_surface_get_by_sid": (0xf640,0x26c),
    "iod_surface_free": (0xf8c0,0x9c),
}
CALLS = {
    "gf_context_create": [
        ("allocate",0x6718,"calloc"),("init",0x6740,"gf_context_init"),
        ("lock",0x674e,"pthread_mutex_lock"),("unlock",0x676c,"pthread_mutex_unlock")],
    "gf_context_free": [
        ("error",0x6880,"gf_context_set_error"),("free",0x68aa,"free"),
        ("lock",0x68b6,"pthread_mutex_lock"),("unlock",0x6912,"pthread_mutex_unlock"),
        ("free",0x691a,"free")],
    "gf_context_set_surface": [
        ("error",0x79a6,"gf_context_set_error"),("error",0x79da,"gf_context_set_error"),
        ("realloc",0x7a20,"realloc"),("error",0x7a2e,"gf_context_set_error")],
    "gf_context_unset_surface": [("error",0x7b3a,"gf_context_set_error")],
    "gf_surface_attach": [
        ("format",0x1292a,"_gf_get_disp_format"),("error",0x12942,"_gf_dev_set_error"),
        ("core",0x1296c,"_gf_dev_get_corefuncs"),("error",0x12986,"_gf_dev_set_error"),
        ("alloc",0x129a8,0x122c0),("init",0x12a0c,0x123c0),
        ("free",0x12a2a,"free"),("error",0x12a46,"_gf_dev_set_error")],
    "gf_surface_reattach": [("copy",0x12b7a,"memcpy")],
    "gf_surface_get_info": [],
    "gf_surface_free": [
        ("lock",0x13040,"pthread_mutex_lock"),("unlock",0x13082,"pthread_mutex_unlock"),
        ("release",0x1308a,"_gf_surface_free")],
    "iod_surface_get_by_sid": [
        ("memset",0xf66a,"memset"),("message",0xf688,"iod_msg"),
        ("open",0xf716,"shm_open"),("seek",0xf72e,"lseek"),
        ("map",0xf74e,"mmap"),("close",0xf764,"close"),
        ("offset",0xf786,"mem_offset64"),("unmap",0xf798,"munmap")],
    "iod_surface_free": [("unmap",0xf8ea,"munmap"),("free",0xf8fa,"free"),("message",0xf92c,"iod_msg")],
    "_gf_surface_free": [
        ("service_free",0x12f80,"iod_surface_free"),("free",0x12f90,"free"),
        ("lock",0x12f9c,"pthread_mutex_lock"),("unlock",0x12fcc,"pthread_mutex_unlock"),
        ("free",0x12fd4,"free")],
}
GOT_LITERALS={"gf_context_create":0x678c,"gf_context_free":0x6934,"_gf_surface_free":0x12fec}


class MemoryFixture(Fixture):
    """Extended RX envelope, identical synthetic RW addressing to R02U."""
    def __init__(self,elf,name):
        self.elf=elf;self.name=name;self.extent=EXTENTS[name]
        self.image=bytearray(RX_EXT+RW_SIZE)
        self.image[:16]=b"\x7fELF\x01\x01\x01"+bytes(9)
        struct.pack_into("<HHIIIIIHHHHHH",self.image,16,2,42,1,ENTRY,52,0,9,52,32,2,0,0,0)
        struct.pack_into("<8I",self.image,52,1,0,BASE,BASE,RX_EXT,RX_EXT,5,0x1000)
        struct.pack_into("<8I",self.image,84,1,RX_EXT,DATA,DATA,RW_SIZE,RW_SIZE,6,0x1000)
        self.regions=[(0,0x300)];self.records={};self.targets={}
        self.copy_region(*self.extent)
        self.words(SEQ,[0,SENTINEL])
        if name in GOT_LITERALS:
            literal=GOT_LITERALS[name]
            if not self.extent[0]<=literal<=self.extent[0]+self.extent[1]-4:
                raise ValueError("GOT literal outside selected extent")
            if literal+u32(self.image,literal)!=0x19128:
                raise ValueError("unexpected original GOT base")
            patch32(self.image,literal,GOT-(BASE+literal))
            self.words(GOT+0x220,[MUTEX,HEAD])

    def reserve(self,start,size):
        if start<0 or size<=0 or start+size>RX_EXT or any(start<e and s<start+size for s,e in self.regions):
            raise ValueError("overlapping executable regions")
        self.regions.append((start,start+size))

    def words(self,address,values):
        if address<DATA or address+4*len(values)>DATA+RW_SIZE or address%4:
            raise ValueError("invalid synthetic data write")
        for i,v in enumerate(values):
            patch32(self.image,RX_EXT+address-DATA+4*i,v)

    def calls(self,spec):
        """spec[label]=(return, writes-through-registers) or direct shim address."""
        ptrs={}
        for label,v in spec.items():
            ptrs[label]=v if isinstance(v,int) else self.stub(label,v[0],writes=v[1])
        for label,site,target in CALLS[self.name]:
            self.redirect(label,site,target,ptrs[label])

    def output_shim(self,label,retval,operation,stack=0):
        if label in self.records or operation not in ("reply","offset","release_message"):
            raise ValueError("unsupported mapping shim")
        slot=len(self.records)
        if slot>=16 or stack>9:
            raise ValueError("record capacity")
        off=0x400+slot*0x100
        addr=RECORDS+slot*RECORD_SIZE
        self.reserve(off,0x100);self.records[label]=addr
        ops=[(0,addr),(1,SEQ),0x6212,0x7201,0x2122,0x2022,
             0x1041,0x1052,0x1063,0x1074]
        for i in range(stack):
            ops.extend([0x51f0|i,0x1015+i])
        if operation in ("reply","release_message"):
            ops.extend([0x5152,0x101e]) # capture request word at r5+8
        if operation=="reply":
            # Copy 136 synthetic reply bytes to the known caller stack buffer.
            ops.extend([(1,DATA+0x1900),0x6273,0xe322,
                        0x6016,0x2202,0x7204,0x4310,0x8bfa])
        elif operation=="offset":
            ops.extend([(1,DATA+0x19a0),0x6012,0x2702,0x5111,0x1711])
        else:
            ops.extend([0x5153,0x101f]) # capture second request word
        ops.extend([(0,retval),0x000b,0x0009])
        emit(self.image,off,off+0xc0,ops)
        return BASE+off

    def two_frees(self,first_addr,first_label,second_label):
        a=self.stub(first_label,-99)
        b=self.stub(second_label,-98)
        self.reserve(0x300,0x80)
        emit(self.image,0x300,0x360,[(1,first_addr),0x3410,0x8b02,
             (1,a),0x412b,0x0009,(1,b),0x412b,0x0009])
        return BASE+0x300


def ret(v=0,writes=()):
    return v,writes


def ctx_create_cases():
    return [("empty_list",0,CTX,0,0),("prepend_list",CTX2,CTX,0,0),
            ("allocation_failed",CTX2,0,0,0),
            ("lock_error_ignored",CTX2,CTX,19,0),("unlock_error_ignored",CTX2,CTX,0,23)]


def run_ctx_create(e,q,path,c):
    name,head,allocation,lock,unlock=c
    f=MemoryFixture(e,"gf_context_create")
    f.words(OUT,[SENTINEL]*3);f.words(HEAD,[head]);f.words(CTX,[0]*75)
    f.calls(dict(allocate=ret(allocation),init=ret(-99),lock=ret(lock),unlock=ret(unlock)))
    f.entry([OUT])
    m=f.run(path,q)
    order=["allocate","init","lock","unlock"] if allocation else ["allocate"]
    eq(m.order(),order,name+" order")
    eq(m.args("allocate",2),(1,300),"allocation size")
    eq(m.get(RESULT)[0],0 if allocation else 1,"return")
    eq(m.get(OUT,3),(CTX if allocation else SENTINEL,SENTINEL,SENTINEL),"output")
    eq(m.get(HEAD)[0],CTX if allocation else head,"list head")
    if allocation:
        eq(m.args("init",1),(CTX,),"init")
        eq(m.args("lock",1),(MUTEX,),"lock")
        eq(m.args("unlock",1),(MUTEX,),"unlock")
        eq(m.get(CTX)[0],232,"init size")
        eq(m.get(CTX+36)[0],CTX+232,"embedded pointer")
        eq(m.get(CTX+296)[0],head,"next entry")
    return dict(case=name,calls=order,return_status=0 if allocation else 1,
                output_published=bool(allocation),lock_status=lock,unlock_status=unlock,
                all_assertions_matched=True)


def ctx_free_cases():
    return [("locked_context",-1,CTX,0,0),("head_no_scratch",0,CTX,0,0),
            ("head_with_scratch",0,CTX,SCRATCH,0),("second_item",0,CTX2,SCRATCH,0),
            ("not_registered",0,0,0,0),("lock_error_ignored",0,CTX,0,19)]


def run_ctx_free(e,q,path,c):
    name,lockword,head,scratch,lockret=c
    f=MemoryFixture(e,"gf_context_free")
    f.words(CTX+244,[lockword]);f.words(CTX+92,[scratch]);f.words(HEAD,[head])
    f.words(CTX+296,[CTX2 if head==CTX else 0])
    f.words(CTX2+296,[CTX if head==CTX2 else 0])
    free=f.two_frees(SCRATCH,"scratch_free","ctx_free")
    f.calls(dict(error=ret(-99),free=free,lock=ret(lockret),unlock=ret()))
    f.entry([CTX]);m=f.run(path,q)
    if lockword<0:
        order=["error"];newhead=head;eq(m.args("error",2),(CTX,8),"locked error")
    else:
        order=(["scratch_free"] if scratch else [])+["lock","unlock","ctx_free"]
        newhead=CTX2 if head==CTX else head
        if scratch:eq(m.args("scratch_free",1),(SCRATCH,),"scratch free")
        eq(m.args("ctx_free",1),(CTX,),"free")
        eq(m.args("lock",1),(MUTEX,),"lock")
        eq(m.args("unlock",1),(MUTEX,),"unlock")
        if head==CTX2:eq(m.get(CTX2+296)[0],0,"predecessor link")
    eq(m.order(),order,name+" order");eq(m.get(HEAD)[0],newhead,"head")
    return dict(case=name,calls=order,local_free_called="ctx_free" in order,
                lock_status=lockret,all_assertions_matched=True)


def set_cases():
    d=dict(locked=0,old=0,core=CORE,oldcore=CORE,oldflags=0,flags=0,width=800,height=480,
           size=0,realloc=NEW_SCRATCH,word4=0x01000000,pitch=1600)
    for c in [
        dict(name="initial_binding"),dict(name="locked",locked=-1),
        dict(name="same_surface_no_revalidation",old=SURFACE,core=0),
        dict(name="missing_core",core=0),dict(name="scratch_already_large",size=2000),
        dict(name="realloc_fails",realloc=0,old=SURFACE2),
        dict(name="same_driver_switch",old=SURFACE2,size=2000),
        dict(name="different_device_switch",old=SURFACE2,oldcore=CORE+4,size=2000),
        dict(name="changed_flag_switch",old=SURFACE2,oldflags=32,size=2000),
        dict(name="zero_geometry",width=0,height=0,size=2000),
        dict(name="undersized_pitch_not_checked",pitch=2,size=2000),
        dict(name="double_scratch_multiplier",word4=0x09000000),
    ]: yield d|c


def run_set(e,q,path,c):
    f=MemoryFixture(e,"gf_context_set_surface")
    f.words(CTX+244,[c["locked"]]);f.words(CTX+276,[c["old"]])
    f.words(CTX+240,[0xff]);f.words(CTX+244,[c["locked"]])
    f.words(CTX+92,[SCRATCH,c["size"]])
    f.words(SURFACE+4,[c["word4"]]);f.words(SURFACE+24,[c["pitch"],c["flags"],c["width"],c["height"]])
    f.words(SURFACE+92,[DEV,c["core"],0x12345])
    f.words(SURFACE2+28,[c["oldflags"]]);f.words(SURFACE2+92,[DEV if c["oldcore"]==CORE else DEV+4,c["oldcore"]])
    f.words(DEV+44,[0x1234])
    f.words(CTX+4,[SENTINEL]*3);f.words(CTX+28,[SENTINEL]*2)
    f.words(CTX+88,[SENTINEL]);f.words(CTX+280,[SENTINEL]*4)
    f.calls(dict(error=ret(-99),realloc=ret(c["realloc"])))
    f.entry([CTX,SURFACE]);m=f.run(path,q)
    order=[];status=0
    same=c["old"]==SURFACE
    need=word(((word(c["word4"]+0x07000000))>>27)*c["width"])
    if c["locked"]<0:status=8;order=["error"]
    elif same:pass
    elif not c["core"]:status=7;order=["error"]
    elif need>c["size"]:
        order=["realloc"]
        if not c["realloc"]:status=1;order+=["error"]
    eq(m.order(),order,c["name"]+" order")
    eq(m.get(RESULT)[0],status,"result")
    if "realloc" in order:eq(m.args("realloc",2),(SCRATCH,need),"scratch request")
    if status:eq(m.args("error",2),(CTX,status),"error args")
    if status or same:
        eq(m.get(CTX+276)[0],c["old"],"unchanged binding")
        eq(m.get(CTX+4,3),(SENTINEL,)*3,"unchanged fields")
    else:
        eq(m.get(CTX+276)[0],SURFACE,"bound surface")
        eq(m.get(CTX+88)[0],SURFACE,"second surface field")
        eq(m.get(CTX+4,3),(DEV+40,0x1234,c["core"]),"cached fields")
        eq(m.get(CTX+28,2),(0x12345,DEV+0x190),"cached fields")
        eq(m.get(CTX+280,4),(0,0,word(c["width"]-1),word(c["height"]-1)),"clip extents")
        eq(m.get(CTX+240)[0],0xfc,"flags clear low bits")
        dirty=0x207 if c["old"] and c["oldcore"]==CORE and (c["oldflags"]&32)==(c["flags"]&32) else 0x1000
        eq(m.get(CTX+244)[0],dirty,"dirty state word")
        eq(m.get(CTX+92,2),(NEW_SCRATCH,need) if "realloc" in order else (SCRATCH,c["size"]),"scratch fields")
    return dict(case=c["name"],calls=order,return_status=status,
                scratch_request=need if "realloc" in order else None,
                binding_changed=not(status or same),all_assertions_matched=True)


def unset_cases():
    return [("bound",SURFACE,0),("already_unbound",0,0),("locked",SURFACE,-1)]


def run_unset(e,q,path,c):
    name,old,lock=c
    f=MemoryFixture(e,"gf_context_unset_surface")
    f.words(CTX+244,[lock]);f.words(CTX+276,[old])
    f.words(CTX+4,[SENTINEL]*3);f.words(CTX+28,[SENTINEL]*2);f.words(CTX+88,[SENTINEL])
    f.calls(dict(error=ret(-99)));f.entry([CTX]);m=f.run(path,q)
    status=8 if lock<0 else 0
    eq(m.order(),["error"] if status else [],"unset order")
    eq(m.get(RESULT)[0],status,"unset result")
    if status:eq(m.args("error",2),(CTX,8),"unset error")
    eq(m.get(CTX+276)[0],old if status else 0,"binding")
    eq(m.get(CTX+4,3),(0,)*3 if old and not status else (SENTINEL,)*3,"cached fields")
    eq(m.get(CTX+28,2),(0,)*2 if old and not status else (SENTINEL,)*2,"cached fields")
    eq(m.get(CTX+88)[0],0 if old and not status else SENTINEL,"other binding")
    return dict(case=name,return_status=status,cached_fields_cleared=bool(old and not status),
                all_assertions_matched=True)


def attach_cases():
    d=dict(width=800,height=480,pitch=1664,fmt=0x1510,addr=PIXELS,flags=0,
           format_error=0,core_error=0,alloc=SURFACE,init=0)
    for c in [
        dict(name="padded"),dict(name="tight",pitch=1600),dict(name="too_small_pitch",pitch=2),
        dict(name="zero_geometry",width=0,height=0),dict(name="null_pointer",addr=0),
        dict(name="negative_pitch",pitch=-2),dict(name="format_rejected",format_error=1),
        dict(name="both_format_bits",fmt=0x1710),dict(name="optional_core_failure",core_error=23),
        dict(name="required_core_failure",core_error=23,flags=1),
        dict(name="alloc_failed",alloc=0),dict(name="init_failed",init=19),
    ]:yield d|c


def run_attach(e,q,path,c):
    f=MemoryFixture(e,"gf_surface_attach")
    f.words(OUT,[SENTINEL]*3);f.words(SURFACE,[SENTINEL]*40)
    f.calls(dict(format=ret(c["format_error"],((5,0x42),)),
                 core=ret(c["core_error"],((6,0x12345),(7,0x45678))),
                 alloc=ret(c["alloc"]),init=ret(c["init"]),free=ret(-99),error=ret(-99)))
    f.entry([OUT,DEV,c["width"],c["height"]],[c["pitch"],c["fmt"],PALETTE,c["addr"],c["flags"]])
    m=f.run(path,q)
    order=["format"];status=0
    if c["format_error"] or c["fmt"]&0x300==0x300:status=7
    else:
        order+=["core"]
        if c["core_error"] and c["flags"]&1:status=c["core_error"]
        else:
            order+=["alloc"]
            if not c["alloc"]:status=1
            else:
                order+=["init"]
                if c["init"]:status=1;order+=["free"]
    if status:order+=["error"]
    eq(m.order(),order,c["name"]+" order")
    eq(m.get(RESULT)[0],status,"attach return")
    eq(m.get(OUT,3),(SURFACE if not status else SENTINEL,SENTINEL,SENTINEL),"output")
    if "core" in order:eq(m.args("core",2),(DEV,0x42),"core args")
    if "alloc" in order:eq(m.args("alloc",1),(PALETTE,),"palette")
    if "init" in order:eq(m.args("init",2),(DEV,SURFACE),"init")
    if "free" in order:eq(m.args("free",1),(SURFACE,),"free")
    if status:eq(m.args("error",2),(DEV,status),"error")
    else:
        eq(m.get(SURFACE+12)[0],word(c["addr"]),"address stored")
        eq(m.get(SURFACE+24,4),(word(c["pitch"]),0x10006|(0x1000 if c["fmt"]&0x300==0x200 else 0),c["width"],c["height"]),"geometry stored")
        eq(m.get(SURFACE+88)[0],c["fmt"],"format")
        eq(m.get(SURFACE+108)[0],0xffffffff,"id sentinel")
    return dict(case=c["name"],calls=order,return_status=status,
                requested_pitch=c["pitch"],pointer_nonzero=bool(c["addr"]),
                output_published=not status,all_assertions_matched=True)


def reattach_cases():
    d=dict(width=800,height=480,pitch=1728,addr=PIXELS,palette=0,plen=3,pdata=0x12345)
    for c in [dict(name="padded"),dict(name="null_and_zero",width=0,height=0,pitch=0,addr=0),
              dict(name="negative_pitch",pitch=-1),dict(name="palette_valid",palette=PALETTE),
              dict(name="palette_size_mismatch",palette=PALETTE,plen=4),
              dict(name="palette_null_data",palette=PALETTE,pdata=0)]:
        yield d|c


def run_reattach(e,q,path,c):
    f=MemoryFixture(e,"gf_surface_reattach")
    f.words(SURFACE+12,[SENTINEL]);f.words(SURFACE+24,[SENTINEL]);f.words(SURFACE+32,[SENTINEL,SENTINEL])
    f.words(SURFACE+44,[3]);f.words(PALETTE,[c["plen"],c["pdata"]])
    f.calls(dict(copy=ret(0)));f.entry([SURFACE,c["width"],c["height"],c["pitch"]],[c["palette"],c["addr"]])
    m=f.run(path,q)
    status=7 if c["palette"] and (c["plen"]!=3 or not c["pdata"]) else 0
    order=["copy"] if c["palette"] and not status else []
    eq(m.order(),order,c["name"]+" order");eq(m.get(RESULT)[0],status,"reattach return")
    if order:eq(m.args("copy",3),(SURFACE+144,c["pdata"],12),"palette copy")
    eq(m.get(SURFACE+12)[0],SENTINEL if status else c["addr"],"pointer")
    eq(m.get(SURFACE+24)[0],SENTINEL if status else word(c["pitch"]),"pitch")
    eq(m.get(SURFACE+32,2),(SENTINEL,SENTINEL) if status else (c["width"],c["height"]),"geometry")
    return dict(case=c["name"],calls=order,return_status=status,geometry_replaced=not status,
                all_assertions_matched=True)


def info_cases():
    d=dict(width=800,height=480,pitch=1664,addr=PIXELS,flags=0x20,core=CORE,fmt=0x1510,unaligned=False)
    for c in [dict(name="padded"),dict(name="tight",pitch=1600),
              dict(name="invalid_pitch_returned",pitch=-1),dict(name="zero_geometry",width=0,height=0),
              dict(name="null_address",addr=0),dict(name="core_absent_bit_cleared",core=0),
              dict(name="palette",fmt=0x0808),dict(name="unaligned_output",unaligned=True),
              dict(name="mixed_flags",flags=0xf0,core=0)]:
        yield d|c


def run_info(e,q,path,c):
    f=MemoryFixture(e,"gf_surface_get_info")
    f.words(OUT,[SENTINEL]*20)
    for off,v in [(108,11),(32,c["width"]),(36,c["height"]),(88,c["fmt"]),(24,c["pitch"]),
                 (12,c["addr"]),(16,0x89abcdef),(20,0x01234567),(28,c["flags"]),(44,3),(96,c["core"])]:
        f.words(SURFACE+off,[v])
    out=OUT+4+int(c["unaligned"])
    f.entry([SURFACE,out]);m=f.run(path,q)
    eq(m.order(),[],"no external calls");eq(m.get(RESULT)[0],out,"returned output pointer")
    vals=[11,c["width"],c["height"],c["fmt"],word(c["pitch"]),c["addr"],0x89abcdef,0x01234567,
          3 if c["fmt"]&0x800 else 0,SURFACE+144 if c["fmt"]&0x800 else 0,
          c["flags"] if c["core"] else c["flags"]&~0x20]
    expected=bytearray([0xa5]*80)
    struct.pack_into("<11I",expected,out-OUT,*vals)
    eq(m.data[OUT-DATA:OUT-DATA+80],bytes(expected),"surface info and canaries")
    return dict(case=c["name"],pitch_word=hex(word(c["pitch"])),reported_flags=hex(vals[-1]),
                pointer_nonzero=bool(c["addr"]),reported_byte_count=44,
                all_assertions_matched=True)


def free_wrapper_cases():
    return [("head",0,False),("middle",0,True),("lock_failure",19,False)]


def run_free_wrapper(e,q,path,c):
    name,lock,prev=c
    f=MemoryFixture(e,"gf_surface_free")
    f.words(SURFACE+92,[DEV]);f.words(SURFACE+132,[SURFACE2,CTX if prev else 0])
    f.words(DEV+0x304,[CTX if prev else SURFACE]);f.words(CTX+132,[SURFACE])
    f.words(SURFACE2+136,[SURFACE])
    f.calls(dict(lock=ret(lock),unlock=ret(),release=ret()))
    f.entry([SURFACE]);m=f.run(path,q)
    order=["lock"] if lock else ["lock","unlock","release"]
    eq(m.order(),order,"surface release order")
    eq(m.args("lock",1),(DEV+0x344,),"dev lock")
    if not lock:
        eq(m.args("unlock",1),(DEV+0x344,),"dev unlock")
        eq(m.args("release",1),(SURFACE,),"release")
        eq(m.get(DEV+0x304)[0],CTX if prev else SURFACE2,"head")
        eq(m.get(SURFACE2+136)[0],CTX if prev else 0,"next predecessor")
        if prev:eq(m.get(CTX+132)[0],SURFACE2,"prev next")
    else:eq(m.get(DEV+0x304)[0],SURFACE,"head unchanged")
    return dict(case=name,calls=order,release_called=not lock,all_assertions_matched=True)


def free_inner_cases():
    return [("one_bound_context",0,0,False),("two_bound_contexts",0,SCRATCH,True),
            ("service_failure_still_frees",23,SCRATCH,True)]


def run_free_inner(e,q,path,c):
    name,service,aux,both=c
    f=MemoryFixture(e,"_gf_surface_free")
    f.words(SURFACE+92,[DEV]);f.words(DEV+0x32c,[0x77]);f.words(SURFACE+128,[aux])
    f.words(HEAD,[CTX]);f.words(CTX+296,[CTX2]);f.words(CTX2+296,[0])
    f.words(CTX+276,[SURFACE]);f.words(CTX2+276,[SURFACE if both else SURFACE2])
    for ctx in (CTX,CTX2):
        f.words(ctx+4,[SENTINEL]*3);f.words(ctx+28,[SENTINEL]*2)
        f.words(ctx+88,[SURFACE])
    free=f.two_frees(SCRATCH,"aux_free","surface_free")
    f.calls(dict(service_free=ret(service),free=free,lock=ret(),unlock=ret()))
    f.entry([SURFACE]);m=f.run(path,q)
    order=["service_free"]+(["aux_free"] if aux else [])+["lock","unlock","surface_free"]
    eq(m.order(),order,name+" order")
    eq(m.args("service_free",3),(0x77,SURFACE,0),"service release")
    if aux:eq(m.args("aux_free",1),(SCRATCH,),"aux")
    eq(m.args("surface_free",1),(SURFACE,),"local release")
    eq(m.get(CTX+276)[0],0,"primary context cleared")
    eq(m.get(CTX2+276)[0],0 if both else SURFACE2,"other context")
    for ctx in (CTX,CTX2):
        eq(m.get(ctx+4,3),(SENTINEL,)*3,"cached fields left intact")
        eq(m.get(ctx+28,2),(SENTINEL,)*2,"cached fields left intact")
        eq(m.get(ctx+88)[0],SURFACE,"secondary binding left intact")
    return dict(case=name,calls=order,synthetic_service_return=service,
                main_binding_cleared=True,other_cached_fields_left_intact=True,
                all_assertions_matched=True)


MAP_BASE=0x10000000

def sid_cases():
    d=dict(type=2,msg=0,fd=5,length=900000,mapped=MAP_BASE,offset=0,physical=0x12345000,
           high=1,alignment=4096,pitch=1664,width=800,height=480,close=0)
    for c in [
        dict(name="shared_mapping_aligned"),dict(name="alignment_adjusted",physical=0x12345003),
        dict(name="small_pitch_forwarded",pitch=2),dict(name="zero_dimensions_forwarded",width=0,height=0),
        dict(name="short_mapping_forwarded",length=1,physical=0x12345003),
        dict(name="message_failed",msg=23),dict(name="type1_no_mapping",type=1),
        dict(name="unknown_type_no_mapping",type=3),dict(name="open_failed",fd=-1),
        dict(name="mapping_failed",mapped=-1),dict(name="negative_length_forwarded",length=-1,mapped=-1),
        dict(name="physical_query_failed",offset=-1),dict(name="close_failed_ignored",close=19),
    ]:yield d|c


def run_sid(e,q,path,c):
    f=MemoryFixture(e,"iod_surface_get_by_sid")
    f.words(SURFACE,[SENTINEL]*40);f.words(DEV+0x32c,[0x77])
    reply=[0]*34
    reply[0]=c["type"]
    reply[10]=c["alignment"];reply[11]=c["pitch"];reply[12]=0x123
    reply[13]=3;reply[14]=0x10;reply[15]=0x01000000
    reply[16]=c["width"];reply[17]=c["height"]
    f.words(DATA+0x1900,reply);f.words(DATA+0x19a0,[c["physical"],c["high"]])
    f.calls(dict(memset=ret(),message=f.output_shim("message",c["msg"],"reply",2),
                 open=ret(c["fd"]),seek=ret(c["length"]),
                 map=f.stub("map",c["mapped"],stack=2),close=ret(c["close"]),
                 offset=f.output_shim("offset",c["offset"],"offset",1),unmap=ret(-99)))
    f.entry([DEV,SURFACE,0x456]);m=f.run(path,q)
    order=["memset","message"];status=c["msg"];published=False;adjustment=None
    if not status and c["type"]==2:
        order+=["open"]
        if c["fd"]==-1:status=4
        else:
            order+=["seek","map","close"]
            if c["mapped"]==-1:status=4
            else:
                order+=["offset"]
                if c["offset"]==-1:status=4;order+=["unmap"]
                else:published=True
    eq(m.order(),order,c["name"]+" order");eq(m.get(RESULT)[0],status,"mapping return")
    eq(m.args("memset",3)[1:],(0,1548),"request init")
    eq(m.args("message",3)[0],0x77,"message service")
    eq(m.get(f.records["message"]+56)[0],0x456,"SID request")
    if "map" in order:
        eq(m.args("map",6),(0,word(c["length"]),3,0x11,word(c["fd"]),0),"mapping args")
        eq(m.args("close",1),(word(c["fd"]),),"close")
    if "offset" in order:eq(m.args("offset",3),(word(c["mapped"]),0xffffffff,1),"offset query")
    if "unmap" in order:eq(m.args("unmap",2),(word(c["mapped"]),word(c["length"])),"unmap after failure")
    if published:
        adjustment=(-c["physical"])&(c["alignment"]-1)
        physical=(c["high"]<<32)+c["physical"]+adjustment
        eq(m.get(SURFACE+12,3),(word(c["mapped"]+adjustment),word(physical),word(physical>>32)),"adjusted address")
        eq(m.get(SURFACE+24,4),(c["pitch"],0x123,c["width"],c["height"]),"reported geometry")
        eq(m.get(SURFACE+112)[0],c["mapped"],"original map base")
        eq(m.get(SURFACE+120)[0],word(c["length"]),"original length")
    elif not c["msg"] and c["type"]==1:
        eq(m.get(SURFACE+28)[0],0x10000,"type1 flag")
        eq(m.get(SURFACE+12)[0],SENTINEL,"type1 address untouched")
    elif "map" not in order:
        eq(m.get(SURFACE,40),(SENTINEL,)*40,"no mapping outputs")
    else:
        eq(m.get(SURFACE+12)[0],SENTINEL,"failed map address not published")
        eq(m.get(SURFACE+112)[0],word(c["mapped"]),"attempted base retained")
    return dict(case=c["name"],calls=order,return_status=status,
                mock_mapping_fields_published=published,alignment_adjustment=adjustment,
                mapping_length=c["length"] if "map" in order else None,
                all_assertions_matched=True)


def iod_free_cases():
    return [("mapped_and_aux",MAP_BASE,SCRATCH,11,0,0),
            ("unmap_error_ignored",MAP_BASE,0,11,19,0),
            ("service_failure",MAP_BASE,0,11,0,23),
            ("no_service_id",MAP_BASE,0,-1,19,0),
            ("no_mapping",0,0,11,0,0)]


def run_iod_free(e,q,path,c):
    name,base,aux,sid,unmap,service=c
    f=MemoryFixture(e,"iod_surface_free")
    f.words(SURFACE+108,[sid,base,aux,900000])
    f.calls(dict(unmap=ret(unmap),free=ret(-99),
                 message=f.output_shim("message",service,"release_message",2)))
    f.entry([0x77,SURFACE,0]);m=f.run(path,q)
    order=(["unmap"] if base else [])+(["free"] if aux else [])+(["message"] if sid!=-1 else [])
    eq(m.order(),order,name+" order")
    eq(m.get(RESULT)[0],service if sid!=-1 else 0,"release status")
    if base:eq(m.args("unmap",2),(base,900000),"unmap extent")
    if aux:eq(m.args("free",1),(aux,),"aux free")
    if sid!=-1:
        eq(m.args("message",1),(0x77,),"service token")
        eq(m.get(f.records["message"]+56,2),(sid,0),"release fields")
    return dict(case=name,calls=order,return_status=service if sid!=-1 else 0,
                mock_unmap_return=unmap,all_assertions_matched=True)


# The direct allocation path is static-only: verify reviewed edges without
# executing the QNX service, memory object, physical-address or offset calls.
STATIC_SITES=(
    ("iod_surface_alloc",0xf1ba,"_gf_get_disp_format"),
    ("iod_surface_alloc",0xf22a,"iod_msg"),("iod_surface_alloc",0xf2b0,"iod_msg"),
    ("iod_surface_alloc",0xf38a,"shm_open"),("iod_surface_alloc",0xf3a2,"lseek"),
    ("iod_surface_alloc",0xf3c2,"mmap"),("iod_surface_alloc",0xf3d8,"close"),
    ("iod_surface_alloc",0xf3fa,"mem_offset64"),("iod_surface_alloc",0xf40c,"munmap"),
    ("iod_surface_alloc",0xf536,"mmap"),("iod_surface_alloc",0xf568,"malloc"),
    ("iod_surface_alloc",0xf5bc,"mem_offset64"),
    ("gf_surface_attach_by_sid",0x12be4,"calloc"),("gf_surface_attach_by_sid",0x12bf6,"iod_surface_get_by_sid"),
    ("gf_surface_attach_by_sid",0x12c0c,"_gf_dev_get_corefuncs"),("gf_surface_attach_by_sid",0x12c42,0x123c0),
    ("gf_surface_attach_by_sid",0x12c4e,"_gf_get_format"),("gf_surface_attach_by_sid",0x12cc2,"free"),
    ("gf_surface_attach_by_sid",0x12ce6,"_gf_dev_set_error"),
)

def mapping_static(elf):
    rows=[]
    for caller,site,callee in STATIC_SITES:
        ext=symbol_extent(elf,caller);call_target(elf,site,callee,ext)
        rows.append(dict(caller=caller,callee=callee if isinstance(callee,str) else "private initializer",
                         site_matched=True,
                         caller_sha256=hashlib.sha256(elf.data[ext[0]:ext[0]+ext[1]]).hexdigest()))
    return rows


MATRIX=[
    ("gf_context_create",ctx_create_cases,run_ctx_create),("gf_context_free",ctx_free_cases,run_ctx_free),
    ("gf_context_set_surface",set_cases,run_set),("gf_context_unset_surface",unset_cases,run_unset),
    ("gf_surface_attach",attach_cases,run_attach),("gf_surface_reattach",reattach_cases,run_reattach),
    ("gf_surface_get_info",info_cases,run_info),("gf_surface_free",free_wrapper_cases,run_free_wrapper),
    ("_gf_surface_free",free_inner_cases,run_free_inner),
    ("iod_surface_get_by_sid",sid_cases,run_sid),("iod_surface_free",iod_free_cases,run_iod_free),
]


def run(library,qemu):
    elf=load_input(library)
    for name,ext in EXTENTS.items():eq(symbol_extent(elf,name),ext,"function extent")
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"fixture.elf";functions={}
        for name,cases,runner in MATRIX:
            off,size=EXTENTS[name]
            functions[name]=dict(function_sha256=hashlib.sha256(elf.data[off:off+size]).hexdigest(),
                                 cases=[runner(elf,qemu,path,c) for c in cases()])
    return dict(scope="isolated SH4 caller-side; synthetic allocator, locks, services, buffers",
                library_sha256=elf.sha256,
                qemu_version=subprocess.check_output([qemu,"--version"],text=True).splitlines()[0],
                functions=functions,case_count=sum(len(v["cases"]) for v in functions.values()),
                static_mapping_sites=mapping_static(elf),real_mapping_proven=False,actual_driver_lifetime_proven=False,
                target_runtime_tested=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("library",type=Path);p.add_argument("--qemu",default="qemu-sh4")
    a=p.parse_args()
    try:print(json.dumps(run(a.library,a.qemu),indent=2))
    except (ValueError,RuntimeError,OSError,struct.error,subprocess.SubprocessError) as exc:
        p.exit(1,f"Probe failed: {exc}\n")

if __name__=="__main__":main()
