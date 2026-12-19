# R02A — offline target-benchmark preparation

Date: 2026-12-19. **R02 remains in progress.** The current work does not
depend on the vehicle ZUSB, and does not touch a vehicle or generate firmware.
The exact ZUSB becomes mandatory before comparing against the actual installed
head unit or running any target-specific display experiment.

## What is new
- Retained the R01 conversion kernel as the reference. Added an experimental
  lookup-table kernel with a bounded unsigned quantization check, no additional
  heap allocation and approximately 5 KiB local lookup tables.
- Exhaustive comparison tested every 8-bit Y/U/V triplet with both BT.601 and
  BT.709: 33,554,432 pixels total. Matched the reference byte-for-byte; padded
  pitches, retained padding, invalid dimensions/strides/matrices/null output
  are checked. ASan/UBSan passed these tests with leak detection disabled.
- Standalone conversion-only benchmark, deterministic pseudo-random 800x480
  frame, warm-ups and five rounds with alternating kernel order.
- Standalone decoder benchmark: processes the original trusted 90-frame baseline
  fixture without writing 51.84 MB of decoded YUV to disk. Reports decode,
  drain, conversion, hashing and combined wall time separately; the raw
  frame buffers remain in process memory. Validates dimensions/profile/range
  and frame count. It is not designed for arbitrary untrusted input.
- Pinned h264bsd revision `42bcb5d753ad86d84903354bf3c68423c28adb7b` was
  independently fetched and all 55 C/header Git blob hashes verified. Dependency
  is not redistributed. R02 checks FNV-1a32 hashes against a host FFmpeg
  reference and between packed output kernels; FNV-1a is a comparison checksum,
  not cryptographic proof. R01 remains the full byte-for-byte decoder test.

## Host results (not vehicle FPS)
AMD EPYC 9V74 x86-64, GCC 14.2.0, `-O2`, FFmpeg 7.1.6. Host timings vary
with workload and scheduling; the pseudo-random synthetic frame and decoded
video are different workloads.

| Test | R01 reference | R02 candidate |
|---|---:|---:|
| Synthetic conversion BT.601, best of 5 x 80 | 3.461 ms | 3.423 ms |
| Synthetic conversion BT.709, best of 5 x 80 | 3.668 ms | 3.444 ms |
| Decoded-video conversion, mean of 90 | 1.123 ms | 1.085 ms |
| Decode, mean of 90 | 0.988 ms | 1.082 ms |
| Whole timed benchmark including hashing, mean | 3.649 ms | 3.793 ms |

These measurements do not establish a statistically significant or universal
speed-up. Both kernels remain available for target testing. Candidate power
consumption and cache behavior on SH4 are unknown. No combined FPS is inferred.
See the raw logs in `evidence/r02_host_conversion.log` and
`evidence/r02_host_decoder.log`.

## QNX SDK reconfirmation
The supplied installer archive's POSIX checksum matched its own manifest.
The embedded index was decompressed and selected GNU compiler/config/header
files matched their stored MD5 values. This is integrity consistency, not proof
of publisher authentication or licensing.

The installed SDK config to test is GCC **3.3.5, gcc_ntoshle** (SH4, little-endian),
not the default QNX x86 target. Its linker selects the QNX dynamic loader
`/usr/lib/ldqnx.so.2`. Its 32-bit Linux host qcc requires `/lib/ld-linux.so.2`,
`libpthread.so.0` and `libc.so.6`. The host interpreter is missing here;
the official Debian package endpoint did not respond and local package indexes
did not contain `libc6-i386`. No proprietary files were installed or
redistributed and no target compilation is claimed.

The supplied SDK's time header exposes CLOCK_MONOTONIC with QNX extensions.
The new benchmarks request `_QNX_SOURCE` on QNX while retaining POSIX timing
on ordinary hosts. Exact legacy header compatibility still requires a real
compiler run. The extracted SDK contains stdint types/SIZE_MAX. No exact
GF development header set is confirmed.

## Reproduce on a Linux host
```sh
sh run_host_tests.sh
sh run_r02_host_tests.sh 80
python3 tests/test_check_qnx_sh4_elf.py
# Separately obtain exact h264bsd commit, then:
sh run_r02_decoder_bench.sh /absolute/path/to/h264bsd
```

## Native build preparation (not yet executed on QNX toolchain)
Use a compatible **isolated** 32-bit Linux environment and a valid licensed
SDK; obtain runtime libraries from the OS distributor. For example, on a
supported x86_64 Debian setup, the distributor's 32-bit compatibility
runtime is a candidate (availability and actual binary compatibility must
be verified). Do not modify or replace a production system's loader.

Set the installed SDK's `QNX_HOST` and `QNX_TARGET` through its documented
environment mechanism. Verify the compiler variant listing, not just the
file name. Then run locally:
```sh
sh build_qnx_sh4_bench.sh
# Optionally add the separately acquired, pinned decoder:
sh build_qnx_sh4_bench.sh /absolute/path/to/h264bsd
```
This script explicitly selects `-V3.3.5,gcc_ntoshle`, builds standalone
programs in a temporary directory and validates an ELF32 little-endian
SH architecture plus the expected QNX dynamic loader. The ELF verifier's
seven synthetic positive/negative tests passed, but no native output exists
yet. SH subtype zero is permitted as unspecified and does not independently
prove SH4 instructions. Compiler options and target ABI must be confirmed
by a genuine build. Do not deploy any produced executable to an in-car
head unit; a separately authorized spare bench unit and rollback plan are
required for target execution.

## Work sequence
1. Continue licensed cross-compiler setup; target compilation is the next hard gate.
2. Verify target output, hashes, stack/memory footprint and timing using trusted
   synthetic fixture data on spare bench hardware.
3. Before hardware-specific execution, obtain and compare the real unit's ZUSB.
4. Validate the display layer and supported acceleration path only afterwards.

## Technical references
- QNX 6.3.0 SP3 qcc options: https://qdn.qnx.com/developers/docs/6.3.0SP3/neutrino/utilities/q/qcc.html
- QNX monotonic time discussion: https://www.qnx.com/developers/docs/6.3.2/neutrino/technotes/time.html
- h264bsd pinned source: https://github.com/oneam/h264bsd/tree/42bcb5d753ad86d84903354bf3c68423c28adb7b
- User-supplied SDK and R01 firmware comparison evidence (not redistributed).
