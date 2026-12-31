#!/usr/bin/env python3
"""Map-only SH7785/R2D comparison. No OS, guest, MMIO access or firmware."""
import json
import re
import shutil
import socket
import subprocess
import tempfile
import time
from pathlib import Path

from r02ap_system_probe import QMP

# Hardware resource facts from Linux v6.12 arch/sh/kernel/cpu/sh4a/
# setup-sh7785.c. These are address/length facts, not copied driver code.
WINDOWS = [
    *[(f"SCIF{i}", 0xFFEA0000 + i * 0x10000, 0x100) for i in range(6)],
    ("TMU0", 0xFFD80000, 0x30),
    ("TMU1", 0xFFDC0000, 0x2C),
    ("DMAC0 channel registers", 0xFC808020, 0x70),
    ("DMAC0 request selectors", 0xFC809000, 0x0C),
    ("DMAC1 channel registers", 0xFCC08020, 0x70),
]
LEGACY = [("legacy SCI", 0xFFE00000, 1),
          ("legacy SCIF", 0xFFE80000, 1)]
REGION = re.compile(r"^\s*([0-9a-fA-F]+)-([0-9a-fA-F]+)"
                    r"\s+\(prio [^,]+,\s*([^)]+)\):\s*(.+)$")


def parse_map(raw):
    # QMP HMP info mtree -f: select the CPU system-memory flat view, not
    # PCI or other address spaces; reject an unrecognized layout.
    views = re.split(r"(?m)(?=^FlatView #)", raw)
    system = [v for v in views if re.search(r'(?m)^\s*AS "memory"', v)]
    if len(system) != 1:
        raise ValueError(f"expected one system-memory flat view, found {len(system)}")
    rows = []
    for line in system[0].splitlines():
        m = REGION.match(line)
        if m:
            lo, hi = (int(m.group(i), 16) for i in (1, 2))
            if hi < lo:
                raise ValueError("invalid memory range")
            rows.append((lo, hi, m.group(3), m.group(4).strip()))
    if not rows or not any(lo <= 0x0C000000 <= hi and
                           "r2d.sdram" in label for lo, hi, kind, label in rows):
        raise ValueError("R2D SDRAM control missing from flattened memory map")
    return rows


def window(rows, name, start, size):
    end = start + size - 1
    hits = sorted((max(start, lo), min(end, hi), kind, label)
                  for lo, hi, kind, label in rows if lo <= end and hi >= start)
    # Flat view is disjoint; reject overlapping intersections instead of
    # double counting. A mapped span is not proof of a correct device.
    previous = start - 1
    covered = 0
    for lo, hi, _, _ in hits:
        if lo <= previous:
            raise ValueError("overlapping flat-view ranges")
        covered += hi - lo + 1
        previous = hi
    return {"name": name, "start": f"0x{start:08x}", "size": size,
            "mapped_bytes": covered,
            "coverage": "unmapped" if covered == 0 else
            "fully_mapped" if covered == size else "partially_mapped",
            "regions": [label for _, _, _, label in hits]}


def observe(exe, cpu):
    with tempfile.TemporaryDirectory(prefix="r02aq-") as td:
        endpoint = Path(td) / "qmp.sock"
        cmd = [exe, "-M", "r2d", "-cpu", cpu, "-S", "-display", "none",
               "-monitor", "none", "-serial", "null", "-nic", "none",
               "-no-reboot", "-qmp", f"unix:{endpoint},server=on,wait=off"]
        # No guest image, disk, device pass-through or network; never cont.
        with (Path(td) / "stderr").open("w+b") as err:
            proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=err)
            try:
                deadline = time.monotonic() + 10
                conn = None
                while time.monotonic() < deadline and proc.poll() is None:
                    trial = socket.socket(socket.AF_UNIX)
                    trial.settimeout(5)
                    try:
                        trial.connect(str(endpoint))
                    except OSError:
                        trial.close()
                        time.sleep(0.05)
                    else:
                        conn = trial
                        break
                if conn is None:
                    err.seek(0)
                    raise RuntimeError("QEMU/QMP failed: " + err.read(1500).decode(errors="replace"))
                with conn:
                    q = QMP(conn)
                    before = q.call("query-status")
                    if before.get("running"):
                        raise RuntimeError("guest unexpectedly running")
                    raw = q.hmp("info mtree -f")
                    tree = q.hmp("info qom-tree")
                    if f"({cpu}-superh-cpu)" not in tree:
                        raise RuntimeError("unexpected QOM CPU")
                    rows = parse_map(raw)
                    after = q.call("query-status")
                    if after.get("running"):
                        raise RuntimeError("guest unexpectedly running")
                    return {"cpu": cpu, "paused": True, "flat_region_count": len(rows),
                            "windows": [window(rows, *item) for item in WINDOWS],
                            "legacy": [window(rows, *item) for item in LEGACY]}
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=3)


def main():
    exe = shutil.which("qemu-system-sh4")
    if not exe:
        raise SystemExit("qemu-system-sh4 unavailable")
    version = subprocess.check_output([exe, "--version"], text=True, timeout=10).splitlines()[0]
    report = {"version": version, "machine": "r2d",
              "source": "Linux v6.12 arch/sh/kernel/cpu/sh4a/setup-sh7785.c",
              "scope": "paused emulator map inspection; no guest or MMIO read/write",
              "runs": [observe(exe, cpu) for cpu in ("sh7751r", "sh7785")]}
    print("R02AQ_MAP_REPORT " + json.dumps(report, sort_keys=True))
    for run in report["runs"]:
        # One mapped timer control; six serial, second timer and three DMA
        # windows expected absent from R2D's legacy device model.
        assert run["paused"] is True
        checked = {x["name"]: x for x in run["windows"]}
        assert len(checked) == 11
        assert checked["TMU0"]["coverage"] == "fully_mapped"
        assert all(x["coverage"] == "unmapped" for x in run["windows"]
                   if x["name"] != "TMU0")
        assert all(x["coverage"] == "fully_mapped" for x in run["legacy"])
    print("R02AQ_MAP_BOUNDARY_PASS")


if __name__ == "__main__":
    main()
