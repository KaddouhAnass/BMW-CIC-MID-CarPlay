#!/usr/bin/env python3
"""Append an original 180-frame fixture to the R02AS synthetic pair."""
import json
import sys
from pathlib import Path
from r02ar_fixture import make
from r02as_fixtures import scan, array

def main():
    source,manifest,fixture=map(Path,sys.argv[1:])
    m=json.loads(manifest.read_text())
    wire,meta=make(fixture.read_bytes())
    if sum(r[2] in (1,5) for r in scan(wire))!=180:
        raise ValueError("expected 180 single-slice pictures")
    if meta["fixture_sha256"] in (m["old"]["fixture_sha256"],m["new"]["fixture_sha256"]):
        raise ValueError("long fixture must differ")
    with source.open("a") as f:
        array(f,"r02at_long_wire",wire)
    m["long"]=meta
    m["long_frames"]=180
    manifest.write_text(json.dumps(m,sort_keys=True)+"\n")
if __name__=="__main__":
    main()
