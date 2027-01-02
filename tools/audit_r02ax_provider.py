#!/usr/bin/env python3
"""Offline audit of the exact reference provider, never a runtime loader."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct

from audit_qnx_imports import Elf
from audit_r02aw_native import EXPECTED
from audit_r02z_native import REFERENCE_SHA

AW_SHA = "5c13e6e3b24b5b0ec8cba3226510b2be31b749bc093abc7040caa4a7b73e3d75"
FUNCTIONS = ("__get_errno_ptr", "_init_libc", "atexit", "exit", "memcpy", "memset", "write")
NAMES = set(FUNCTIONS) | {"errno"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read_prior(path):
    raw = Path(path).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == AW_SHA, "R02AW evidence digest mismatch")
    prior = json.loads(raw)
    results = prior["results"]
    require(prior["native_static_contract_pass"] is True and
            prior["actual_target_runtime_tested"] is False and
            prior["provenance"]["native_binaries_executed"] is False and
            [r["name"] for r in results] == EXPECTED, "unexpected prior matrix")
    for r in results:
        require(r["provider_sha256"] == REFERENCE_SHA and
                r["all_symbols_matched"] is True and r["strict_sh4"] is True
                and r["entry_in_file_backed_executable_segment"] is True
                and r["runtime_compatibility_verified"] is False,
                "prior evidence contract")
        require(len(r["requirements"]) == len(NAMES) and
                {s["name"] for s in r["requirements"]} == NAMES,
                "unexpected prior requirements")
        for s in r["requirements"]:
            require(s["status"] == "present" and s["weak"] is False and
                    (s["kind"], s["copy_bytes"]) ==
                    ((1, 4) if s["name"] == "errno" else (2, None)),
                    "unexpected prior symbol contract")
    return sum(len(r["requirements"]) for r in results)


class ProviderAudit:
    """Restricted profile: sectionless little-endian SH4, RELA only.
    Reports candidate self-bindings and ADDEND bounds, not applied values.
    """
    def __init__(self, path):
        self.e = e = Elf(path)
        require(e.kind == 3 and e.flags == 9 and e.soname == "libc.so.2"
                and not e.interpreters and not e.needed and not e.versions,
                "unexpected provider identity")
        allowed = {3, 4, 5, 6, 7, 8, 9, 10, 11, 14, 2, 20, 23, 0x6ffffffb}
        require(set(e.tags) <= allowed, "unreviewed provider dynamic tags")
        require(e.one(0x6ffffffb) == 1, "unexpected DT_FLAGS_1")
        self.entry = struct.unpack_from("<I", e.data, 24)[0]
        self.loads = sorted(e.loads, key=lambda x: x[1])
        require(self.loads and all(ms and flags in (5, 6)
                for _, _, _, ms, flags in self.loads), "unexpected load permissions")
        require(all(a[1]+a[3] <= b[1] for a,b in zip(self.loads, self.loads[1:])),
                "overlapping PT_LOAD ranges")
        phoff = struct.unpack_from("<I",e.data,28)[0]
        phnum = struct.unpack_from("<H",e.data,44)[0]
        for i in range(phnum):
            typ, off, va, _, _, _, _, align = struct.unpack_from("<8I",e.data,phoff+i*32)
            if typ == 1:
                require(align > 0 and not align & (align-1) and off%align == va%align,
                        "load alignment mismatch")
        require(self.entry%2 == 0 and self.region(self.entry,2,5,True), "loader entry not executable")
        off = e.offset(e.one(6),16*len(e.symbols))
        self.raw_symbols = [struct.unpack_from("<IIIBBH",e.data,off+16*i)
                            for i in range(len(e.symbols))]
        require(not any(s["name"] and not s["defined"] for s in e.symbols),
                "external named undefined provider symbol")

    def region(self, address, size, flags, backed=False):
        """One full range in a segment, using memory or file length as appropriate."""
        return sum(va <= address and address+size <= va+(fs if backed else ms)
                   and (pf & flags) == flags
                   for _,va,fs,ms,pf in self.loads) == 1

    def symbol(self, index, sized=False):
        e = self.e
        s = e.symbols[index]
        _, value, size, _, _, section = self.raw_symbols[index]
        require(s["name"] and s["defined"] and s["bind"] in (1,2)
                and s["visibility"] == 0, "unexpected relocation symbol definition")
        require(list(e.lookup(s["name"])) == [s], "non-unique or unreachable symbol")
        if section == 0xfff1:
            require(not sized and s["name"] == "_end" and size == 0 and
                    s["kind"] == 0 and value == max(va+ms for _,va,_,ms,_ in self.loads),
                    "unreviewed absolute symbol")
            return s, value, size, "absolute_end_marker"
        require(0 < section < 0xff00 and (size > 0 or not sized), "invalid symbol extent")
        width = max(size,1)
        if s["kind"] == 2:
            require(value%2 == 0 and self.region(value,width,5,True),
                    "function outside executable file backing")
            location = "file_backed_rx"
        elif s["kind"] == 1:
            require(self.region(value,width,4), "object outside readable mapping")
            location = ("file_backed" if self.region(value,width,4,True) else
                        "memory_only_or_partial_zero_fill")
        else:
            raise ValueError("unreviewed symbol kind")
        return s,value,size,location

    def named_requirements(self):
        out = []
        for name in sorted(NAMES):
            matches=[i for i,s in enumerate(self.e.symbols) if s["name"] == name]
            require(len(matches) == 1, "ambiguous named requirement")
            s,value,size,loc = self.symbol(matches[0],sized=True)
            if name == "errno":
                require(s["kind"] == 1 and size == 4 and value%4 == 0 and
                        self.region(value,4,6), "errno is not a writable aligned 4-byte object")
            else:
                require(s["kind"] == 2, "not a function")
            require(s["bind"] == 1,"not a strong export")
            out.append(dict(name=name,kind="object" if name=="errno" else "function",
                            size_bytes=size,location=loc,strong_unique_default=True))
        return out

    def relocations(self):
        e = self.e
        require(e.one(9) == 12 and e.one(20) == 7, "not RELA")
        require(self.region(e.one(3),4,6), "PLTGOT not writable")
        # Existing parser checks file backing, table overlap and reloc indices.
        baseline = Counter(kind for _,kind in e.relocations())
        types=Counter(); dests=set(); locs=Counter(); nonzero=0
        for address,size,plt in [(e.one(7),e.one(8),False),(e.one(23),e.one(2),True)]:
            require(size%12 == 0, "bad RELA size")
            off=e.offset(address,size)
            for pos in range(off,off+size,12):
                dest,info,add=struct.unpack_from("<IIi",e.data,pos)
                i,k=info>>8,info&255
                require(dest%4 == 0 and self.region(dest,4,6) and dest not in dests,
                        "unaligned, unwritable or duplicate relocation destination")
                dests.add(dest); types[k]+=1
                require((k == 164) == plt, "unexpected relocation table placement")
                if add: nonzero+=1
                if k == 165:
                    require(i == 0 and self.region(add,1,4), "relative addend outside mapping")
                    locs["relative_mapping"]+=1
                    continue
                require(k in (1,163,164) and i != 0, "unreviewed relocation type/index")
                s,value,sym_size,loc=self.symbol(i)
                if k == 164:
                    require(s["kind"] == 2, "JMP_SLOT is not a function")
                if k != 1:
                    require(add == 0 and loc != "absolute_end_marker", "unexpected GOT/PLT addend")
                elif add:
                    require(s["kind"] == 1 and 0 <= add < sym_size,
                            "DIR32 addend outside object")
                locs[loc]+=1
        require(types == baseline, "relocation inventory disagreement")
        return dict(total=len(dests),by_type={str(k):v for k,v in sorted(types.items())},
                    unique_aligned_writable_destinations=len(dests),
                    candidate_reference_locations=dict(sorted(locs.items())),
                    nonzero_addends=nonzero)

def audit(provider, prior):
    count=read_prior(prior)
    a=ProviderAudit(provider)
    require(a.e.sha256 == REFERENCE_SHA,"exact reference provider digest mismatch")
    return dict(revision="R02AX",provider_sha256=a.e.sha256,
                prior_evidence_sha256=AW_SHA,prior_requirement_occurrences=count,
                named_exports=a.named_requirements(),self_relocations=a.relocations(),
                dynamic_symbol_count=len(a.e.symbols),named_undefined_symbols=0,
                needed_libraries=a.e.needed,loader_entry_in_file_backed_rx=True,
                observed_reference_static_contract_pass=True,
                native_executable_bytes_rechecked=False,
                runtime_bindings_verified=False,actual_target_runtime_tested=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("provider",type=Path);p.add_argument("prior",type=Path)
    args=p.parse_args()
    try:
        print(json.dumps(audit(args.provider,args.prior),indent=2,sort_keys=True))
    except (OSError,ValueError,KeyError,TypeError,struct.error) as exc:
        p.exit(2,f"FAIL: {exc}\n")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
