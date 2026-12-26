#!/usr/bin/env python3
"""Read-only selected static call-site audit for exact MID reference DSOs.

No code is executed. Verifies reviewed literal-load/relative-call sites against
function extents and local symbols or QNX SysV PLT relocations. No register
maps, hardware sequences, binary bytes, or runtime compatibility claims.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from audit_qnx_imports import Elf
from audit_qnx_shared import compare_direct
from probe_gf_transactions import symbol_extent

DIGESTS={
    "gf":"6434e3742f3fbe524a7a70c0dff40de8f57b8b8ae268b9ed7d97224e190c7f5b",
    "fpga":"fca2552bc036666d3851b99e1efb8fc0375f5b65bb91ba8f2f57bd7c7901feee",
    "ffb":"1f7e761c979adb2dba3214ca24eb46ade4f11e770f6448cf3e024f1b9ac495e9",
    "libc":"3efad924ac6b537a17eb3437aac494a3275bdd05c226e8a12ee7538aa573170e",
}
GF_SITES=[
    ("gf_draw_blit2",0x91f8,0x91fa,"gf_context_set_error"),
    ("gf_draw_blit2",0x9222,0x9224,"gf_context_update"),
    ("gf_draw_blit2",0x9242,0x9244,"_gf_dev_set_error"),
    ("gf_draw_blit2",0x956c,0x956e,"malloc"),
    ("gf_draw_blit2",0x958c,0x958e,"gf_color_translate"),
    ("gf_layer_query_state",0x104ca,0x104cc,"iod_layer_query_state"),
    ("gf_layer_query_state",0x104da,0x104dc,"_gf_dev_set_error"),
]
FPGA_SITES=[
    ("fpga_core_blit2",0x8f6a,0x8f70,"fpga_blitter_set_src_alpha_surface"),
    ("fpga_core_blit2",0x8fbc,0x8fc2,"fpga_blitter_set_src_surface"),
    ("fpga_core_blit2",0x9020,0x9024,"fpga_blitter_set_dst_alpha_surface"),
    ("fpga_core_blit2",0x90b0,0x90b6,"fpga_blitter_set_dst_surface"),
    ("fpga_core_blit1",0x91d8,0x91de,"fpga_blitter_set_src_surface"),
    ("fpga_core_blit1",0x92c0,0x92c4,"fpga_blitter_set_src_alpha_surface"),
    ("fpga_blitter_copy",0x61f8,0x61fa,"fpga_queue_send_commands"),
    ("fpga_blitter_blend",0x6258,0x625a,"fpga_queue_send_commands"),
    ("fpga_blitter_fill",0x6192,0x6194,"fpga_queue_send_commands"),
]


def checked_input(path,role):
    elf=Elf(path)
    if elf.sha256!=DIGESTS[role] or elf.flags!=9:
        raise ValueError("unexpected "+role+" reference fingerprint")
    return elf


def resolve_site(elf,name,load,call,expected):
    start,size=symbol_extent(elf,name)
    b=elf.data
    if not start<=load<call<start+size-2 or call-load>6:
        raise ValueError("call site outside reviewed extent")
    op=struct.unpack_from("<H",b,elf.offset(load,2))[0]
    branch=struct.unpack_from("<H",b,elf.offset(call,2))[0]
    if op>>12!=0xd or branch!=((op&0xf00)|0x0003):
        raise ValueError("expected register-relative branch")
    literal=((load+4)&~3)+(op&255)*4
    if not start<=literal<=start+size-4:
        raise ValueError("literal outside caller")
    target=call+4+struct.unpack_from("<i",b,elf.offset(literal,4))[0]
    if elf.offset(target,12)!=target:
        raise ValueError("unexpected code mapping")
    if b[target:target+8]==bytes.fromhex("01d0ce002b400900"):
        got=elf.one(3)+struct.unpack_from("<I",b,target+8)[0]
        if elf.one(20)!=7 or elf.one(2)%12:
            raise ValueError("unsupported PLT")
        ro=elf.offset(elf.one(23),elf.one(2))
        names=[]
        for p in range(ro,ro+elf.one(2),12):
            dest,info,_=struct.unpack_from("<III",b,p)
            if dest==got and info&255==164:
                names.append(elf.symbols[info>>8]["name"])
        if names!=[expected]:
            raise ValueError("PLT symbol mismatch")
        kind="PLT relocation"
    else:
        if symbol_extent(elf,expected)[0]!=target:
            raise ValueError("local symbol mismatch")
        kind="local symbol"
    return {"caller":name,"callee":expected,"resolution":kind,
            "caller_sha256":hashlib.sha256(b[start:start+size]).hexdigest(),
            "static_site_matched":True}


def run(gf,fpga,ffb,libc):
    libs={role:checked_input(path,role) for role,path in
          (("gf",gf),("fpga",fpga),("ffb",ffb),("libc",libc))}
    # Repeat the previous direct provider check, rather than equating it with
    # runtime loading; some compiler helper names remain ambiguous.
    result=compare_direct(libs["fpga"],[libs["ffb"],libs["libc"]])
    return {
        "scope":"reviewed static call sites only; no FPGA or QNX runtime executed",
        "reference_sha256":{k:v.sha256 for k,v in libs.items()},
        "fpga_direct_dependency_counts":result["counts"],
        "nonunique_imports":[{"name":r["name"],"status":r["status"]} for r in result["requirements"] if r["status"]!="present"],
        "ffb_blend_import":[{"name":r["name"],"status":r["status"],"providers":[c["provider"] for c in r["candidates"]]} for r in result["requirements"] if r["name"]=="ffb_ctx_blend_pixels"],
        "gf_sites":[resolve_site(libs["gf"],*s) for s in GF_SITES],
        "fpga_sites":[resolve_site(libs["fpga"],*s) for s in FPGA_SITES],
        "runtime_dispatch_connection_proven":False,
        "hardware_completion_proven":False,
    }


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("gf","fpga","ffb","libc"):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    try:
        print(json.dumps(run(a.gf,a.fpga,a.ffb,a.libc),indent=2))
    except (OSError,ValueError,struct.error) as exc:
        p.exit(1,f"Audit failed: {exc}\n")


if __name__=="__main__":
    main()
