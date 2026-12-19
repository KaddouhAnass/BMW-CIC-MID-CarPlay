# R02I — direct legacy i386 emulation and full-system VM path

Date: 2026-12-19. Private locally supplied Debian package
`qemu-user-static_7.2+dfsg-7+deb12u18+b3_amd64.deb` matches the official
Debian download SHA-256
`c3e3ba2bd87f8c5b9a5da5ef21b5a3b82d7c63b89dd448d9ddaa4eabc5b6e402`.
The package was extracted, not installed, into a private directory.
QEMU 7.2.22 was invoked explicitly; no kernel binary-format registration,
system-library modification, elevated permissions, device access or
proprietary SDK execution. The owner confirmed authorization to use the
SDK; use its ordinary licensed installer rather than bypassing its license
or incomplete installation checks. Never publish keys or private files.

## Independent user-mode tests

Run on a modern trusted Linux analysis host with binutils, Python 3.9+
and the exact known recovered glibc 2.3.2 prefix (R02H):

```sh
python3 -B tools/probe_legacy_i386_emulator.py \
  /absolute/private/qemu/usr/bin/qemu-i386-static /absolute/private/debian/root
python3 -B tests/test_legacy_i386_emulator.py
```

- Static tiny Linux i386 ELF: exit 0.
- Dynamic i386 ELF linked with SysV ELF hash (legacy glibc lacks modern
  GNU_HASH-only support) and calling `gnu_get_libc_version`: exact
  `2.3.2` confirmed, exit 0. The initial GNU_HASH-only probe failed
  with target SIGFPE; rebuilding with SysV hash resolved it.
- Independent guest `execve` of the tiny fixture: exit 108 (100 +
  ENOEXEC); the kernel still rejects direct i386 execution. The check
  returns 2 overall, intentionally failing closed: direct user-mode
  execution is not a usable whole toolchain. Five classification tests pass.

[Local evidence](../evidence/r02i_emulator_probe.json).
The QNX SDK compiler driver normally launches multiple programs. No QNX
compiler or linker has executed or produced a native SH4 executable.

## Full-system path

A separate public-only GitHub Actions workflow builds a portable Debian
amd64 QEMU system diagnostic bundle from official apt packages in a clean
Debian 13 container. It copies headless TCG dependencies and SeaBIOS,
records package source versions and copyright information, checks shared
library resolution, then tests a generated 16-bit BIOS boot sector
with networking disabled and no KVM. Only after the independent boot
test passes does CI publish its public archive as an Actions artifact
(expiring after seven days). The workflow never receives SDK, ISO,
license, firmware or private user files.

The VM still must be tested on the local workspace and subsequently boot
the private Debian 3.1 CD offline. Full licensed SDK installation and
native QNX compilation must be performed privately inside that VM. No
legacy networking, vehicle attachment, deployment or flashing.


The public system bundle [CI run 50548480993](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/50548480993)
passed. The generated BIOS floppy executed under TCG and exited 33
as expected, without networking or KVM. The public
[artifact 17333902182](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/50548480993/artifacts/17333902182)
is 22,764,197 bytes (expires December 26, 2026); verify the inner archive
SHA-256 against [CI evidence](../evidence/r02i_public_vm_ci.json).
This proves the portable bundle in the **CI container**, not its operation
on the local workspace. Transfer the public artifact privately to the
local workspace, verify it and run the independent smoke test there before
attempting the private ISO boot.
