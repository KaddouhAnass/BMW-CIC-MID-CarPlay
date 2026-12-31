#!/usr/bin/env python3
"""Independent FFmpeg/scalar frame oracle plus stream-boundary accounting."""
import argparse
import json
import struct
from pathlib import Path
from check_r02y_decode import run, checked

EXTRA=struct.Struct("<12I")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("actual","reference_yuv","reference_rgb","fixture","manifest"):
        p.add_argument(n,type=Path)
    p.add_argument("priority",type=int,choices=(0,1))
    p.add_argument("pointer_size",type=int,choices=(4,8))
    p.add_argument("profile",type=int,choices=(0,1))
    a=p.parse_args()
    try:
        report=run(a.actual,a.reference_yuv,a.reference_rgb,a.fixture,a.priority,a.pointer_size,EXTRA.size)
        m=json.loads(a.manifest.read_text())
        with a.actual.open("rb") as f:
            f.seek(-EXTRA.size,2)
            t=EXTRA.unpack(f.read(EXTRA.size))
        magic,ver,profile,wire,records,payload,maximum,feeds,rx,work,retries,guards=t
        checked((magic,ver,profile)==(0x52413230,1,a.profile),"bad stream trailer")
        checked(m["fixture_sha256"]==report["fixture_sha256"],"manifest fixture mismatch")
        checked((wire,records,payload,maximum,rx)==tuple(m[k] for k in
                    ("wire_bytes","records","payload_bytes","max_payload","capacity")),
                "stream reassembly accounting mismatch")
        checked(wire==payload+4*records and records>=3 and 2<=maximum<=rx==65536,
                "invalid framed accounting")
        checked(work==rx+64 and guards==64 and 0<retries<=records*4,"invalid work/retry budget")
        checked(feeds==(wire if a.profile==0 else (wire+65535)//65536),
                "fragmentation count mismatch")
        report.update(stream_profile="bytewise" if a.profile==0 else "coalesced-64KiB",
                      stream_records=records,stream_payload_bytes=payload,stream_wire_bytes=wire,
                      stream_feed_calls=feeds,stream_max_payload=maximum,
                      stream_receive_capacity=rx,decoder_write_capacity=work,
                      same_address_retries=retries,stream_boundary_guard_bytes=guards,
                      synthetic_nal_framing=True,wire_sha256=m["wire_sha256"])
        print("R02AR_RESULT "+json.dumps(report,sort_keys=True))
    except (OSError,ValueError,struct.error,KeyError,TypeError) as exc:
        p.exit(1,f"FAIL: {exc}\n")
if __name__=="__main__":
    main()
