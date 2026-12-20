# R02O — QNX 6.3.2A rebuild and library comparison

2026-12-20. Ten SH4 benchmark executables linked in the upgraded development
VM. Each executable has 16 direct libc requirements. The reference boot
libc and the new SDK satisfy all 160 checks across the ten files. All
ten retained their previous sets of required symbols, kinds, bindings
and COPY sizes. The 160 checks repeat the same 16 names across variants.

## What changed

The original Momentics 6.3.0 SP3 VM was preserved and its SHA-256 checked
again. The isolated Linux/i386 guest used the Sun 1.4.2_19 runtime. An
initial upgrade attempt failed while configuring an unset QNX configuration
path. We discarded that result and installed on a fresh copy, using the
registered configuration directory and checking the SDK destination.
The official 6.3.2A installer completed. The offline guest could not open
the release notes in a browser. Online activation remains unverified.

After restarting, qconfig reported the SP3 base plus the Neutrino Core OS
6.3.2 package. The guest recorded ten successful links and shut down
cleanly. All 122 staged inputs matched the original R02M inputs byte for
byte. Both synthetic fixtures used the existing guest build script with
the GCC 3.3.5 gcc_ntoshle profile, explicit -m4 and -O2. The first build
directory was separate from the rebuild directory.

| Measurement | SP3 | SP3 plus Core OS 6.3.2A |
|---|---:|---:|
| SDK libc exported names | 1,704 | 1,733 |
| Matches among 1,717 reference libc exports | 1,685 | 1,715 |
| Reference names absent in SDK | 31 | 1 |
| Reference names with a different symbol kind | 1 | 1 |
| SDK-only names | 18 | 17 |
| Motion full_lut PT_LOAD memory sum (bytes) | 4,989,484 | 4,989,516 |

The export test checks name, symbol kind and data-object size. It cannot
establish function signatures, calling conventions or runtime binding.
The upgraded SDK lacks the reference object `__malloc_mmap_flags` and
marks `__movstrSI12_i4` as NOTYPE where the reference marks it FUNC.
Neither occurs in the benchmarks' imported symbols. All ten files are
ELF32 little-endian SH4 (flags 0x9), use `/usr/lib/ldqnx.so.2`, and have
one direct dependency on `libc.so.2`. Their PT_LOAD memory sums rose
by 16 or 32 bytes. This metric excludes runtime allocator and OS overhead.

## Graphics

The upgraded SDK contains a byte-identical copy of SP3's SH4 FFB library.
The SDK target tree search found neither `gf.h` nor `libgf.so*`. Using
the new libc, the reference GF library, io-display and FFB had 45, 108
and 4 unique import matches respectively. With the reference FFB the FPGA
driver has 85 unique matches and 3 ambiguous matches. Substituting SDK FFB
in the offline comparison gives 85 unique, 2 ambiguous and one missing
requirement, `ffb_ctx_blend_pixels`.

The reference already has the missing FFB function. This difference matters
when reproducing the graphics stack in a lab. It does not establish that a
client using GF must link FFB directly or replace the installed driver.
The next check is to compile against authorized GF client headers and
link libraries and compare those imports with the reference GF. The
[Linux Advanced Graphics TDK 2.0.0](https://qnx.com/download/feature.html?programid=14393)
is a candidate. Its exact compatibility remains open.

## Reproduce the offline comparison

Use private directories for the original and rebuilt artifacts. Each
directory should contain the five profile names under both motion/ and
multislice/. The tool checks baseline hashes against the R02M manifest
and validates the reference libc identity. Exit 0 means the static checks
passed, 1 indicates a contract change or unmatched requirement, and 2
indicates invalid inputs. It never executes the supplied files.

```sh
python3 -B tools/compare_qnx_profiles.py \
  /private/sp3-builds /private/core632-builds \
  /private/sp3/libc.so.2 /private/core632/libc.so.2 \
  /private/reference/libc.so.2 evidence/r02m_native_profiles.json
```

[Per-file results and graphics comparison](../evidence/r02o_sdk_comparison.json)

The full offline host regression passed with leak detection disabled.
All 87 Python tests passed, including eight synthetic matrix tests.
The [R02N Linux cross-emulator log](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/50617061924/job/156186113929)
reproduces R02D. Under both QEMU 7.2.22 and 10.0.13 the GCC 12.2
optimized build exits 24 at band validation while the GCC 14.2 build
passes. The old portability gate remains open. The underlying compiler
or toolchain cause has not been established.

The QNX executables have never run on a target. Display ownership,
physical unit identity, throughput, phone negotiation and audio remain
unverified. No vehicle connection or firmware change occurred.
