#!/usr/bin/env python3
"""Static check of selected Linux i386 SDK tools against a local runtime tree.

Uses readelf only; never executes an inspected ELF, installs software, or
searches host system libraries. Direct dependency and strong versioned
undefined symbol coverage is NOT a loader or full toolchain test.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

from probe_qnx_host import elf_info


def readelf(path, option):
    return subprocess.run(["readelf", "-W", option, str(path.resolve())],
                          check=True, capture_output=True, text=True,
                          env={**os.environ, "LC_ALL": "C"}, timeout=15).stdout


def version_needs(text):
    current = None
    needs = {}
    in_needs = False
    for line in text.splitlines():
        if line.startswith("Version needs section"):
            in_needs = True
        elif line.startswith("Version ") and "section" in line:
            in_needs = False
        if not in_needs:
            continue
        m = re.search(r"\bFile: (\S+)\s+Cnt:", line)
        if m:
            current = m[1]
        m = re.search(r"\bName: (\S+)\s+Flags: .*?\bVersion: (\d+)\s*$", line)
        if m:
            idx = int(m[2])
            if current is None or idx in needs:
                raise ValueError("malformed version needs")
            needs[idx] = (current, m[1])
    return needs


def dynsymbols(text):
    for line in text.splitlines():
        fields = line.split()
        if len(fields) < 8 or not fields[0].rstrip(":").isdigit():
            continue
        yield fields[4], fields[5], fields[6], fields[7], fields[8:]


def exports(text):
    names = set()
    for bind, vis, ndx, name, _ in dynsymbols(text):
        if bind in ("GLOBAL", "WEAK") and vis in ("DEFAULT", "PROTECTED") and ndx != "UND":
            names.add(name.replace("@@", "@"))
    return names


def strong_imports(text, needs):
    imports = []
    weak_undefined = 0
    for bind, _, ndx, name, extra in dynsymbols(text):
        if ndx != "UND":
            continue
        if bind == "WEAK":
            weak_undefined += 1
        elif bind == "GLOBAL":
            if "@" not in name or len(extra) != 1 or not re.fullmatch(r"\(\d+\)", extra[0]):
                raise ValueError("unrecognized strong import: " + name)
            idx = int(extra[0][1:-1])
            provider, version = needs.get(idx, (None, None))
            if provider is None or name.rsplit("@", 1)[1] != version:
                raise ValueError("version index mismatch: " + name)
            imports.append((provider, name))
    return imports, weak_undefined


def local_file(root, name):
    # Only the supplied isolated /lib tree; refuse links outside it.
    if not re.fullmatch(r"[A-Za-z0-9_.+-]+", name) or name in (".", ".."):
        raise ValueError("unexpected library name")
    libdir = (root / "lib").resolve()
    root = root.resolve()
    p = (libdir / name).resolve()
    if not p.is_relative_to(root) or not p.is_relative_to(libdir) or not p.is_file():
        raise ValueError("missing or escaping runtime file: " + name)
    with p.open("rb") as f:
        h = f.read(20)
    if h[:7] != b"\x7fELF\x01\x01\x01" or h[18:20] != b"\x03\x00":
        raise ValueError("not 32-bit little-endian i386: " + name)
    return p


def inspect(path, root):
    if elf_info(path)["interpreter"] != "/lib/ld-linux.so.2":
        raise ValueError("unexpected loader")
    local_file(root, "ld-linux.so.2")
    dynamic = readelf(path, "-d")
    if re.search(r"\((?:RPATH|RUNPATH)\)", dynamic):
        raise ValueError("unexpected RPATH/RUNPATH")
    libs = re.findall(r"\(NEEDED\).*?\[([^\]]+)\]", dynamic)
    if not libs or len(set(libs)) != len(libs):
        raise ValueError("missing or duplicate direct dependencies")
    available = {lib: exports(readelf(local_file(root, lib), "--dyn-syms"))
                 for lib in libs}
    needs = version_needs(readelf(path, "-V"))
    imports, weak = strong_imports(readelf(path, "--dyn-syms"), needs)
    if not imports:
        raise ValueError("no strong versioned imports observed")
    missing = [f"{lib}:{sym}" for lib, sym in imports if sym not in available.get(lib, set())]
    return {"tool": path.name, "loader": "/lib/ld-linux.so.2",
            "direct_libraries": libs, "strong_import_count": len(imports),
            "weak_undefined_unchecked": weak, "missing_strong_imports": missing,
            "status": "static_match" if not missing else "missing_imports"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runtime", type=Path)
    p.add_argument("tools", nargs="+", type=Path)
    a = p.parse_args()
    results = []
    for path in a.tools:
        try:
            results.append(inspect(path, a.runtime))
        except (ValueError, OSError, subprocess.SubprocessError) as e:
            results.append({"tool": path.name, "status": "blocked", "error": str(e)})
    print(json.dumps({"scope": "static direct dependency and strong versioned import checks only",
                      "results": results}, indent=2))
    return 0 if all(x["status"] == "static_match" for x in results) else 2


if __name__ == "__main__":
    raise SystemExit(main())
