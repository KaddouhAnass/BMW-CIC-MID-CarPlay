#!/usr/bin/env python3
"""Probe a trusted local qemu-i386-static and legacy i386 glibc prefix.

Build and execute only our independent tiny Linux probes. No QNX tools,
mounts, binary-format registration, system package installation or car I/O.
Return 2 when child execution or any other prerequisite fails.
"""
import argparse
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import tempfile

from probe_qnx_host import tiny_i386

# Old glibc uses the SysV hash format, not modern GNU_HASH-only binaries.
DYNAMIC_ASM = r"""
.section .rodata
expected: .asciz "2.3.2"
.section .text
.global _start
_start:
  call gnu_get_libc_version
  mov %eax, %esi
  mov $expected, %edi
  mov $6, %ecx
  cld
  repe cmpsb
  jne bad
  xor %ebx,%ebx
  jmp done
bad:
  mov $1,%ebx
done:
  mov $1,%eax
  int $0x80
.section .note.GNU-stack,"",@progbits
"""

# execve of the exact tiny fixture given as a single argument; exit with
# 100 + errno if the kernel refused exec. No shell, no other process target.
EXEC_ASM = r"""
.section .text
.global _start
_start:
  cmpl $2,(%esp)
  jne bad
  mov 8(%esp),%ebx
  lea 8(%esp),%ecx
  lea 16(%esp),%edx
  mov $11,%eax
  int $0x80
  neg %eax
  lea 100(%eax),%ebx
  jmp done
bad:
  mov $99,%ebx
done:
  mov $1,%eax
  int $0x80
.section .note.GNU-stack,"",@progbits
"""


def classify(static, dynamic, child):
    if static != 0 or dynamic != 0:
        return "blocked"
    if child == 0:
        return "independent_probes_passed"
    if child == 108:
        return "direct_emulation_only_child_enoexec"
    return "direct_emulation_only_child_failed"


def checked_run(cmd):
    return subprocess.run([str(x) for x in cmd], check=True, capture_output=True,
                          timeout=20, text=True, env={**os.environ, "LC_ALL": "C"}).stdout


def run_probe(cmd, cwd):
    def no_cores():
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    try:
        # Do not inherit QEMU or loader override variables.
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("QEMU_", "LD_"))}
        p = subprocess.run([str(x) for x in cmd], timeout=15, capture_output=True,
                           cwd=cwd, env=env, preexec_fn=no_cores)
        return {"returncode": p.returncode, "stderr": p.stderr.decode(errors="replace")[:1000]}
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"returncode": None, "error": str(e)}


def probe(qemu, root):
    qemu, root = qemu.resolve(), root.resolve()
    if not qemu.is_file() or not os.access(qemu, os.X_OK):
        raise ValueError("provide verified local executable qemu-i386-static")
    # Check isolated paths; do not accept links escaping the prefix.
    for lib in ("ld-linux.so.2", "libc.so.6"):
        path = (root / "lib" / lib).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError("missing or escaping prefix file: " + lib)
    with tempfile.TemporaryDirectory(prefix="legacy-i386-") as d:
        work = Path(d).resolve()
        static = work / "exit0-i386"
        static.write_bytes(tiny_i386())
        static.chmod(0o700)
        version = checked_run([qemu, "--version"]).splitlines()[0]
        if not re.match(r"qemu-i386 version ", version):
            raise ValueError("unexpected QEMU program")
        a = run_probe([qemu, static], work)
        result = {"emulator": version, "static": a}
        if a["returncode"] != 0:
            return {**result, "status": "blocked"}
        for name, source in (("libc_probe", DYNAMIC_ASM), ("exec_probe", EXEC_ASM)):
            asm = work / (name + ".s")
            obj = work / (name + ".o")
            asm.write_text(source)
            checked_run(["as", "--32", asm, "-o", obj])
            cmd = ["ld", "-m", "elf_i386", "--hash-style=sysv"]
            if name == "libc_probe":
                cmd += ["-dynamic-linker", "/lib/ld-linux.so.2",
                        "-rpath-link", root / "lib", "-L", root / "lib", obj,
                        "-l:libc.so.6"]
            else:
                cmd += [obj]
            checked_run(cmd + ["-o", work / name])
        b = run_probe([qemu, "-L", root, work / "libc_probe"], work)
        c = run_probe([qemu, work / "exec_probe", static], work)
        return {**result, "dynamic_glibc_2_3_2_sysv_hash": b,
                "guest_execve": c, "status": classify(a["returncode"], b["returncode"], c["returncode"])}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("qemu", type=Path)
    p.add_argument("runtime", type=Path)
    a = p.parse_args()
    try:
        result = probe(a.qemu, a.runtime)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        result = {"status": "blocked", "error": str(e)}
    result["scope"] = "independent Linux i386 probes; no QNX SDK execution"
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "independent_probes_passed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
