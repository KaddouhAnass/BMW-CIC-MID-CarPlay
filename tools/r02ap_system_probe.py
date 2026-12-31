#!/usr/bin/env python3
"""Standalone R2D RAM-only full-system probe. No external guest inputs."""
import json
import re
import shutil
import socket
import struct
import subprocess
import tempfile
import time
from pathlib import Path

MAGIC = 0x52303250
PHYS = 0x0C810000
# Original, synthetic SH4 instructions only:
# load P2 RAM address; load magic; store; increment magic and address;
# store second word; loop forever; nop; two literal words.
PAYLOAD = struct.pack("<8H2I", 0xD103, 0xD004, 0x2102, 0x7001,
                      0x7104, 0x2102, 0xAFFE, 0x0009,
                      PHYS | 0xA0000000, MAGIC)


class QMP:
    def __init__(self, conn):
        self.conn = conn
        self.stream = conn.makefile("rwb")
        greeting = self.read()
        if "QMP" not in greeting:
            raise RuntimeError(f"invalid greeting: {greeting}")
        self.call("qmp_capabilities")

    def read(self):
        line = self.stream.readline()
        if not line:
            raise EOFError("QMP disconnected")
        return json.loads(line)

    def call(self, name, args=None):
        request = {"execute": name, "id": name}
        if args is not None:
            request["arguments"] = args
        self.stream.write((json.dumps(request) + "\n").encode())
        self.stream.flush()
        while True:
            reply = self.read()
            if reply.get("id") == name:
                if "error" in reply:
                    raise RuntimeError(str(reply["error"]))
                return reply["return"]

    def hmp(self, command):
        return self.call("human-monitor-command", {"command-line": command})


def words(qmp):
    raw = qmp.hmp(f"xp /2wx 0x{PHYS:x}")
    # Ignore address before colon, require two word values.
    out = [int(x, 16) for line in raw.splitlines() if ":" in line
           for x in re.findall(r"0x[0-9a-fA-F]+", line.split(":", 1)[1])]
    if len(out) != 2:
        raise RuntimeError(f"unexpected RAM read: {raw!r}")
    return out


def probe(exe, cpu):
    result = {"machine": "r2d", "requested_cpu": cpu or "default",
              "status": "not_started", "qnx_booted": False,
              "cic_mid_board_emulated": False}
    with tempfile.TemporaryDirectory(prefix="r02ap-") as tmp:
        root = Path(tmp)
        guest = root / "original-ram-probe.bin"
        guest.write_bytes(PAYLOAD)
        endpoint = root / "qmp.sock"
        args = [exe, "-M", "r2d", "-display", "none", "-monitor", "none",
                "-serial", "null", "-nic", "none", "-S", "-no-reboot",
                "-no-shutdown", "-qmp", f"unix:{endpoint},server=on,wait=off",
                "-kernel", str(guest)]
        if cpu:
            args += ["-cpu", cpu]
        with (root / "stderr").open("w+b") as err:
            proc = subprocess.Popen(args, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=err)
            conn = None
            try:
                deadline = time.monotonic() + 10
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
                    if proc.poll() is not None:
                        result["status"] = "machine_start_rejected"
                        result["exit_code"] = proc.returncode
                    else:
                        result["status"] = "qmp_start_timeout"
                    return result
                with conn:
                    qmp = QMP(conn)
                    result["cpus"] = qmp.call("query-cpus-fast")
                    tree = qmp.hmp("info qom-tree")
                    result["cpu_tree"] = [line.strip() for line in tree.splitlines()
                                          if "sh775" in line.lower() or "sh7785" in line.lower()]
                    result["board_tree"] = [line.strip() for line in tree.splitlines()
                                            if any(x in line.lower() for x in
                                                   ("sm501", "sh_pci", "mmio-ide", "r2d"))]
                    result["before"] = words(qmp)
                    qmp.call("cont")
                    deadline = time.monotonic() + 4
                    while time.monotonic() < deadline:
                        result["after"] = words(qmp)
                        if result["after"] == [MAGIC, MAGIC + 1]:
                            break
                        time.sleep(0.05)
                    qmp.call("stop")
                    result["after"] = words(qmp)
                    result["status"] = (
                        "ram_execution_verified" if result["before"] == [0, 0]
                        and result["after"] == [MAGIC, MAGIC + 1]
                        else "ram_execution_not_verified")
            except (OSError, EOFError, RuntimeError, ValueError) as exc:
                result["status"] = "probe_error"
                result["error"] = str(exc)
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=3)
                err.seek(0)
                result["stderr"] = err.read(3000).decode(errors="replace").replace(tmp, "<temp>")
    return result


def main():
    exe = shutil.which("qemu-system-sh4")
    if not exe:
        raise SystemExit("qemu-system-sh4 unavailable")
    def command(*args):
        return subprocess.check_output([exe, *args], text=True, stderr=subprocess.STDOUT,
                                       timeout=10)
    machines = command("-machine", "help")
    cpus = command("-cpu", "help")
    report = {"version": command("--version").splitlines()[0],
              "machines": machines.splitlines(), "cpu_models": cpus.splitlines(),
              "payload_bytes": len(PAYLOAD),
              "scope": "original synthetic RAM-only guest; no QNX, BMW or external images",
              "runs": [probe(exe, None), probe(exe, "sh7785")]}
    print("R02AP_SYSTEM_REPORT " + json.dumps(report, sort_keys=True))
    if report["runs"][0]["status"] != "ram_execution_verified":
        raise SystemExit("R2D default synthetic control failed")
    print("R02AP_DEFAULT_RAM_CONTROL_PASS")
    default, alternate = report["runs"]
    if alternate["status"] != "ram_execution_verified":
        raise SystemExit("SH7785 synthetic RAM control failed")
    if not any("(sh7751r-superh-cpu)" in x for x in default["cpu_tree"]):
        raise SystemExit("unexpected default CPU QOM type")
    if not any("(sh7785-superh-cpu)" in x for x in alternate["cpu_tree"]):
        raise SystemExit("unexpected overridden CPU QOM type")
    if default["board_tree"] != alternate["board_tree"]:
        raise SystemExit("R2D board device inventory changed")
    if not any("sysbus-sm501" in x for x in alternate["board_tree"]):
        raise SystemExit("missing R2D SM501 board evidence")
    print("R02AP_BOTH_RAM_CONTROLS_AND_BOARD_BOUNDARY_PASS")


if __name__ == "__main__":
    main()
