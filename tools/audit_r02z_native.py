#!/usr/bin/env python3
"""Audit native R02Z builds offline; never execute the binaries or provider."""
import argparse
import json
import struct
from pathlib import Path
from audit_qnx_imports import Elf, compare

EXPECTED = [f"unit-{opt}-{mode}" for opt in ("O0", "O2")
            for mode in ("reference", "fast")] + [
    f"decode-{opt}-{fixture}-p{p}" for opt in ("O0", "O2")
    for fixture in ("motion", "multislice") for p in (0, 1)]
REFERENCE_SHA = "3efad924ac6b537a17eb3437aac494a3275bdd05c226e8a12ee7538aa573170e"

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("builds", type=Path)
    ap.add_argument("reference_libc", type=Path)
    args = ap.parse_args()
    provider = Elf(args.reference_libc)
    if provider.sha256 != REFERENCE_SHA:
        ap.error("expected exact private MID 9283251A libc reference")
    results = []
    for name in EXPECTED:
        path = args.builds / name
        try:
            exe = Elf(path)
            report = compare(exe, provider)
            report.update(name=name, elf_flags=hex(exe.flags),
                          strict_sh4=exe.flags == 9, file_bytes=len(exe.data),
                          load_memory_bytes=sum(seg[3] for seg in exe.loads),
                          interpreter=exe.interpreters, needed=exe.needed)
        except (OSError, ValueError, struct.error) as exc:
            report = {"name": name, "error": str(exc),
                      "all_symbols_matched": False, "strict_sh4": False}
        results.append(report)
    summary = {"expected": len(EXPECTED), "audited": sum("error" not in r for r in results),
               "complete_symbol_matches": sum(r["all_symbols_matched"] for r in results),
               "strict_sh4_count": sum(r["strict_sh4"] for r in results),
               "runtime_compatibility_verified": False,
               "actual_target_runtime_tested": False,
               "results": results}
    print(json.dumps(summary, indent=2, sort_keys=True))
    # Distinct static-link and strict-ISA statuses. Non-strict is nonzero.
    return 0 if (summary["complete_symbol_matches"] == len(EXPECTED)
                 and summary["strict_sh4_count"] == len(EXPECTED)) else 1

if __name__ == "__main__":
    raise SystemExit(main())
