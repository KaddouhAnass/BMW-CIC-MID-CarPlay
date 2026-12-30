#!/usr/bin/env python3
"""Read-only comparison of the fingerprinted R02AG helper layout.

This is supporting static evidence, not a loader, emulator, or exception to
the existing strict graphics audit. Only the three pinned private inputs are
accepted by the CLI. No proprietary function bytes or binaries are emitted.
"""
import argparse
import hashlib
import json
import struct
from pathlib import Path
from audit_qnx_imports import Elf
from audit_qnx_shared import validate_provider

PINNED = {
    'mid_gf': ('libgf.so.1', '6434e3742f3fbe524a7a70c0dff40de8f57b8b8ae268b9ed7d97224e190c7f5b'),
    'mid_libc': ('libc.so.2', '3efad924ac6b537a17eb3437aac494a3275bdd05c226e8a12ee7538aa573170e'),
    'patch841_gf': ('libgf.so.1', 'fd2b425ab1f63734c0fe0dd2c9805c622b57753fd917b60d6c36c1f3e0e02f3e'),
}
CODE_SHA = '958ac436d5aded0d550547ea91c043222ad29cb76f41d85d124d6b9631cf3875'

def digest(b):
    return hashlib.sha256(b).hexdigest()

def require(ok, message):
    if not ok:
        raise ValueError(message)

def pc_literal(va, offset, word):
    # SH PC-relative longword addressing uses an aligned PC+4 base.
    require(word >> 8 == 0xc7 or word >> 12 == 0xd, 'unexpected PC-relative opcode')
    return ((va + offset + 4) & ~3) + ((word & 255) * 4)

def layout(va, body, pltgot):
    require(len(body) == 48 and va % 4 == 0, 'unexpected function envelope')
    w = lambda offset: struct.unpack_from('<H', body, offset)[0]
    require(w(4) >> 8 == 0xc7 and w(6) >> 8 == 0xdc and w(12) >> 8 == 0xd0,
            'unexpected PC-relative instruction forms')
    require(pc_literal(va, 4, w(4)) == pc_literal(va, 6, w(6)) == va + 40
            and pc_literal(va, 12, w(12)) == va + 44,
            'unexpected literal locations')
    base_delta, slot_delta = struct.unpack_from('<II', body, 40)
    got = (va + 40 + base_delta) & 0xffffffff
    slot = (got + slot_delta) & 0xffffffff
    require(got == pltgot and slot % 4 == 0, 'GOT base/slot mismatch')
    return got, slot

def symbol(e, name, kind, size):
    hits = [s for s in e.lookup(name) if s['defined']]
    require(len(hits) == 1, 'absent or duplicate definition: ' + name)
    s = hits[0]
    require((s['kind'], s['size'], s['bind'], s['visibility']) == (kind, size, 1, 0),
            'unexpected symbol kind/size/binding/visibility: ' + name)
    i = next(i for i, x in enumerate(e.symbols) if x is s)
    off = e.offset(e.one(6), len(e.symbols) * 16) + i * 16
    va = struct.unpack_from('<I', e.data, off + 4)[0]
    return i, va, size

def range_bytes(e, va, size, flags):
    require(sum(v <= va and va + size <= v + fs and (pf & flags) == flags
                for _, v, fs, _, pf in e.loads) == 1, 'unexpected segment protection/range')
    off = e.offset(va, size)
    return e.data[off:off + size]

def rela_entries(e):
    # Reuse the existing parser's overlap, symbol and target validation.
    list(e.relocations())
    require(17 not in e.tags and 18 not in e.tags and 19 not in e.tags,
            'REL is not supported by this narrow comparison')
    tables = []
    if 7 in e.tags:
        require(e.one(9) == 12, 'unexpected RELA width')
        tables.append((e.one(7), e.one(8)))
    if 23 in e.tags:
        require(e.one(20) == 7, 'unexpected PLT format')
        tables.append((e.one(23), e.one(2)))
    for va, n in tables:
        off = e.offset(va, n)
        for pos in range(off, off + n, 12):
            target, info, addend = struct.unpack_from('<IIi', e.data, pos)
            yield target, info >> 8, info & 255, addend

def inspect(e, role):
    soname, sha = PINNED[role]
    require(e.sha256 == sha and e.soname == soname, 'unrecognized private provider')
    validate_provider(e)
    require(16 not in e.tags and not any(v & 2 for v in e.tags.get(30, [])),
            'symbolic binding not supported')
    _, va, size = symbol(e, '__set_fpscr', 2, 48)
    index, data_va, data_size = symbol(e, '__fpscr_values', 1, 8)
    body = range_bytes(e, va, size, 5)  # readable executable
    values = range_bytes(e, data_va, data_size, 6)  # readable writable
    require(digest(body[:40]) == CODE_SHA, 'unexpected instruction fingerprint')
    got, slot = layout(va, body, e.one(3))
    range_bytes(e, slot, 4, 6)
    relocations = list(rela_entries(e))
    require([r for r in relocations if r[0] == slot] == [(slot, index, 163, 0)],
            'GOT slot does not have exactly one matching R_SH_GLOB_DAT')
    for addr, length in ((va, size), (data_va, data_size)):
        require(not any(kind and target < addr + length and addr < target + 4
                        for target, _, kind, _ in relocations),
                'relocation overlaps helper or data object')
    require([r for r in relocations if r[1] == index] == [(slot, index, 163, 0)],
            'unexpected additional data references')
    return dict(role=role, sha256=e.sha256, function_size=size,
                instruction_bytes=40, instruction_sha256=digest(body[:40]),
                full_function_sha256=digest(body), got_base=hex(got), got_slot=hex(slot),
                relocation_type=163, relocation_addend=0,
                relocation_symbol='__fpscr_values', data_size=data_size,
                data_initial_sha256=digest(values),
                data_symbol_global_default=True, data_segment_writable=True,
                symbolic_binding=False)

def compare(rows):
    require(len(rows) == 3 and {r['role'] for r in rows} == set(PINNED),
            'three distinct pinned providers required')
    fields = ('instruction_sha256', 'instruction_bytes', 'function_size',
              'relocation_type', 'relocation_addend', 'relocation_symbol',
              'data_size', 'data_initial_sha256', 'data_symbol_global_default',
              'data_segment_writable', 'symbolic_binding')
    same = all(len({r[f] for r in rows}) == 1 for f in fields)
    return dict(comparison='identical_normalized_layout' if same else 'different',
                providers=rows, runtime_symbol_selection_verified=False,
                runtime_behavior_verified=False, strict_graphics_audit_overridden=False,
                safe_to_deploy=False)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for role in PINNED:
        ap.add_argument(role, type=Path)
    args = ap.parse_args()
    try:
        result = compare([inspect(Elf(getattr(args, r)), r) for r in PINNED])
        print(json.dumps(result, indent=2))
        return 0 if result['comparison'] == 'identical_normalized_layout' else 1
    except (ValueError, OSError, struct.error) as exc:
        ap.exit(2, 'Comparison rejected: ' + str(exc) + '\n')

if __name__ == '__main__':
    raise SystemExit(main())
