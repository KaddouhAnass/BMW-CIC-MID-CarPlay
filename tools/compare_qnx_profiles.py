#!/usr/bin/env python3
"""Compare the same ten private SH4 builds across SDK versions, without execution."""
import argparse
import json
from pathlib import Path
import struct

if __package__:
    from .audit_qnx_shared import Elf, compare_direct, compare_exports
    from .check_qnx_sh4_elf import inspect
else:
    from audit_qnx_shared import Elf, compare_direct, compare_exports
    from check_qnx_sh4_elf import inspect

FIXTURES = ('motion', 'multislice')
PROFILES = ('baseline', 'full_ref', 'full_lut', 'digest_ref', 'digest_lut')
NAMES = tuple(f'{f}/{p}' for f in FIXTURES for p in PROFILES)


def profile_set(folder):
    paths = {}
    for name in NAMES:
        path = folder / name
        if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
            raise ValueError(f'missing or symlinked profile: {name}')
        paths[name] = path
    return paths


def contract(elf, libc):
    report = compare_direct(elf, [libc])
    # Compare required kinds, bindings and COPY widths, independent of symbol order.
    return {(s['name'], s['kind'], s['weak'], s['copy_bytes'])
            for s in report['requirements']}, report['all_unique_symbols_matched']


def measure(path, ref, sdk):
    inspect(path)
    elf = Elf(path)
    required, reference_ok = contract(elf, ref)
    _, sdk_ok = contract(elf, sdk)
    if not required:
        raise ValueError('unexpected empty import set')
    return dict(sha256=elf.sha256, bytes=len(elf.data), flags=hex(elf.flags),
                pt_load_mem_bytes=sum(x[3] for x in elf.loads),
                required_count=len(required), reference_matches=reference_ok,
                sdk_matches=sdk_ok), required


def matrix(previous, current, previous_libc, current_libc, reference, manifest):
    old, new = profile_set(previous), profile_set(current)
    records = manifest['artifacts']
    expected = {row['artifact']: row['sha256'] for row in records}
    if len(records) != len(NAMES) or set(expected) != set(NAMES):
        raise ValueError('baseline manifest must identify all ten profiles exactly once')
    if manifest['reference_libc_sha256'] != reference.sha256:
        raise ValueError('reference libc differs from the baseline manifest')
    stats = {}
    for key, lib in [('previous', previous_libc), ('current', current_libc)]:
        diff = compare_exports(reference, lib)
        stats[key] = {k: v for k, v in diff.items() if k != 'symbols'}
        stats[key]['reference_gaps'] = [
            s for s in diff['symbols']
            if s['status'] not in ('candidate_only', 'name_kind_object_size_match')]
    rows = []
    passed = True
    for name in NAMES:
        a, before = measure(old[name], reference, previous_libc)
        b, after = measure(new[name], reference, current_libc)
        if a['sha256'] != expected[name]:
            raise ValueError(f'wrong baseline digest: {name}')
        ok = all(r['reference_matches'] and r['sdk_matches'] for r in (a, b))
        passed = passed and ok and before == after
        rows.append(dict(artifact=name, previous=a, current=b,
                         same_requirements=(before == after),
                         load_delta_bytes=b['pt_load_mem_bytes'] - a['pt_load_mem_bytes']))
    return dict(libc=stats, profiles=rows, static_checks_passed=passed,
                target_execution_verified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('previous', 'current', 'previous_libc', 'current_libc', 'reference', 'manifest'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        result = matrix(args.previous, args.current, Elf(args.previous_libc),
                        Elf(args.current_libc), Elf(args.reference),
                        json.loads(args.manifest.read_text(encoding='utf-8')))
    except (OSError, ValueError, KeyError, TypeError, struct.error) as exc:
        parser.exit(2, f'FAIL: {exc}\n')
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result['static_checks_passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
