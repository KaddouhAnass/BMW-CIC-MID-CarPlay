# R02K — first original QNX native build (compile-only)

Date: 2026-12-19. R02J's private, network-disconnected Debian 3.1 r8
(i386) VM was backed up before running the original authorized Momentics
6.3.0 SP3 installer. The license and agreement were handled in the
unmodified installer. Installation completed with the Neutrino SDK
(all targets) and GNU utilities; Eclipse was not needed. The installer
attempted to open its activation UI, but the offline guest lacked the
requested graphical browser. Online activation status was not verified;
no licensing mechanism was changed or bypassed. The installed `qcc -V`
ran normally and listed `3.3.5,gcc_ntoshle`.

## What compiled

The host verified the 55 pinned h264bsd sources, generated the synthetic
800×480, 30-frame motion fixture and staged the public project sources
into the VM via a scratch virtual FAT disk, mounted read-only there.
The legacy guest used the compilation commands from the R02G recipe
without the modern host Python utilities; checks were performed outside
it. All 116 staged input files were independently byte-compared after
clean guest shutdown using a read-only ext3 extractor. Both optimization
levels linked successfully. No executable was run on QNX or in a car.

| Native program | -O0 bytes | -O2 bytes | ELF subtype |
|---|---:|---:|---|
| ABI smoke | 5,050 | 5,050 | 0x8 SH3E |
| Playback lifecycle mock | 16,097 | 15,007 | 0x8 SH3E |
| POSIX clock test | 20,296 | 20,168 | 0x9 SH4 |
| Full playback benchmark | 345,480 | 289,671 | 0x9 SH4 |

All eight independently extracted executables passed the structural
ELF32 little-endian EM_SH, executable entry, QNX dynamic loader
(`/usr/lib/ldqnx.so.2`), `DT_NEEDED=libc.so.2` and no RPATH/RUNPATH checks.
See [machine-readable evidence](../evidence/r02k_native_compile.json)
for exact digests, fixture hashes and results. The bytes themselves are
not distributed.

## Why the earlier strict ELF check failed

The original QNX 3.3.5 target profile was observed invoking the compiler
with `-m4`, `-ml`, `__QNXNTO__` and `__SH4__`. The simple smoke program's
object was marked 0x1 and the linked executable 0x8 (SH3E); repeating
with explicit `-Wc,-std=gnu99,-m4` succeeded but did not change that
linked subtype. The full benchmark and clock test both carry 0x9 (SH4).
The flag describes the emitted ELF's instruction-set subtype, not the
selected compiler target alone. Do not rewrite ELF metadata to make
verification pass.

The strict checker continues to reject subtype 0x8 by default. A narrow
`--allow-sh3e` opt-in is available only for the documented legacy QNX
`-m4` build, leaving all other checks intact. The native recipes now
explicitly select `-m4` and pass this opt-in. Regression tests confirm
that 0x8 is still rejected without the flag and that unrelated subtypes
are still rejected with it. The complete modern-host wrapper has not
been executed in this old Debian guest (it lacks Python 3); the equivalent
compile commands ran in the guest and the independent checks ran on the
modern host. This is not proof that SH3E-tagged output loads on CIC MID.
Renesas SH-4 Software Manual, Rev. 6.00, section 1.1, describes the preceding
SH instruction-set lineage: https://www.renesas.com/en/document/mas/sh-4-software-manual?language=en

## Remaining gates

- Exact installed MID ZUSB, firmware/loader/libc ABI, memory budget and target
  graphics ownership remain unverified. Match the head unit read-only first.
- Obtain an isolated spare target or lawful matching QNX lab runtime and verify
  ABI, monotonic clock, mock lifecycle, decoding, rendering and recovery.
- Measure actual target frame rate, frame latency, CPU and memory. Neither
  ELF size nor Linux host timings are evidence of target FPS.
- CarPlay transport, audio, input, graphics integration and safe camera hand-back
  remain unimplemented or unvalidated. No firmware patch, flash or vehicle
  installation is authorized by this milestone.

No SDK, license, guest disk, activation data, original BMW binaries,
proprietary firmware, or generated QNX ELF is included in this repository.
