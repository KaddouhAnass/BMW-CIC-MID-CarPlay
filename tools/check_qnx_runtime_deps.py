"""Static dynamic dependency audit for the standalone QNX SDK 6.3 benchmark.
Inspected SDK declares libc.so.2; reject other needed libraries and RPATH.
No ABI/symbol-version/runtime claim is made.
"""
import argparse
import pathlib
import struct
import sys
from check_qnx_sh4_elf import inspect

def needed(path, *, allow_sh3e=False):
    inspect(path, allow_sh3e=allow_sh3e)
    b=pathlib.Path(path).read_bytes()
    h=struct.unpack_from("<HHIIIIIHHHHHH",b,16)
    phoff,phentsize,phnum=h[4],h[8],h[9]
    loads=[];dyn=None
    for i in range(phnum):
        typ,off,va,pa,fs,ms,flags,align=struct.unpack_from("<IIIIIIII",b,phoff+i*phentsize)
        if typ==1:loads.append((off,va,fs))
        if typ==2:dyn=(off,fs)
    tags={};terminated=False
    for i in range(dyn[0],dyn[0]+dyn[1],8):
        tag,val=struct.unpack_from("<II",b,i)
        if tag==0:terminated=True;break
        tags.setdefault(tag,[]).append(val)
    if not terminated or len(tags.get(5,[]))!=1 or len(tags.get(10,[]))!=1:
        raise ValueError("missing/duplicate dynamic string table or DT_NULL")
    if 15 in tags or 29 in tags:raise ValueError("unexpected RPATH/RUNPATH")
    strva=tags[5][0];size=tags[10][0]
    candidates=[off+strva-va for off,va,fs in loads if va<=strva and strva+size<=va+fs]
    if len(set(candidates))!=1 or not size:raise ValueError("invalid dynamic string table mapping")
    start=candidates[0];raw=b[start:start+size]
    names=[]
    for offset in tags.get(1,[]):
        if offset>=size:raise ValueError("DT_NEEDED outside string table")
        end=raw.find(b"\0",offset)
        if end<=offset:raise ValueError("invalid DT_NEEDED string")
        names.append(raw[offset:end].decode("ascii"))
    return names
def audit(path, *, allow_sh3e=False):
    names=needed(path, allow_sh3e=allow_sh3e)
    if names!=["libc.so.2"]:raise ValueError(f"expected only libc.so.2; actual DT_NEEDED={names!r}")
    return names
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("file",nargs="+");p.add_argument("--allow-sh3e",action="store_true",help="Accept documented legacy QNX -m4 SH3E output");a=p.parse_args()
    for path in a.file:
        try: print(f"PASS: {path}: DT_NEEDED={','.join(audit(path, allow_sh3e=a.allow_sh3e))}; no RPATH/RUNPATH")
        except (OSError,ValueError,struct.error) as e:print(f"FAIL: {path}: {e}",file=sys.stderr);return 1
    return 0
if __name__=="__main__":raise SystemExit(main())
