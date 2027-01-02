# R02BD — Isolate the bit-reader fast paths

## Purpose

R02BC found +42.65% .text in three affected translation units on the
original QNX GCC 3.3.5 when both R02BB inline paths were enabled. R02BD
isolates the two mappings without changing either algorithm. It is an
ablation, not a claim that the legacy CPU is faster. The original default
and existing R02BB opt-in path remain unchanged.

Generate four private source trees from the same pinned upstream commit
`42bcb5d753ad86d84903354bf3c68423c28adb7b` and existing R02BB preparation.
The only ablation edit is removal of exactly one anchored function-like
macro mapping in the generated stream header. Unused static inline
definitions remain uncalled. The baseline disables the macro entirely;
the full inline tree is unmodified R02BB. No source files from the
upstream decoder are redistributed.

## Genuine native compiler observations

The existing private licensed Debian VM from R02BC was reopened offline,
with QNX Momentics 6.3.0 SP3 plus Neutrino Core OS 6.3.2A. The restored
SDK needed no reinstall. Each source preparation verified 55 pinned
blobs; all 230 staged file checksums passed in the VM. The same QNX GCC
3.3.5 driver/target/optimization settings were used for each of four
objects in each mode, for 16/16 successful compile-only objects and
16/16 transfer checksums. Independent inspection confirms ELF32 LE EM_SH
ET_REL and GCC 3.3.5 (qnx-nto) comments for all. The actual e_flags are
0x3 (SH3) for all, as in R02BC; not strict 0x9 SH4 executables. No flags
were edited. Global defined and undefined symbol sets match their
baseline counterparts. All eight baseline/full-inline object hashes
match R02BC exactly; the stream object is byte-identical in all modes.

| Mode | Stream .text | CAVLC .text | VLC .text | Subset total | Delta vs baseline | Test .text |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | 352 | 3,200 | 800 | 4,352 | 0 | 864 |
| Both | 352 | 4,480 | 1,376 | 6,208 | +42.65% | 1,184 |
| Show only | 352 | 4,096 | 1,056 | 5,504 | +26.47% | 1,152 |
| Flush only | 352 | 3,392 | 1,120 | 4,864 | +11.76% | 896 |

All sizes in bytes. Flush-only reduces the previous full candidate's
affected .text by 1,344 B (21.65%); relative to the original it still
adds 512 B. The boundary test object is excluded from the subtotal.
This is not a complete decoder link size or target resource cost.

[Machine-readable compile-only evidence](../evidence/r02bd_qnx_ablation.json)
contains only hashes, flags, section sizes and symbol metadata, no SDK,
license, VM or object bytes.

## Functional and performance experiment

The R02BD public regression workflow compiles each mode for optimized
host, ASan/UBSan host, and strict Linux SH4 on QEMU sh7750r and sh7785.
The independent R02BB bit-by-bit oracle verifies every modeled cursor
state and advance, including exact boundaries and error paths. It uses
the existing two fixture families, 1/2/3 SPS reference counts and two
sessions per fixture, comparing all frames byte-exactly with FFmpeg and
independently replaying the allocation trace. Generated source trees
differ only in the expected header mappings; traces must match within
architecture and output digests must match across architectures.
Each architecture is required to pass 2,880 exact frames and 21,364,608
cursor advances (5,760 and 42,729,216 total). Timings for both 3-reference
fixtures use one warmup per mode followed by four rotated-order samples;
the child CPU and wall medians are informational. Full linked .text and
selected three-object .text are tracked separately. These are
host/emulator conditions, not QNX runtime performance or physical FPS.

Local GCC 14.2.0 / FFmpeg 7.1.6 host validation passed all 2,880 frames,
21,364,608 advances and allocation-trace parity. [Recorded host evidence](../evidence/r02bd_host_ablation.json)
also records linked .text and raw timing samples. Host optimized linked
.text was 98,593 B baseline, 101,153 B full inline, 100,065 B show-only
and 99,553 B flush-only. Four-sample host wall medians were effectively
equal; child CPU medians varied by fixture, with some individual samples
showing load variability. This is not robust speedup evidence.

Reproduce using the public pinned upstream source and existing test tools:

```sh
python3 tools/benchmark_r02bd.py /path/to/pinned/h264bsd host /tmp/bd-host.json
python3 tools/benchmark_r02bd.py /path/to/pinned/h264bsd sh4 /tmp/bd-sh4.json
```

For the separately licensed offline QNX SDK:
```sh
for mode in baseline inline show-only flush-only; do
  python3 tools/prepare_r02bd.py /path/to/pinned/h264bsd "/new/stage/$mode" "$mode"
done
# Stage tests/r02bb_bitstream.c and tools/check_r02bd_qnx.sh alongside
# the mode directories, verify a transfer checksum manifest, then run
# inside the authorized offline SDK environment only:
QNX_LICENSE_CONFIRMED=1 sh tools/check_r02bd_qnx.sh /staged /new/private/objects
```
No links or executable target files are produced. Public CI only checks
syntax of the native recipe; it does not have the proprietary compiler.

## Decision

Flush-only is the smaller opt-in native candidate but still increases
code size over baseline. Retain the baseline by default; no claim of
native QNX performance, complete native linking or target compatibility.
We need the separate strict native link/loader and verified spare-bench
runtime gate, including exact head unit identity/ZUSB, before proposing
any actual display-frame experiment. No target access, firmware changes,
coding or flashing.
