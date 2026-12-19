#!/usr/bin/env python3
"""Assemble a portable public Debian QEMU i386 system diagnostic bundle.

Run ONLY inside a clean Debian 13 amd64 build container after installing
official distro qemu-system-x86, seabios and python3. No private inputs.
This bundles dependencies for the headless TCG/raw-disk use case, not all
QEMU optional modules or devices.
"""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


def run(cmd, **kwargs):
    return subprocess.run([str(x) for x in cmd], check=True, text=True,
                          capture_output=True, timeout=60, **kwargs).stdout


def copy_once(source, dest):
    if not source.is_file():
        raise ValueError("missing public package file: " + str(source))
    if dest.exists():
        if hashlib.sha256(source.read_bytes()).digest() != hashlib.sha256(dest.read_bytes()).digest():
            raise ValueError("conflicting basename: " + dest.name)
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, dest, follow_symlinks=True)


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: package_public_qemu_system.py NEW_DIRECTORY")
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=False, exist_ok=False)
    (out / "bin").mkdir()
    (out / "lib").mkdir()
    (out / "share" / "firmware").mkdir(parents=True)
    (out / "empty-modules").mkdir()
    exe = Path("/usr/bin/qemu-system-i386")
    copy_once(exe, out / "bin" / "qemu-system-i386.real")
    deps = run(["ldd", exe])
    if "not found" in deps:
        raise ValueError("unresolved public package dependencies")
    for line in deps.splitlines():
        if "linux-vdso" in line:
            continue
        m = re.search(r"(?:=>\s+|^\s*)(/[^\s]+)\s+\(", line)
        if not m:
            raise ValueError("unrecognized ldd line: " + line)
        # Preserve the loader-requested SONAME and not just the real filename.
        f = Path(m[1])
        copy_once(f, out / "lib" / f.name)
    loader = out / "lib" / "ld-linux-x86-64.so.2"
    if not loader.is_file():
        raise ValueError("missing bundled amd64 loader")
    for folder in ("/usr/share/qemu", "/usr/share/seabios", "/usr/lib/ipxe/qemu"):
        root = Path(folder)
        if root.is_dir():
            for source in sorted(root.iterdir()):
                if source.is_file():
                    copy_once(source, out / "share" / "firmware" / source.name)
    if not (out / "share" / "firmware" / "bios-256k.bin").is_file():
        raise ValueError("missing SeaBIOS firmware")
    script = """#!/bin/sh
set -eu
base=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
unset LD_PRELOAD LD_LIBRARY_PATH
export QEMU_MODULE_DIR="$base/empty-modules"
exec "$base/lib/ld-linux-x86-64.so.2" --inhibit-cache --library-path "$base/lib" \
  "$base/bin/qemu-system-i386.real" -L "$base/share/firmware" "$@"
"""
    wrapper = out / "bin" / "qemu-system-i386"
    wrapper.write_text(script)
    wrapper.chmod(0o755)
    resolved = run([loader, "--inhibit-cache", "--library-path", out / "lib", "--list",
                    out / "bin" / "qemu-system-i386.real"])
    for line in resolved.splitlines():
        if "linux-vdso" in line:
            continue
        # The bundled loader itself may be printed with its source PT_INTERP
        # path, but must resolve to the bundle in the actual mapping.
        if "not found" in line or str(out / "lib") + "/" not in line:
            raise ValueError("non-bundled dependency: " + line)
    (out / "dependency-resolution.txt").write_text(resolved.replace(str(out), "<bundle>"))
    (out / "package-versions.tsv").write_text(run(["dpkg-query", "-W",
        "-f=${binary:Package}\\t${Version}\\t${source:Package}\\t${source:Version}\\n"]))
    # Retain Debian package attribution and source provenance.
    docroot = Path("/usr/share/doc")
    for pkg in sorted(docroot.iterdir()):
        for name in ("copyright", "README.Debian", "README.Debian.gz"):
            src = pkg / name
            if src.is_file() and src.resolve().is_relative_to(docroot):
                copy_once(src, out / "debian-package-docs" / pkg.name / name)
    (out / "README.txt").write_text(
        "Public Debian package files only. See package-versions.tsv and debian-package-docs.\n"
        "Source packages are available from Debian's package repositories and archive.\n"
        "Headless i386 TCG/raw-disk diagnostics only. No KVM, no QNX SDK, no firmware from vehicles.\n"
        "Run bin/qemu-system-i386 with -display none -nic none in an isolated directory.\n")
    # Independently generated 16-bit BIOS boot sector. Output 0x10 to
    # isa-debug-exit port 0xf4 gives expected QEMU process exit code 33.
    boot = bytes.fromhex("ba f4 00 b0 10 ee f4 eb fd").ljust(510, b"\0") + b"\x55\xaa"
    with tempfile.TemporaryDirectory() as d:
        img = Path(d) / "probe.img"
        img.write_bytes(boot.ljust(1474560, b"\0"))
        cmd = [wrapper, "-machine", "pc,accel=tcg", "-m", "32", "-display", "none",
               "-monitor", "none", "-serial", "none", "-nic", "none", "-no-reboot",
               "-drive", "file=" + str(img) + ",if=floppy,format=raw,readonly=on",
               "-boot", "a", "-device", "isa-debug-exit,iobase=0xf4,iosize=0x04"]
        p = subprocess.run([str(x) for x in cmd], timeout=60, capture_output=True)
        if p.returncode != 33:
            raise RuntimeError(f"TCG boot test expected exit 33, got {p.returncode}: {p.stderr!r}")
        (out / "boot-probe.txt").write_text("PASS: BIOS booted independent 16-bit floppy fixture and exited 33; TCG, no network, no KVM.\n")
    print("PASS: public i386 system emulator bundle; independent boot fixture passed")


if __name__ == "__main__":
    main()
