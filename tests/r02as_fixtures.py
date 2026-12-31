#!/usr/bin/env python3
"""Generate session inputs only from two locally generated trusted fixtures."""
import json
import struct
import sys
from pathlib import Path
from r02ar_fixture import make

def scan(wire):
    offset=0
    records=[]
    while offset<len(wire):
        n=struct.unpack_from(">I",wire,offset)[0]
        end=offset+n+4
        if n<2 or end>len(wire):
            raise ValueError("bad generated record")
        records.append((offset,end,wire[offset+4]&31))
        offset=end
    return records

def array(f,name,wire):
    f.write(f"const uint8_t {name}[]={{\n")
    for i in range(0,len(wire),24):
        f.write(",".join(map(str,wire[i:i+24]))+",\n")
    f.write("};\n")
    f.write(f"const size_t {name}_len=sizeof({name});\n")

def main():
    old,om=make(Path(sys.argv[1]).read_bytes())
    new,nm=make(Path(sys.argv[2]).read_bytes())
    items=scan(old)
    vcl=[(i,r) for i,r in enumerate(items) if r[2] in (1,5)]
    if len(vcl)!=120 or sum(r[2] in (1,5) for r in scan(new))!=30:
        raise ValueError("expected four slices per old picture, one per new")
    i,(_,boundary,_)=vcl[31]
    j,(lo,partial,_)=vcl[32]
    if j!=i+1 or lo!=boundary or partial-boundary<=5:
        raise ValueError("expected adjacent first slice of picture nine")
    if om["fixture_sha256"]==nm["fixture_sha256"]:
        raise ValueError("fixtures must differ")
    with Path(sys.argv[3]).open("w") as f:
        f.write("#include <stddef.h>\n#include <stdint.h>\n")
        array(f,"r02ar_wire",old)
        array(f,"r02as_next_wire",new)
        f.write(f"const size_t r02e_fixture_len={om['fixture_bytes']};\n")
        f.write(f"const size_t r02as_old_boundary={boundary};\n")
        f.write(f"const size_t r02as_old_partial_slice={partial};\n")
        f.write(f"const size_t r02as_next_record_bytes={partial-boundary};\n")
    Path(sys.argv[4]).write_text(json.dumps(dict(old=om,new=nm,prefix_frames=8,
                      prefix_records=i+1,partial_records=j+1,boundary=boundary,
                      partial_slice=partial),sort_keys=True)+"\n")
if __name__=="__main__":
    main()
