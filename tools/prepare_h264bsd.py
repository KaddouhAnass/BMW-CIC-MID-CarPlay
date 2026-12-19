#!/usr/bin/env python3
"""Copy only the exact pinned decoder sources into a fresh private build tree."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
META = ROOT / "third_party" / "h264bsd"


def blob_sha(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def verify(src, expected):
    if not src.is_dir():
        raise ValueError(f"Missing source directory: {src}")
    files = {p.name: p for p in src.iterdir() if p.suffix in (".c", ".h")}
    missing = sorted(set(expected) - set(files))
    extra = sorted(set(files) - set(expected))
    if missing or extra:
        raise ValueError(f"Decoder source set differs: missing={missing}, extra={extra}")
    checked = {}
    for name, sha in sorted(expected.items()):
        p = files[name]
        if p.is_symlink() or not p.is_file():
            raise ValueError(f"Not a regular decoder source: {name}")
        data = p.read_bytes()
        if blob_sha(data) != sha:
            raise ValueError(f"Pinned source mismatch: {name}")
        checked[name] = data
    return checked


def patch_deblocking(data):
    # q0 and p0 are signed integers loaded from 8-bit pixels. Their
    # difference is in [-255,255]; multiplication by four fits int32.
    # C left-shifting a negative signed value is undefined.
    old = b"(q0 - p0) << 2"
    new = b"(q0 - p0) * 4"
    if data.count(old) != 7:
        raise ValueError("Expected exactly seven deblocking sites in pinned source")
    note = b"/* R02D local modification: replace seven signed left shifts by multiplication. */\n"
    return note + data.replace(old, new)


def prepare(root, output, mode, metadata=META):
    lock = json.loads((metadata / "source-lock.json").read_text())
    files = verify(root / "src", lock["git_blobs"])
    if mode == "patched":
        name = "h264bsd_deblocking.c"
        files[name] = patch_deblocking(files[name])
    elif mode != "upstream":
        raise ValueError("Unknown mode")
    # Refuse existing destinations; never edit the input tree in place.
    output.mkdir()
    src = output / "src"
    src.mkdir()
    for name, data in files.items():
        (src / name).write_bytes(data)
    for name in ("UPSTREAM-LICENSE.md", "Apache-2.0.txt"):
        (output / name).write_bytes((metadata / name).read_bytes())
    print(f"PASS: {len(files)} pinned h264bsd sources verified; {mode}; commit={lock['commit']}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--mode", choices=("upstream", "patched"), default="patched")
    args = p.parse_args()
    try:
        prepare(args.root, args.output, args.mode)
    except (ValueError, OSError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
