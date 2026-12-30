#!/usr/bin/env python3
"""Read-only static checks of selected MID GF query contracts.

Accepts the exact locally supplied reference only. No native execution,
emulation, device access, firmware output or proprietary code export.
Not a full disassembler, ABI declaration, or runtime proof.
"""
import argparse
import hashlib
import json
import struct
from pathlib import Path
from audit_qnx_imports import Elf
from audit_qnx_shared import definitions

PIN = "6434e3742f3fbe524a7a70c0dff40de8f57b8b8ae268b9ed7d97224e190c7f5b"
FUNCTIONS = {
    "gf_display_query": (52, "f7a7cb2244f9613b0199624223df474e7d661b3e58468fb56ac7759d6be1cc72"),
    "_gf_display_query": (332, "20a762e625a09812c56f5fb6c07fd3c53f1c0e54e1b81f9f121f8b9b32bd7b59"),
    "gf_display_attach": (340, "23cee67ba32d915f7e64b22207b74ab720eddc6109f15ce2874224aa177b865c"),
    "iod_display_query": (160, "380c81b3a0046bb8d9dd00247a5d13c8f23e2ab5c8e551570dcb779e7aa451e3"),
    "gf_layer_query": (96, "fa10a7ea11e2efeab88f3e97f4801b29046d66355720e5186c4436dcc00c2182"),
    "iod_layer_query": (762, "4934fff2f3351fd8df165dc988e283e7ac2cf38f7beca07b0a836ef00f5c4fc9"),
}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def signed(i, width):
    return i - (1 << width) if i & (1 << (width - 1)) else i

class Inspection:
    def __init__(self, path):
        self.elf = Elf(path)
        e = self.elf
        require(e.sha256 == PIN and e.flags == 9 and e.kind == 3
                and e.soname == "libgf.so.1", "exact MID GF reference required")
        self.extents = {}
        symoff = e.offset(e.one(6), 16 * len(e.symbols))
        for name, (size, digest) in FUNCTIONS.items():
            found = [i for i, sym in enumerate(e.symbols)
                     if sym["name"] == name and sym["defined"] and sym["kind"] == 2]
            require(len(found) == 1 and len(definitions(e, name)) == 1,
                    "missing/ambiguous function")
            va, length = struct.unpack_from("<II", e.data, symoff + 16 * found[0] + 4)
            require(length == size and va % 2 == 0 and e.offset(va, length) == va
                    and any(flags & 1 and start <= va and va + length <= start + fs
                            for _, start, fs, _, flags in e.loads), "unexpected function extent")
            require(hashlib.sha256(e.data[va:va + length]).hexdigest() == digest,
                    "unexpected function fingerprint")
            self.extents[name] = va, length

    def u16(self, va):
        return struct.unpack_from("<H", self.elf.data, va)[0]

    def u32(self, va):
        return struct.unpack_from("<I", self.elf.data, va)[0]

    def op(self, name, off):
        va, size = self.extents[name]
        require(0 <= off <= size - 2 and off % 2 == 0, "instruction out of extent")
        return self.u16(va + off)

    def check_imm(self, name, off, reg, value):
        require(self.op(name, off) == (0xe000 | reg << 8 | (value & 255)),
                "unexpected immediate operand")

    def check_word_literal(self, name, off, value):
        va, size = self.extents[name]
        op = self.op(name, off)
        require(op >> 12 == 9, "expected PC-relative word")
        pos = va + off + 4 + 2 * (op & 255)
        require(va <= pos <= va + size - 2 and self.u16(pos) == value,
                "unexpected literal operand")

    def check_call(self, name, off, callee):
        # Same restricted relative-call/PLT model as R02U; no control-flow claim.
        e = self.elf
        va, size = self.extents[name]
        pc = va + off
        op = self.op(name, off)
        require(op >> 8 == 0xd1 and self.op(name, off + 2) == 0x0103,
                "unexpected relative-call pattern")
        literal = ((pc + 4) & ~3) + (op & 255) * 4
        require(va <= literal <= va + size - 4, "call literal outside extent")
        target = pc + 6 + signed(self.u32(literal), 32)
        require(0 <= target and e.offset(target, 12) == target,
                "unexpected PLT target")
        require(e.data[target:target + 8] == bytes.fromhex("01d0ce002b400900"),
                "unsupported PLT pattern")
        got = e.one(3) + self.u32(target + 8)
        require(e.one(20) == 7 and e.one(2) % 12 == 0, "unexpected PLT relocations")
        start = e.offset(e.one(23), e.one(2))
        names = []
        for pos in range(start, start + e.one(2), 12):
            dest, info, _ = struct.unpack_from("<III", e.data, pos)
            if dest == got and info & 255 == 164:
                require(info >> 8 < len(e.symbols), "invalid relocation")
                names.append(e.symbols[info >> 8]["name"])
        require(names == [callee], "unexpected PLT callee")

    def output_store_offsets(self, name, start, end):
        # Track aliases of the output pointer in r8 along the selected success
        # serialization block. Operands not derived from r8 are not evaluated.
        aliases = {8: 0}
        stores = []
        pc = start
        while pc < end:
            op = self.op(name, pc)
            h, rd, rs, k = op >> 12, (op >> 8) & 15, (op >> 4) & 15, op & 15
            if h == 2 and k == 0:   # byte store, @Rn
                require(rd in aliases, "untracked byte-store destination")
                stores.append(aliases[rd])
            elif h == 6 and k == 3:  # register move
                if rs in aliases:
                    aliases[rd] = aliases[rs]
                else:
                    aliases.pop(rd, None)
            elif h == 7:            # immediate add
                if rd in aliases:
                    aliases[rd] += signed(op & 255, 8)
            elif h == 10:           # forward branch over literal pool
                require(self.op(name, pc + 2) == 9, "unexpected branch delay slot")
                dest = pc + 4 + 2 * signed(op & 4095, 12)
                require(pc < dest < end, "unexpected branch destination")
                pc = dest
                continue
            elif h in (5, 9, 13, 14) or (h == 6 and k in (0, 1, 2)):
                # loads/immediates: destination no longer an output alias
                aliases.pop(rd, None)
            elif h == 4 and (op & 255) in (1, 0x19, 0x29):
                aliases.pop(rd, None)  # data shifts, never pointer arithmetic
            elif op == 0x0103:      # checked call; invalidate volatile aliases
                for reg in range(8):
                    aliases.pop(reg, None)
            elif op != 9:
                raise ValueError("unreviewed instruction in selected block")
            pc += 2
        require(pc == end, "unexpected serialization boundary")
        return stores

def audit(path):
    a = Inspection(path)
    # Check actual helper calls, size operands and the public return sequence.
    for name, off, callee in (
        ("gf_display_query", 0x14, "_gf_display_query"),
        ("_gf_display_query", 0x30, "memset"),
        ("_gf_display_query", 0x56, "iod_display_query"),
        ("_gf_display_query", 0xfc, "_gf_get_format"),
        ("gf_display_attach", 0x2e, "calloc"),
        ("gf_display_attach", 0x44, "_gf_display_query"),
        ("gf_display_attach", 0x86, "memcpy"),
        ("iod_display_query", 0x3c, "iod_msg"),
        ("gf_layer_query", 0x28, "iod_layer_query"),
        ("iod_layer_query", 0x36, "iod_msg"),
        ("iod_layer_query", 0x48, "_gf_get_format"),
    ):
        a.check_call(name, off, callee)
    a.check_imm("gf_display_query", 0x1a, 0, 0)
    require(a.op("gf_display_query", 0x26) == 0x000b, "unexpected return")
    a.check_imm("_gf_display_query", 0x2a, 6, 44)
    a.check_imm("gf_display_attach", 0x2c, 5, 60)
    a.check_imm("gf_display_attach", 0x80, 6, 44)
    a.check_imm("iod_display_query", 0x2e, 1, 28)
    a.check_word_literal("iod_layer_query", 0x28, 128)
    for n, first, last, length in (
        ("_gf_display_query", 0x68, 0x122, 20),
        ("iod_layer_query", 0x4e, 0x2e2, 84),
    ):
        offsets = a.output_store_offsets(n, first, last)
        require(sorted(offsets) == list(range(length)), "unexpected output store coverage")
    return {
        "reference_sha256": PIN,
        "function_fingerprints_verified": len(a.extents),
        "static_only": True,
        "display_query_return_after_helper": 0,
        "display_helper_clear_bytes": 44,
        "display_attach_optional_copy_bytes": 44,
        "display_success_field_store_bytes": 20,
        "display_service_requested_reply_bytes": 28,
        "layer_success_field_store_bytes": 84,
        "layer_service_requested_reply_bytes": 128,
        "full_vendor_struct_layout_verified": False,
        "runtime_compatibility_verified": False,
        "actual_target_runtime_tested": False,
        "independent_observer_verified": False,
        "hardware_execution_authorized": False,
    }

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference", type=Path)
    args = p.parse_args()
    try:
        print(json.dumps(audit(args.reference), indent=2, sort_keys=True))
        return 0
    except (OSError, ValueError, struct.error) as exc:
        p.exit(2, f"Audit rejected: {exc}\n")

if __name__ == "__main__":
    raise SystemExit(main())
