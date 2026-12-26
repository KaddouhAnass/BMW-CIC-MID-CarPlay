#!/usr/bin/env python3
"""Offline leaf-function ABI probe for two fingerprinted CIC GF libraries.

Requires a lawfully obtained local library and QEMU SH4 Linux user emulation.
No firmware bytes are embedded in this script. The temporary ELF executes only
gf_surface_get_info against synthetic memory; it has no QNX services, physical
device access, or graphics driver. Never run the fixture on a head unit.
"""
import argparse
import hashlib
import json
import pathlib
import struct
import subprocess
import tempfile

SAMPLES = {
    "6434e3742f3fbe524a7a70c0dff40de8f57b8b8ae268b9ed7d97224e190c7f5b": "MID reference",
    "d963af0f80995cded6a050275b9df06bd1e0f77c56f26bbe177bf7b37a10294a": "HIGH same-revision reference",
}
FUNC_OFFSET = 0x12D40
FUNC_SIZE = 544
EXEC = 0x10000
ENTRY = EXEC + 0x100
FUNC = EXEC + 0x400
DATA = 0x20000
SURFACE = DATA
OUT = DATA + 0x100
RESULT = OUT + 64


def make_fixture(fn, fmt, flags):
    """Build an SH4 ELF with separate RX/RW segments and a Linux stdout/exit shim."""
    elf = bytearray(0x1200)
    elf[:16] = b"\x7fELF\x01\x01\x01" + bytes(9)
    struct.pack_into("<HHIIIIIHHHHHH", elf, 16, 2, 42, 1, ENTRY,
                     52, 0, 9, 52, 32, 2, 0, 0, 0)
    struct.pack_into("<8I", elf, 52, 1, 0, EXEC, EXEC, 0x1000, 0x1000, 5, 0x1000)
    struct.pack_into("<8I", elf, 84, 1, 0x1000, DATA, DATA, 0x200, 0x200, 6, 0x1000)
    code = []
    literals = [SURFACE, OUT, FUNC, RESULT, OUT]
    pos, pool = 0x100, 0x180

    def load(n, idx):
        pc = EXEC + pos + 2 * len(code)
        delta = EXEC + pool + idx * 4 - ((pc + 4) & ~3)
        if not (0 <= delta <= 1020 and delta % 4 == 0):
            raise ValueError("literal pool out of range")
        code.append(0xD000 | (n << 8) | (delta // 4))

    load(4, 0)
    load(5, 1)
    load(1, 2)
    code.extend([0x410B, 9])  # jsr @r1; nop
    load(1, 3)
    code.append(0x2102)  # save returned r0 separately
    code.extend([0xE304, 0xE401])  # Linux SH write syscall; stdout
    load(5, 4)
    code.extend([0xE644, 0xC313, 0xE301, 0xE400, 0xC311])  # write 68 bytes; exit 0
    for idx, op in enumerate(code):
        struct.pack_into("<H", elf, pos + 2 * idx, op)
    for idx, value in enumerate(literals):
        struct.pack_into("<I", elf, pool + 4 * idx, value)
    elf[0x400:0x400 + len(fn)] = fn
    elf[0x1000:] = bytes([0xA5]) * 0x200
    fields = {108: 11, 32: 800, 36: 480, 88: fmt, 24: 1600,
              12: 0x12345678, 16: 0x89ABCDEF, 20: 0x01234567,
              28: flags, 44: 3, 144: 0x11223344}
    for offset, value in fields.items():
        struct.pack_into("<I", elf, 0x1000 + offset, value)
    return elf


def run(library, qemu):
    lib = library.read_bytes()
    digest = hashlib.sha256(lib).hexdigest()
    if digest not in SAMPLES:
        raise ValueError("Unknown library fingerprint. Refusing to execute an arbitrary input.")
    if lib[:7] != b"\x7fELF\x01\x01\x01" or struct.unpack_from("<H", lib, 18)[0] != 42:
        raise ValueError("Expected ELF32 little-endian SH")
    phoff = struct.unpack_from("<I", lib, 28)[0]
    if struct.unpack_from("<III", lib, phoff) != (1, 0, 0):
        raise ValueError("Unexpected first PT_LOAD mapping")
    fn = lib[FUNC_OFFSET:FUNC_OFFSET + FUNC_SIZE]
    if len(fn) != FUNC_SIZE:
        raise ValueError("Truncated function")
    records = []
    with tempfile.TemporaryDirectory(prefix="cic-gf-probe-") as tmp:
        path = pathlib.Path(tmp) / "surface_fixture.elf"
        for fmt in (0x1510, 0x0808):
            for flags in (0, 0x90):
                path.write_bytes(make_fixture(fn, fmt, flags))
                path.chmod(0o700)
                r = subprocess.run([qemu, str(path)], capture_output=True, timeout=10)
                if r.returncode or len(r.stdout) != 68:
                    raise RuntimeError(f"QEMU failed: exit={r.returncode}; output={len(r.stdout)}")
                vals = struct.unpack("<17I", r.stdout)
                expected_palette = (3, SURFACE + 144) if fmt == 0x0808 else (0, 0)
                if vals[:8] != (11, 800, 480, fmt, 1600, 0x12345678, 0x89ABCDEF, 0x01234567):
                    raise RuntimeError("Unexpected surface output layout")
                if vals[8:10] != expected_palette or vals[10] != flags:
                    raise RuntimeError("Unexpected palette or flags")
                if vals[11:16] != (0xA5A5A5A5,) * 5 or vals[16] != OUT:
                    raise RuntimeError("Unexpected output extent or return pointer")
                records.append({"format": hex(fmt), "flags": hex(flags),
                                "exit": r.returncode, "returned_output_pointer": True,
                                "field_values_match": True, "canary_bytes_44_to_63_unchanged": True})
    return {"sample": SAMPLES[digest], "library_sha256": digest,
            "function_sha256": hashlib.sha256(fn).hexdigest(),
            "qemu_version": subprocess.check_output([qemu, "--version"], text=True).splitlines()[0],
            "scope": "isolated SH4 leaf function with synthetic memory, Linux user emulation",
            "cases": records, "qnx_runtime_tested": False}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("library", type=pathlib.Path, help="Private fingerprinted GF library")
    ap.add_argument("--qemu", default="qemu-sh4", help="Path to QEMU SH4 user emulator")
    args = ap.parse_args()
    try:
        print(json.dumps(run(args.library, args.qemu), indent=2))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        ap.exit(1, f"Probe failed: {exc}\n")


if __name__ == "__main__":
    main()
