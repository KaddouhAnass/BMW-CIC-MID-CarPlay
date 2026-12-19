#!/usr/bin/env python3
"""Offline validation of a dynamically linked SH little-endian QNX ELF.
Never runs the file; ABI/runtime compatibility still requires target testing."""
import argparse
import pathlib
import struct
import sys

def inspect(path):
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
    for i in range(phnum):
        typ, off, va, pa, filesz, memsz, pf, align = struct.unpack_from("<IIIIIIII", b, phoff+i*phentsize)
        if typ == 3:
            if filesz == 0 or off + filesz > len(b):
                raise ValueError("invalid PT_INTERP")
            raw = b[off:off+filesz]
            if not raw.endswith(b"\0") or b"\0" in raw[:-1]:
                raise ValueError("invalid interpreter string")
            interp.append(raw[:-1].decode("ascii"))
    if interp != ["/usr/lib/ldqnx.so.2"]:
        raise ValueError("expected QNX dynamic loader /usr/lib/ldqnx.so.2")
    # 0 means unspecified subtype on some ELF producers, not proof of SH4.
    subtype = flags & 0x1f
    if subtype not in (0, 9, 16):
        raise ValueError("unexpected SH subtype flag 0x%x" % subtype)
    return f"PASS: ELF32 LE EM_SH, e_flags=0x{flags:x}, subtype=0x{subtype:x}, interpreter={interp[0]}"

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", nargs="+")
    a = p.parse_args()
    for path in a.file:
        try:
            print(f"{path}: {inspect(path)}")
        except (OSError, ValueError, struct.error) as e:
            print(f"{path}: FAIL: {e}", file=sys.stderr)
            return 1
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
