#!/usr/bin/env python3
"""Independent read-only QNX native scheduled ELF audit; no execution."""
import argparse
import json
import struct
from pathlib import Path
from audit_qnx_imports import Elf, compare
from audit_r02z_native import REFERENCE_SHA

EXPECTED=[f"scheduled-{opt}-c{case}" for opt in ("O0","O2") for case in range(4)]

def audit(builds, reference):
    provider=Elf(reference)
    if provider.sha256!=REFERENCE_SHA:
        raise ValueError("expected exact private MID 9283251A libc")
    results=[]
    for name in EXPECTED:
        try:
            exe=Elf(builds/name)
            report=compare(exe,provider)
            entry=struct.unpack_from("<I",exe.data,24)[0]
            entry_ok=any(flags&1 and va<=entry<va+fs for _,va,fs,_,flags in exe.loads)
            report.update(name=name,elf_flags=hex(exe.flags),strict_sh4=exe.flags==9,
                          entry_in_file_backed_executable_segment=entry_ok,
                          file_bytes=len(exe.data),load_memory_bytes=sum(x[3] for x in exe.loads),
                          load_file_bytes=sum(x[2] for x in exe.loads),
                          interpreter=exe.interpreters,needed=exe.needed)
        except (OSError,ValueError,struct.error) as exc:
            report=dict(name=name,error=str(exc),all_symbols_matched=False,strict_sh4=False,
                        entry_in_file_backed_executable_segment=False)
        results.append(report)
    complete=all(r["all_symbols_matched"] and r["strict_sh4"] and r["entry_in_file_backed_executable_segment"] for r in results)
    return dict(expected=len(EXPECTED),audited=sum("error" not in r for r in results),
                complete_symbol_matches=sum(r["all_symbols_matched"] for r in results),
                strict_sh4_count=sum(r["strict_sh4"] for r in results),
                entry_checks=sum(r["entry_in_file_backed_executable_segment"] for r in results),
                requirements=sum(len(r.get("requirements",[])) for r in results),
                native_static_contract_pass=complete,actual_target_runtime_tested=False,results=results)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("builds",type=Path);p.add_argument("reference_libc",type=Path)
    a=p.parse_args()
    try: result=audit(a.builds,a.reference_libc)
    except (OSError,ValueError,struct.error) as exc: p.exit(2,f"FAIL: {exc}\n")
    print(json.dumps(result,indent=2,sort_keys=True))
    return 0 if result["native_static_contract_pass"] else 1

if __name__=="__main__":
    raise SystemExit(main())
