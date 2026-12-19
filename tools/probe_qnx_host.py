#!/usr/bin/env python3
"""Read-only prerequisites for a licensed QNX 6.3 Linux-host SDK.
No SDK execution by default; the optional qcc listing runs only after
the independent i386 execution and interpreter checks pass.
"""
import argparse
import json
import os
import pathlib
import platform
import struct
import subprocess
import tempfile

# Self-contained Linux ELF32/i386 program: mov eax,1; xor ebx,ebx;
# int 0x80 (exit(0)). It does not use a dynamic loader or perform I/O.
def tiny_i386():
    code = b"\xb8\x01\x00\x00\x00\x31\xdb\xcd\x80"
    base, off = 0x08048000, 84
    size = off + len(code)
    ident = b"\x7fELF\x01\x01\x01" + bytes(9)
    hdr = struct.pack("<HHIIIIIHHHHHH", 2, 3, 1, base+off, 52, 0,
                      0, 52, 32, 1, 0, 0, 0)
    phdr = struct.pack("<IIIIIIII", 1, 0, base, base, size, size, 5, 4096)
    return ident + hdr + phdr + code

def probe_i386():
    if platform.system() != "Linux" or platform.machine() not in (
        "x86_64", "amd64", "i386", "i486", "i586", "i686"
    ):
        return {"status": "skipped", "reason": "requires a Linux x86 host"}
    try:
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)/"exit0-i386"
            p.write_bytes(tiny_i386())
            p.chmod(0o700)
            run = subprocess.run([str(p)], capture_output=True, timeout=5)
            return {"status": "pass" if run.returncode == 0 else "fail",
                    "returncode": run.returncode}
    except OSError as e:
        return {"status": "blocked", "errno": e.errno,
                "reason": os.strerror(e.errno) if e.errno else str(e)}
    except subprocess.TimeoutExpired:
        return {"status": "blocked", "reason": "test timed out"}

def elf_info(p):
    with p.open("rb") as f:
        h=f.read(52)
        if len(h)!=52 or h[:7]!=b"\x7fELF\x01\x01\x01":
            raise ValueError("not ELF32 little-endian")
        fields=struct.unpack_from("<HHIIIIIHHHHHH",h,16)
        if fields[1]!=3 or fields[8]!=32 or not fields[9]:
            # fields[8] is e_phentsize; fields[9] is e_phnum
            raise ValueError("not an i386 ELF with ordinary program headers")
        phoff=fields[4]
        f.seek(phoff)
        table=f.read(fields[8]*fields[9])
        if len(table)!=fields[8]*fields[9]:
            raise ValueError("truncated program headers")
        paths=[]
        for pos in range(0,len(table),32):
            typ,off,va,pa,fs,ms,flags,align=struct.unpack_from("<IIIIIIII",table,pos)
            if typ==3:
                if not 1<=fs<=4096: raise ValueError("bad PT_INTERP length")
                f.seek(off); raw=f.read(fs)
                if len(raw)!=fs or raw[-1:]!=b"\0" or b"\0" in raw[:-1]:
                    raise ValueError("bad PT_INTERP string")
                paths.append(raw[:-1].decode("ascii"))
        if len(paths)!=1: raise ValueError("expected one interpreter")
        return {"machine":"i386","interpreter":paths[0],
                "interpreter_exists":pathlib.Path(paths[0]).is_file()}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--qcc",type=pathlib.Path,help="local licensed SDK qcc path")
    ap.add_argument("--run-qcc",action="store_true",help="explicitly run qcc -V (no target I/O)")
    args=ap.parse_args()
    r={"host_os":platform.system(),"host_machine":platform.machine(),
       "static_i386_exec":probe_i386(),"qcc":None, "status":"blocked"}
    if args.qcc:
        try:
            r["qcc"]=elf_info(args.qcc)
        except (OSError,ValueError,struct.error) as e:
            r["qcc"]={"error":str(e)}
    if r["static_i386_exec"]["status"]=="pass" and r["qcc"] and r["qcc"].get("interpreter_exists"):
        r["status"]="prerequisites_present_not_verified"
        if args.run_qcc:
            try:
                p=subprocess.run([str(args.qcc.resolve()),"-V"],capture_output=True,
                                 text=True,timeout=20)
                out=p.stdout+p.stderr
                r["qcc_listing"]={"returncode":p.returncode,"output":out[:12000],
                                  "mentions_gcc_ntoshle":"gcc_ntoshle" in out}
                # qcc listing output is diagnostic, not proof of compilation.
                if "gcc_ntoshle" in out:
                    r["status"]="variant_listed_native_build_still_required"
                else:
                    r["status"]="blocked"
            except (OSError,subprocess.TimeoutExpired) as e:
                r["qcc_listing"]={"error":str(e)}
                r["status"]="blocked"
    print(json.dumps(r,indent=2))
    return 0 if r["status"]!="blocked" else 2

if __name__=="__main__":
    raise SystemExit(main())
