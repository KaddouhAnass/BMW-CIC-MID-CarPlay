#!/usr/bin/env python3
"""Frame complete NALs from an original, locally generated Annex B fixture."""
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

CAP = 65536

def make(data):
    if not 0 < len(data) <= 8 * 1024 * 1024:
        raise ValueError("unexpected fixture size")
    starts = list(re.finditer(rb"\x00{2,}\x01", data))
    if not starts or starts[0].start() != 0:
        raise ValueError("expected Annex B start")
    records = []
    for i, start in enumerate(starts):
        end = starts[i+1].start() if i+1 < len(starts) else len(data)
        nal = data[start.end():end].rstrip(b"\x00")
        if not 2 <= len(nal) <= CAP or nal[0] & 0x80 or nal[0] & 31 not in (1,5,6,7,8,9):
            raise ValueError("unexpected synthetic NAL")
        records.append(nal)
    wire = b"".join(struct.pack(">I",len(n)) + n for n in records)
    report = dict(fixture_sha256=hashlib.sha256(data).hexdigest(), fixture_bytes=len(data),
                  wire_sha256=hashlib.sha256(wire).hexdigest(), wire_bytes=len(wire),
                  records=len(records), payload_bytes=sum(map(len,records)),
                  max_payload=max(map(len,records)), capacity=CAP)
    if not 3 <= len(records) or len(wire) <= CAP:
        raise ValueError("fixture too small for coalesced delivery check")
    return wire, report

def main():
    data = Path(sys.argv[1]).read_bytes()
    wire, report = make(data)
    with Path(sys.argv[2]).open("w") as f:
        f.write("#include <stddef.h>\n#include <stdint.h>\nconst uint8_t r02ar_wire[]={\n")
        for i in range(0,len(wire),24):
            f.write(",".join(map(str,wire[i:i+24]))+",\n")
        f.write("};\nconst size_t r02ar_wire_len=sizeof(r02ar_wire);\n")
        f.write(f"const size_t r02e_fixture_len={len(data)};\n")
    Path(sys.argv[3]).write_text(json.dumps(report,sort_keys=True)+"\n")
if __name__=="__main__":
    main()
