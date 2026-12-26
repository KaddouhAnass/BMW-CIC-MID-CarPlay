#!/usr/bin/env python3
"""Fingerprint-gated isolated SH4 wrapper probes; no QNX or device services.

Only four selected functions are copied into temporary Linux SH4 ELFs.
Their selected PLT callees are replaced by local capture/return shims.
No firmware code, executable output, or hardware access is distributed.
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

BASE = 0x10000
DATA = 0x40000
RESULT = DATA + 0x800
ENTRY = BASE + 0x100
RX_SIZE = 0x13000
RW_SIZE = 0x2000
# Function-relative locations of the load and indirect relative call.
# These are checked against the actual SysV PLT relocations before use.
CASES = {
    "gf_draw_blit1": (0x9140, 68, 0x28, "gf_draw_blit2"),
    "gf_display_wait_vsync": (0x8b40, 80, 0x2c, "iod_msg"),
    "gf_draw_finish": (0x9a40, 176, 0x84, "gf_context_set_error"),
    "gf_surface_create": (0x12440, 564, 0x3a, "_gf_get_disp_format"),
}


def word(value):
    return value & 0xffffffff


def u16(buf, pos):
    return struct.unpack_from("<H", buf, pos)[0]


def u32(buf, pos):
    return struct.unpack_from("<I", buf, pos)[0]


def patch32(buf, pos, value):
    struct.pack_into("<I", buf, pos, word(value))


def validated_callee(elf, name):
    off, size, load_delta, callee = CASES[name]
    matches = [s for s in elf.lookup(name) if s["defined"] and s["kind"] == 2]
    if len(matches) != 1:
        raise ValueError("missing or ambiguous wrapper symbol")
    b = elf.data
    # Verify address and size from the dynamic symbol itself.
    indices = [i for i, s in enumerate(elf.symbols)
               if s["name"] == name and s["defined"] and s["kind"] == 2]
    if len(indices) != 1:
        raise ValueError("unexpected dynamic symbol inventory")
    symtab = elf.offset(elf.one(6), len(elf.symbols) * 16)
    if struct.unpack_from("<II", b, symtab + 16 * indices[0] + 4) != (off, size):
        raise ValueError("unexpected function extent")
    if elf.offset(off, size) != off:
        raise ValueError("unexpected RX mapping")
    load = off + load_delta
    op = u16(b, load)
    if op >> 8 != 0xd1 or u16(b, load + 2) != 0x0103:
        raise ValueError("expected PC-relative r1 load and bsrf")
    literal = ((load + 4) & ~3) + (op & 255) * 4
    if not off <= literal <= off + size - 4:
        raise ValueError("literal outside wrapper extent")
    delta = struct.unpack_from("<i", b, literal)[0]
    target = load + 6 + delta
    if not 0x1000 <= target < off or elf.offset(target, 12) != target:
        raise ValueError("unexpected PLT mapping")
    if b[target:target + 8] != bytes.fromhex("01d0ce002b400900"):
        raise ValueError("unexpected PLT entry")
    got = elf.one(3) + u32(b, target + 8)
    if elf.one(20) != 7 or elf.one(2) % 12:
        raise ValueError("unsupported PLT relocation format")
    rel = elf.offset(elf.one(23), elf.one(2))
    names = []
    for p in range(rel, rel + elf.one(2), 12):
        dest, info, _ = struct.unpack_from("<III", b, p)
        if dest == got and info & 255 == 164:
            names.append(elf.symbols[info >> 8]["name"])
    if names != [callee]:
        raise ValueError(f"unexpected PLT callee for {name}")
    return target, b[off:off + size]


def emit(elf, start, pool, operations):
    """Emit our small SH shim: literal loads plus preselected instructions."""
    words, literals = [], []
    for op in operations:
        if isinstance(op, tuple):
            reg, value = op
            addr = BASE + start + 2 * len(words)
            delta = BASE + pool + 4 * len(literals) - ((addr + 4) & ~3)
            if delta < 0 or delta > 1020 or delta % 4:
                raise ValueError("shim literal out of range")
            words.append(0xd000 | (reg << 8) | (delta // 4))
            literals.append(word(value))
        else:
            words.append(op)
    if start + 2 * len(words) > pool:
        raise ValueError("shim overlaps pool")
    for i, op in enumerate(words):
        struct.pack_into("<H", elf, start + 2 * i, op)
    for i, val in enumerate(literals):
        patch32(elf, pool + 4 * i, val)


def fixture(name, fn, stub, case):
    off, _, _, _ = CASES[name]
    image = bytearray(RX_SIZE + RW_SIZE)
    image[:16] = b"\x7fELF\x01\x01\x01" + bytes(9)
    struct.pack_into("<HHIIIIIHHHHHH", image, 16, 2, 42, 1, ENTRY,
                     52, 0, 9, 52, 32, 2, 0, 0, 0)
    struct.pack_into("<8I", image, 52, 1, 0, BASE, BASE, RX_SIZE, RX_SIZE, 5, 0x1000)
    struct.pack_into("<8I", image, 84, 1, RX_SIZE, DATA, DATA, RW_SIZE, RW_SIZE, 6, 0x1000)
    image[off:off + len(fn)] = fn
    for offset, val in case["data"].items():
        patch32(image, RX_SIZE + offset, val)
    # PLT capture stub, disjoint from selected function. It does not perform IO.
    cap = [(0, RESULT), 0x2042, 0x1051, 0x1062, 0x1073]
    for i in range(case["stack_capture"]):
        cap += [0x51f0 | i, 0x1014 + i]
    if name == "gf_display_wait_vsync":
        cap += [0x5152, 0x1019]  # capture message word, not the pointer target outside the fixture
    cap += [0xE100 | 0x5a, 0x101b, (0, case["stub_return"]), 0x000b, 0x0009]
    # Redirect original PLT entry with a direct local jump to a disjoint shim.
    # No original function bytes are changed.
    trampoline = 0x300
    # Far jump via PC-relative literal (r1 is caller-scratch).
    # The original call already used r1 as its relative branch register.
    emit(image, stub, stub + 8, [(1, BASE + trampoline), 0x412b, 0x0009])
    emit(image, trampoline, 0x380, cap)
    entry = []
    if case["stack_args"]:
        entry.append(0x7ff0 if len(case["stack_args"]) <= 4 else 0x7fe0)
        for i, x in enumerate(case["stack_args"]):
            entry += [(0, x), 0x1f00 | i]
    entry.extend((4 + i, x) for i, x in enumerate(case["regs"]))
    entry += [(1, BASE + off), 0x410b, 0x0009,
              (2, RESULT), 0x120a,
              (1, DATA), 0x6112, 0x121c,
              0xe304, 0xe401, (5, RESULT), 0xe634, 0xc313,
              0xe301, 0xe400, 0xc311]
    emit(image, 0x100, 0x200, entry)
    return image


def probe_cases(name):
    if name == "gf_draw_blit1":
        for coords, ret in [((1, 2, 7, 8, 31, 43), 0), ((-4, 6, 13, 19, -2, 17), -19)]:
            yield dict(regs=[0x1234, *coords[:3]], stack_args=list(coords[3:]),
                       data={}, stack_capture=5, stub_return=ret,
                       expect={**dict(enumerate(map(word, [0x1234, 0, 0, *coords]))),
                               10: word(ret), 11: 0x5a, 12: 0})
    elif name == "gf_display_wait_vsync":
        for token, display_id, ret in [(71, 5, 0), (93, 8, -4)]:
            yield dict(regs=[DATA, 0, 0, 0], stack_args=[],
                       data={0: DATA + 0x100, 48: display_id, 0x100 + 0x32c: token},
                       stack_capture=2, stub_return=ret,
                       expect={0: token, 2: 12, 3: 0, 4: 0, 5: 33, 9: display_id,
                               10: word(ret), 11: 0x5a, 12: DATA + 0x100})
    elif name == "gf_draw_finish":
        for lock_word in (0, 3):
            yield dict(regs=[DATA, 0, 0, 0], stack_args=[],
                       data={0: 0x1234, 0xf4: lock_word}, stack_capture=0, stub_return=-99,
                       expect={0: DATA, 1: 11, 10: 11, 11: 0x5a, 12: 0x1234})
    elif name == "gf_surface_create":
        for fmt in (0x1510, 0x808):
            yield dict(regs=[DATA, DATA + 0x100, 800, 480], stack_args=[fmt, 0, 0],
                       data={0: 0x11223344, 0x100 + 0x354: 0}, stack_capture=0, stub_return=1,
                       expect={0: fmt, 2: 0, 10: 7, 11: 0x5a, 12: 0x11223344})


def run(library, qemu):
    digest = hashlib.sha256(library.read_bytes()).hexdigest()
    if digest not in SAMPLES:
        raise ValueError("Unrecognized library fingerprint; refusing to execute")
    elf = Elf(library)
    result = {"sample": SAMPLES[digest], "library_sha256": digest,
              "qemu_version": subprocess.check_output([qemu, "--version"], text=True).splitlines()[0],
              "scope": "isolated wrapper paths with synthetic callee returns; not QNX, GF service or device execution",
              "functions": []}
    with tempfile.TemporaryDirectory(prefix="r02s-") as tmp:
        path = Path(tmp) / "fixture.elf"
        for name in CASES:
            stub, fn = validated_callee(elf, name)
            group = {"function": name, "callee": CASES[name][3],
                     "function_sha256": hashlib.sha256(fn).hexdigest(), "cases": []}
            for i, case in enumerate(probe_cases(name)):
                path.write_bytes(fixture(name, fn, stub, case))
                path.chmod(0o700)
                r = subprocess.run([qemu, str(path)], capture_output=True, timeout=5)
                if r.returncode or len(r.stdout) != 52:
                    raise RuntimeError(f"{name} case {i}: exit={r.returncode}, bytes={len(r.stdout)}")
                vals = struct.unpack("<13I", r.stdout)
                if any(vals[k] != v for k, v in case["expect"].items()):
                    raise RuntimeError(f"{name} case {i}: capture mismatch: {vals!r}")
                group["cases"].append({"case": i, "expected_capture_and_return_matched": True,
                                       "observed_return_word": hex(vals[10])})
            result["functions"].append(group)
    result["qnx_runtime_tested"] = False
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("library", type=Path)
    ap.add_argument("--qemu", default="qemu-sh4")
    args = ap.parse_args()
    try:
        print(json.dumps(run(args.library, args.qemu), indent=2))
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        ap.exit(1, f"Probe failed: {exc}\n")


if __name__ == "__main__":
    main()
