#!/usr/bin/env python3
"""Read-only direct-dependency ABI checks for unversioned SH4 QNX DSOs.

Does not implement a runtime loader, resolve transitive scopes or prove ABI
compatibility. Multiple candidate definitions are reported as ambiguous;
nothing is executed. Supply private authorized files; no binary output.
"""
import argparse
import json
import struct
from collections import Counter
from pathlib import Path

try:
    from .audit_qnx_imports import Elf, requirements, symbol_requirements
except ImportError:
    from audit_qnx_imports import Elf, requirements, symbol_requirements


def definitions(provider, name):
    return [s for s in provider.lookup(name) if s['defined']
            and s['bind'] in (1, 2) and s['visibility'] in (0, 3)]


def validate_provider(provider):
    if (provider.kind != 3 or provider.flags != 9 or not provider.soname
            or provider.versions or provider.interpreters
            or any(t in provider.tags for t in (15, 29))):
        raise ValueError('unsupported provider identity, versions or search path')


def compare_direct(consumer, providers):
    """Explicit DT_NEEDED set only; fail closed on ambiguity or missing symbols."""
    if consumer.flags != 9:
        raise ValueError('expected SH4 subtype')
    if consumer.kind == 3:
        validate_provider(consumer)
        req, reloc_types = symbol_requirements(consumer, shared=True)
    elif consumer.kind == 2:
        req, reloc_types = requirements(consumer)
    else:
        raise ValueError('unsupported consumer kind')
    by_name = {}
    for provider in providers:
        validate_provider(provider)
        if provider.soname in by_name:
            raise ValueError('duplicate provider SONAME')
        by_name[provider.soname] = provider
    if (not consumer.needed or len(set(consumer.needed)) != len(consumer.needed)
            or set(consumer.needed) != set(by_name)):
        raise ValueError('provider set must exactly match DT_NEEDED')
    results = []
    for name, r in sorted(req.items()):
        candidates = []
        for soname in consumer.needed:
            candidates.extend(dict(provider=soname, kind=s['kind'], size=s['size'],
                                   bind=s['bind'])
                              for s in definitions(by_name[soname], name))
        compatible = [s for s in candidates if r['kind'] in (0, s['kind'])
                      and (not r['copy'] or s['size'] == r['size'])]
        if not candidates:
            status = 'missing'
        elif len(candidates) > 1:
            status = 'ambiguous'
        elif not compatible:
            status = 'type_or_copy_size_mismatch'
        else:
            status = 'present'
        results.append(dict(name=name, kind=r['kind'], weak=r['bind'] == 2,
                            copy_bytes=r['size'] if r['copy'] else None,
                            status=status, candidates=candidates))
    return dict(consumer_sha256=consumer.sha256, consumer_soname=consumer.soname,
                providers={n: by_name[n].sha256 for n in consumer.needed},
                relocation_types=reloc_types, requirements=results,
                counts=dict(Counter(r['status'] for r in results)),
                all_unique_symbols_matched=all(r['status'] == 'present' for r in results),
                runtime_compatibility_verified=False)


def compare_exports(reference, candidate):
    """Count name/kind/object-size parity, never compare function body sizes."""
    validate_provider(reference)
    validate_provider(candidate)
    if reference.soname != candidate.soname:
        raise ValueError('SONAME mismatch')
    def names(lib):
        return {s['name'] for s in lib.symbols if s['name']
                and definitions(lib, s['name'])}
    a, b = names(reference), names(candidate)
    rows = []
    for name in sorted(a | b):
        x, y = definitions(reference, name), definitions(candidate, name)
        if not x:
            status = 'candidate_only'
        elif not y:
            status = 'reference_only'
        elif len(x) != 1 or len(y) != 1:
            status = 'ambiguous'
        elif x[0]['kind'] != y[0]['kind']:
            status = 'kind_mismatch'
        elif x[0]['kind'] == 1 and x[0]['size'] != y[0]['size']:
            status = 'object_size_mismatch'
        else:
            status = 'name_kind_object_size_match'
        rows.append(dict(name=name, status=status))
    return dict(reference_sha256=reference.sha256, candidate_sha256=candidate.sha256,
                reference_exports=len(a), candidate_exports=len(b),
                counts=dict(Counter(x['status'] for x in rows)), symbols=rows,
                runtime_compatibility_verified=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='mode', required=True)
    d = sub.add_parser('direct')
    d.add_argument('consumer', type=Path)
    d.add_argument('providers', type=Path, nargs='+')
    e = sub.add_parser('exports')
    e.add_argument('reference', type=Path)
    e.add_argument('candidate', type=Path)
    args = p.parse_args()
    try:
        if args.mode == 'direct':
            result = compare_direct(Elf(args.consumer), [Elf(x) for x in args.providers])
        else:
            result = compare_exports(Elf(args.reference), Elf(args.candidate))
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result.get('all_unique_symbols_matched', True) else 1
    except (OSError, ValueError, struct.error) as exc:
        p.exit(2, f'FAIL: {exc}\n')


if __name__ == '__main__':
    raise SystemExit(main())
