#!/usr/bin/env python3
"""Offline validation of a dynamically linked SH little-endian QNX ELF.
Never runs the file; ABI/runtime compatibility still requires target testing."""
import argparse
import pathlib
import struct
import sys

def inspect(path, *, allow_sh3e=False):
    b = pathlib.Path(path).read_bytes()
    if len(b) < 52 or b[:7] != b"\x7fELF\x01\x01\x01":
        raise ValueError("not ELF32 little-endian version 1")
    (etype, machine, version, entry, phoff, shoff, flags, ehsize,
     phentsize, phnum, shentsize, shnum, shstrndx) = struct.unpack_from("<HHIIIIIHHHHHH", b, 16)
    if machine != 42 or etype not in (2, 3) or version != 1 or ehsize != 52:
        raise ValueError("not an executable/shared-object SH ELF")
    if phentsize != 32 or phnum == 0 or phoff + phentsize * phnum > len(b):
        raise ValueError("invalid program header bounds")
    interp = []
    load_segments = []
    dynamic_segments = []
    for i in range(phnum):
        typ, off, va, pa, filesz, memsz, pf, align = struct.unpack_from("<IIIIIIII", b, phoff+i*phentsize)
        if typ in (1,2):
            if filesz > memsz or off + filesz > len(b) or va + memsz > 0x100000000:
                raise ValueError("invalid load/dynamic segment bounds")
            if typ == 1:
                load_segments.append((off,va,filesz,memsz,pf))
            else:
                dynamic_segments.append((off,va,filesz,memsz))
        if typ == 3:
            if filesz == 0 or off + filesz > len(b):
                raise ValueError("invalid PT_INTERP")
            raw = b[off:off+filesz]
            if not raw.endswith(b"\0") or b"\0" in raw[:-1]:
                raise ValueError("invalid interpreter string")
            interp.append(raw[:-1].decode("ascii"))
    if not entry or not any(pf & 1 and va <= entry < va + fs
                            for off,va,fs,ms,pf in load_segments):
        raise ValueError("entry point not in a file-backed executable PT_LOAD")
    if len(dynamic_segments)!=1:
        raise ValueError("expected one PT_DYNAMIC")
    do,dv,ds,dm=dynamic_segments[0]
    if ds<8 or ds%8 or not any(
        off<=do and do+ds<=off+fs and va<=dv and dv+dm<=va+ms
        and do-off==dv-va for off,va,fs,ms,pf in load_segments
    ):
        raise ValueError("invalid PT_DYNAMIC mapping")
    if interp != ["/usr/lib/ldqnx.so.2"]:
        raise ValueError("expected QNX dynamic loader /usr/lib/ldqnx.so.2")
    # 0 means unspecified subtype on some ELF producers, not proof of SH4.
    subtype = flags & 0x1f
    # The original QNX 6.3 GCC 3.3.5 -m4 profile can link SH3E-marked
    # output (0x8) when its code/startup only requires an earlier subset.
    # Explicit opt-in only with compiler provenance; this is NOT proof of
    # SH4 execution or target ABI compatibility.
    if subtype not in (0, 9, 16) and not (allow_sh3e and subtype == 8):
        raise ValueError("unexpected SH subtype flag 0x%x" % subtype)
    return f"PASS: ELF32 LE EM_SH, file-backed executable entry=0x{entry:x}, e_flags=0x{flags:x}, subtype=0x{subtype:x}, interpreter={interp[0]}"

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", nargs="+")
    p.add_argument("--allow-sh3e", action="store_true", help="Accept 0x8 only for a documented legacy QNX -m4 build")
    a = p.parse_args()
    for path in a.file:
        try:
            print(f"{path}: {inspect(path, allow_sh3e=a.allow_sh3e)}")
        except (OSError, ValueError, struct.error) as e:
            print(f"{path}: FAIL: {e}", file=sys.stderr)
            return 1
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
