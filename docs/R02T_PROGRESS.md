# R02T — strict SH4 pipeline and native mock compile-only checkpoint

Date: 2026-12-26. No vehicle connection, target execution, real graphics
layer access, phone connection or firmware modification. The intended
unit's installed ZUSB remains unknown.

## R02S CI repair and independent SH4 verification

The initial R02S workflow run failed before SH4 compilation: Debian's
cross compiler needed the target development headers, which were not
installed under `--no-install-recommends`. The host job had already
passed. The fix was to explicitly install `libc6-dev-sh4-cross`; no
production or test code was changed for that repair.

- Failed [run 51966420554](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/51966420554).
- Fixed commit `1f2c33375a4bc1f2aeaeaa3790a0056cc6fc76d2`.
- Successful [run 51966761412](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/51966761412), job
  160672199384 (both the sanitized host step and strict SH4 step passed).
- [Selected CI results](../evidence/r02t_ci_verified.log).

GCC 14.2.0; QEMU SH4 10.0.13; base SH7750R emulation. Each of the four
SH4 executables passed the ELF32 little-endian / SH4 flag 0x9 / static
no-interpreter checks. The host and SH4 suites independently verified
all 55 public decoder source hashes and each executed 120 frames
(two fixtures, normal and fault schedules, 30 frames each). The YUV and
visible-front SHA-256 values matched the independent reference as well as
the corresponding host runs in every case. All padding checks passed.

| Metric | Host | SH4 Linux emulation |
|---|---:|---:|
| Decoded frame executions | 120 | 120 |
| Successful simulated presentations | 94 | 94 |
| Late drops | 4 | 4 |
| Cancellations | 6 | 6 |
| Injected failures | 8 | 8 |
| Blocked calls (includes refused epoch resets) | 10 | 10 |
| Largest arena peak requested bytes | 4,513,160 | 4,452,888 |
| Largest reserved extent bytes | 4,513,200 | 4,452,944 |
| Live allocated bytes at cleanup | 0 | 0 |

The capped arena has 5,242,880 bytes; peak requested SH4 use leaves
789,992 bytes of requested-allocation headroom, not total target RAM.
Padded surfaces consume 1,628,160 bytes and include 92,160 padding bytes.
The total active YUV/front comparison is 161,280,000 bytes per matrix.
No actual frame rate, QNX runtime behavior, graphics ownership or physical
transfer performance follows from these simulated tests.

## Exact MID wrapper repetition

The original owner-provided V75 reference `9283251A.0pb` was recovered
and its SHA-256 matched R02R
(`3841339655f1f5339715effa6fae8cf8f0dd1d0e3a3865ad853bddd74ce15c3a`).
The original licensed dumpifs utility listed the same file extents in the
boot filesystem. Independently extracted files matched both prior digests:

- MID libgf.so.1: `6434e3742f3fbe524a7a70c0dff40de8f57b8b8ae268b9ed7d97224e190c7f5b`
- MID libc.so.2: `3efad924ac6b537a17eb3437aac494a3275bdd05c226e8a12ee7538aa573170e`

The existing fingerprint-gated wrapper probe passed **8/8** cases on the
exact MID library under QEMU SH4 7.2.22. Each selected function hash and
capture result matched the earlier HIGH equivalent (blit1 forwarding,
vsync propagation, finish without lock, format lookup rejection during
surface creation). See [MID results](../evidence/r02t_mid_wrapper_probe.json).

This evidence does not establish the positive surface allocation or draw
paths, physical layer behavior, complete GF signatures, or the actual
installed software. No real GF services are invoked and the test never
executes a complete proprietary library.

## Native QNX mock compile-only test

The owner-authorized original SP3 installer completed in a restored
network-disconnected Debian 3.1 i386 guest. The original 6.3.2A upgrade
completed using the authorized legacy Java runtime; qconfig listed
Core OS 6.3.2. Online activation remains unverified. No licensing
mechanism was modified.

The modern host stage preparation verified all 55 pinned public decoder
source blobs, applied the existing seven-site arithmetic corrections,
and generated the two synthetic H.264 fixtures. The 79 initial staged
files (including the hash manifest) matched byte-for-byte in the guest.
An initial compile with GCC 3.3.5's legacy `-W -Werror` rejected a valid
aggregate zero-initializer in mid_playback_init. The final compile recipe
uses `-Wall -Werror` without legacy `-W`; no renderer, decoder, scheduler
or test harness source changed. All 78 final source/recipe inputs were
reverified against the host, excluding the superseded manifest. The
final host staging script independently reproduced the full updated
bundle including its new hash manifest.

The four linked outputs are ELF32 little-endian SuperH, flag 0x9 (SH4),
using the QNX interpreter `/usr/lib/ldqnx.so.2` and a single direct
dependency on `libc.so.2`; they have no GF dependency. The existing
section-independent audit matched all 8 dynamic import requirements per
binary against the **exact** MID libc (32/32 checks, eight repeated
names), including symbol kind and COPY object size where applicable.
Independent GNU readelf confirmed architecture, OS loader and dependency.
None of the native outputs were executed.

| Native build | File bytes | PT_LOAD memory sum | Matched imports |
|---|---:|---:|---:|
| Motion, normal | 291,111 | 5,512,568 | 8/8 |
| Motion, faults | 291,431 | 5,512,888 | 8/8 |
| Multislice, normal | 230,475 | 5,451,928 | 8/8 |
| Multislice, faults | 230,795 | 5,452,248 | 8/8 |

PT_LOAD includes text, embedded fixtures, static storage and data.
It excludes runtime stack, kernel/driver resources and actual display
buffers or process RSS. A dynamic import match is not runtime ABI proof.

- [Complete derived native audit](../evidence/r02t_native_mock_audit.json).
- [Public host staging recipe](../tools/prepare_r02t_qnx_mock.sh).
- [Native compile-only recipe](../tools/build_r02t_qnx_mock.sh).

Reproduce on the modern host:
```sh
bash tools/prepare_r02t_qnx_mock.sh /private/pinned-h264bsd /new/private/native
```
Copy the staged directory privately to the licensed, isolated QNX host.
In that host, using the registered SDK environment:
```sh
sh /private/native/build.sh /private/native /new/private/output
```
Audit each resulting binary on a modern host:
```sh
python3 tools/audit_qnx_imports.py /private/output/motion-0 /private/reference/ref-libc.so.2
```
Repeat for motion-1, multislice-0 and multislice-1. Do not execute any
native test output or put it on a car. The mock intentionally performs
no hardware operations; this is not a deployable build.

## Next gate

R02T completes the exact-reference restricted wrapper repetition,
strict base-SH4 mock emulation and native compile-only mock integration.
The next offline work is to extend the restricted graphics ABI evidence
toward valid surface creation, format/stride, completion and state
queries, preserving the mock ownership and fault model. The authorized
Advanced Graphics TDK 2.0.0 Linux and Graphics Core Patch 331 may help
this deeper ABI validation; they were not requirements for R02T and
should not be treated as obsolete for a real GF backend. Their absence
does not preclude further carefully isolated reference research.

The complete candidate declarations, development-link provider,
target runtime loader, display ownership and camera hand-back remain
unverified. Defer ZUSB until the target identification gate; before any
actual device experiment the intended unit's exact build, bench recovery,
safe ownership and authorization must be established. No iPhone
protocol, target speed or installable CarPlay implementation is claimed.

Only original project code, derived hashes, metadata, and test results
are published. No proprietary firmware, SDK, library binaries, license
credentials, or native executable is redistributed publicly.
