#!/usr/bin/env python3
"""Recover two installer boot files from the exact verified public Sarge CD.

Read-only ISO9660 traversal of primary-volume names. No mounts, boot,
installation, SDK or private data. Output directory must not already exist.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

SECTOR = 2048
ISO_BYTES = 663771136
ISO_SHA256 = "a3dcb6f186c4b8cacd2f73e97a37f17f017c4b302808ff34b2e397ee0af6dd16"


def dual32(raw, offset):
    le, be = struct.unpack_from("<I", raw, offset)[0], struct.unpack_from(">I", raw, offset + 4)[0]
    if le != be:
        raise ValueError("ISO both-endian value mismatch")
    return le


def entry(raw, size):
    if len(raw) < 34 or raw[0] != len(raw):
        raise ValueError("invalid ISO directory record")
    n = raw[32]
    if not n or 33 + n > len(raw):
        raise ValueError("invalid ISO name")
    name = raw[33:33 + n].decode("ascii").split(";")[0].rstrip(".")
    lba, length = dual32(raw, 2), dual32(raw, 10)
    if lba * SECTOR + length > size or raw[25] & 128:
        raise ValueError("ISO extent outside image or multi-extent record")
    return name, lba, length, bool(raw[25] & 2)


def extract_verified(iso, out):
    if out.exists():
        raise ValueError("output must be a new directory")
    if iso.stat().st_size != ISO_BYTES:
        raise ValueError("unexpected CD byte length")
    with iso.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != ISO_SHA256:
            raise ValueError("unexpected CD SHA-256")
        def get(lba, n):
            if lba * SECTOR + n > ISO_BYTES:
                raise ValueError("invalid extent")
            f.seek(lba * SECTOR)
            b = f.read(n)
            if len(b) != n:
                raise ValueError("truncated ISO")
            return b
        def children(r):
            if not r[3] or r[2] > 1024 * 1024:
                raise ValueError("unexpected directory extent")
            d = get(r[1], r[2])
            i = 0
            while i < len(d):
                n = d[i]
                if not n:
                    i = (i // SECTOR + 1) * SECTOR
                    continue
                if i + n > len(d) or i % SECTOR + n > SECTOR:
                    raise ValueError("directory record crosses sector")
                yield entry(d[i:i + n], ISO_BYTES)
                i += n
        def path(root, names):
            r = root
            for name in names:
                matches = [x for x in children(r) if x[0] == name]
                if len(matches) != 1:
                    raise ValueError("missing or ambiguous ISO entry: " + name)
                r = matches[0]
            if r[3] or not 0 < r[2] <= 16 * 1024 * 1024:
                raise ValueError("unexpected installer file")
            return get(r[1], r[2])
        pvd = get(16, SECTOR)
        if pvd[:7] != b"\x01CD001\x01":
            raise ValueError("missing primary ISO volume")
        root = entry(pvd[156:156 + pvd[156]], ISO_BYTES)
        blobs = {"debian26-vmlinuz": path(root, ["install", "2.6", "vmlinuz"]),
                 "debian26-initrd.gz": path(root, ["install", "2.6", "initrd.gz"])}
    out.mkdir()
    manifest = {"iso_sha256": ISO_SHA256, "files": {}}
    for name, data in blobs.items():
        (out / name).write_bytes(data)
        manifest["files"][name] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("iso", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    print(json.dumps(extract_verified(a.iso, a.output), indent=2))


if __name__ == "__main__":
    main()
