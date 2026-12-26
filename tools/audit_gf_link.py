#!/usr/bin/env python3
"""Audit the isolated R02R QNX executable against exact private MID providers.

Does not execute the client or libraries and does not prove the runtime ABI.
"""
import argparse
import json
from pathlib import Path

from audit_qnx_imports import Elf, symbol_requirements
from audit_qnx_shared import definitions, validate_provider

EXPECTED = {
    'libgf.so.1': '6434e3742f3fbe524a7a70c0dff40de8f57b8b8ae268b9ed7d97224e190c7f5b',
    'libc.so.2': '3efad924ac6b537a17eb3437aac494a3275bdd05c226e8a12ee7538aa573170e',
}

def audit(exe, providers):
    if (exe.kind != 2 or exe.flags not in (8, 9) or
            exe.interpreters != ['/usr/lib/ldqnx.so.2'] or
            len(exe.needed) != 2 or set(exe.needed) != set(EXPECTED)):
        raise ValueError('not the expected dual-library QNX SH executable')
    supplied = {}
    for provider in providers:
        validate_provider(provider)
        if provider.soname in supplied or EXPECTED.get(provider.soname) != provider.sha256:
            raise ValueError('unexpected/duplicate reference provider')
        supplied[provider.soname] = provider
    if set(supplied) != set(EXPECTED):
        raise ValueError('both exact private providers are required')
    req, relocations = symbol_requirements(exe)
    gf_relocs = sorted({kind for i, kind in exe.relocations()
                        if exe.symbols[i]['name'] == 'gf_surface_get_info'
                        and kind in (163, 164)})
    if 'gf_surface_get_info' not in req or not gf_relocs:
        raise ValueError('no live dynamic relocation to the GF function')
    rows = []
    for name, r in sorted(req.items()):
        candidates = [
            (soname, symbol)
            for soname in exe.needed
            for symbol in definitions(supplied[soname], name)
        ]
        allowed = [(soname, s) for soname, s in candidates
                   if (r['kind'] in (0, s['kind']) and
                       (not r['copy'] or s['size'] == r['size']))]
        status = 'present' if len(candidates) == len(allowed) == 1 else 'unmatched_or_ambiguous'
        if name == 'gf_surface_get_info' and (len(allowed) != 1 or
                allowed[0][0] != 'libgf.so.1' or allowed[0][1]['kind'] != 2):
            status = 'incorrect_gf_provider'
        rows.append({'name': name, 'kind': r['kind'], 'copy_bytes': r['size'] if r['copy'] else None,
                     'status': status, 'providers': [a for a, _ in candidates]})
    return {'client_sha256': exe.sha256, 'elf_flags': hex(exe.flags),
            'needed': exe.needed, 'reference_sha256': {n: p.sha256 for n, p in supplied.items()},
            'relocations': relocations, 'gf_relocations': gf_relocs, 'requirements': rows,
            'all_unique_symbols_matched': all(r['status'] == 'present' for r in rows),
            'runtime_compatibility_verified': False}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('client', type=Path)
    ap.add_argument('gf_reference', type=Path)
    ap.add_argument('libc_reference', type=Path)
    args = ap.parse_args()
    try:
        results = audit(Elf(args.client), [Elf(args.gf_reference), Elf(args.libc_reference)])
        print(json.dumps(results, indent=2))
        return 0 if results['all_unique_symbols_matched'] else 1
    except (ValueError, OSError) as exc:
        ap.exit(2, f'Audit failed: {exc}\n')


if __name__ == '__main__':
    raise SystemExit(main())
