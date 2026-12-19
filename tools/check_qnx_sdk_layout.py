"""Static minimum inventory for the inspected QNX 6.3.0/Linux GCC 3.3.5 SHLE layout.
No SDK tools are executed. Local paths only. Presence is not proof of license,
toolchain authenticity, successful linking, or target availability.
"""
import argparse
import json
from pathlib import Path
import os

PREFIX="usr/lib/gcc-lib/sh-unknown-nto-qnx6.3.0/3.3.5"
BIN="usr/bin/sh-unknown-nto-qnx6.3.0-"
HOST_EXEC=(BIN+"gcc",BIN+"as",BIN+"ld","usr/bin/ldrel",PREFIX+"/cc1")
HOST_FILES=("etc/qcc/gcc/3.3.5/gcc_ntoshle.conf",PREFIX+"/libgcc.a")
TARGET_FILES=tuple("shle/lib/"+n for n in ("nto.link","crt1.o","crti.o","crtbegin.o",
    "crtend.o","crtn.o","libc.so","libc.so.2","libc.a"))+tuple(
    "usr/include/"+n for n in ("stdint.h","stddef.h","time.h","errno.h","stdio.h",
        "stdlib.h","string.h","memory.h","sys/platform.h"))

def inventory(host,target,qcc):
    missing=[];nonexec=[]
    for root,paths,executable,side in (
      (host,HOST_EXEC,True,"host"),(host,HOST_FILES,False,"host"),
      (target,TARGET_FILES,False,"target")):
        for name in paths:
            p=root/name
            if not p.is_file() or p.stat().st_size==0:missing.append(f"{side}:{name}")
            elif executable and not os.access(p,os.X_OK):nonexec.append(f"{side}:{name}")
    if not qcc.is_file() or qcc.stat().st_size==0:missing.append("host:qcc")
    elif not os.access(qcc,os.X_OK):nonexec.append("host:qcc")
    return {"scope":"minimum inspected SDK layout; no execution",
        "expected_variant":"3.3.5,gcc_ntoshle","required_files":1+len(HOST_EXEC)+len(HOST_FILES)+len(TARGET_FILES),
        "status":"minimum_layout_present" if not missing and not nonexec else "blocked",
        "missing":missing,"not_executable":nonexec}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host",type=Path,required=True);p.add_argument("--target",type=Path,required=True)
    p.add_argument("--qcc",type=Path)
    a=p.parse_args()
    r=inventory(a.host,a.target,a.qcc or a.host/"usr/bin/qcc")
    print(json.dumps(r,indent=2))
    return 0 if r["status"]=="minimum_layout_present" else 2
if __name__=="__main__":raise SystemExit(main())
