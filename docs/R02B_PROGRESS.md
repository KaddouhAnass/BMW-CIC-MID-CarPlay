# R02B — host compatibility gate and low-memory rendering

Date: 2026-12-19. R02 is still in progress. No ZUSB is needed for this offline
work; no head unit was contacted, and no QNX/SH4 executable or firmware image
has been built.

## New result: the SDK needs more than a runtime package

The previously inspected qcc is an ELF32 i386 Linux executable requiring
`/lib/ld-linux.so.2`, which remains absent. An independent, statically linked
i386 program that only exits with status zero returned Linux ENOEXEC
("Exec format error") in this workspace. The same result was reproduced with
an explicitly generated minimal ELF32/i386 test. This means this environment
cannot currently execute that class of binary, even without a dynamic loader;
the exact kernel/hosting configuration that rejects it is not established.
Installing libc6-i386 alone here would not address the independent failure.
The configured package manager also had no available libc6-i386 package index.

Added `tools/probe_qnx_host.py`, which independently checks i386 execution,
reads qcc's interpreter from its ELF headers, and optionally requests the
installed SDK's compiler variant listing. It does not run SDK code unless
explicitly requested and both checks pass. Five static parser tests passed.
See `evidence/r02b_host_preflight.json`. A successful preflight is only
a prerequisite: actual compilation may still fail due to license, tool
dependencies, compiler compatibility or SDK setup.

The proper next environment is a compatible isolated Linux x86 VM (or
equivalent trusted emulated environment) with a legitimate QNX Momentics
6.3 SDK installed and 32-bit executable support. On a supported Debian
amd64 VM, the distribution's libc6-i386 package supplies 32-bit libraries;
verify compatibility with the legacy SDK before use. Actual SDK compatibility
on any specific modern OS has not been demonstrated. Do not install old
SDK binaries on a production system or change the host loader.

On such a build VM, set QNX_HOST and QNX_TARGET using the SDK's installed
environment mechanism, then:
```sh
python3 tools/probe_qnx_host.py --qcc "$QNX_HOST/usr/bin/qcc" --run-qcc
sh build_qnx_sh4_bench.sh /absolute/path/to/h264bsd
```
The build recipe now prepares a minimal QNX/SH ABI smoke program, conversion
benchmark, band benchmark, and optionally the pinned decoder. Uses unique
output directories to avoid stale build artifacts. Static ELF checks now
also require a file-backed executable entry and mapped dynamic segment,
with 10 synthetic tests passed. The smoke program's runtime checks
(32-bit types, little-endian byte order and monotonic clock) are source-only
until genuinely compiled and executed in a separate lab. Neither the
script nor the smoke code accesses display, vehicle or storage devices.

## Low-memory rendering experiment

The reference frame format is 800x480 LE ARGB1555 (768,000 bytes).
The new `mid_render_bands` accepts even-height YUV420 row bands, verifies
entire input footprints before starting, and delivers packed pixels through
a synchronous sink callback. It allocates nothing internally and reuses
caller-owned temporary storage. It supports padded planes, partial final
bands, and stops immediately on sink failure. If a callback already
consumed earlier bands, they are not automatically undone. The real display
backend must use a verified owned staging surface and explicit commit/
hand-back if partial frames must never appear. This API is not a real GF
display backend.

| Band rows | Scratch bytes | Scratch reduction vs full frame | Calls/frame |
|---:|---:|---:|---:|
| 2 | 3,200 | 99.58% | 240 |
| 8 | 12,800 | 98.33% | 60 |
| 16 | 25,600 | 96.67% | 30 |
| 32 | 51,200 | 93.33% | 15 |
| 64 | 102,400 | 86.67% | 8 |
| 480 | 768,000 | 0% | 1 |

The 16-row mode uses 30x less output scratch (25 KiB vs 750 KiB). This does
NOT eliminate the input YUV frame, decoder reference pictures, sink storage,
or any device-owned full-frame surface. A CPU-copy sink can still incur
full-frame traffic and overhead. It is a memory-vs-callback tradeoff, not
a demonstrated FPS increase.

### Verification (host only)

- 80 geometry/band/matrix configurations matched the R01 reference frame
  byte-for-byte, including odd pitches, exact buffer bounds, untouched
  padding and scratch guards, invalid inputs, and simulated first or later
  sink failure. ASan/UBSan passed with leak detection disabled.
- Six band heights measured on synthetic 800x480 frames for both matrices.
  The timing sink merely counts callbacks; output hashes are checked
  separately outside the timed section. The test process retains a full
  comparison frame; it is not a whole-process memory benchmark.
- Integrated band16 into the trusted 90-frame H.264 fixture benchmark.
  Reference/candidate/full and band16 all match YUV FNV1a32 `117964b3` and
  packed-output FNV1a32 `e754699f`; YUV matches the independent FFmpeg hash.
  FNV is only a comparison checksum. For band16, packed hashing happens
  inside conversion, so conversion-only timings cannot be directly
  compared with the two full-frame kernels. No statistically reliable
  throughput gain is claimed. No real display/transport measured.
- The three portable renderer modules compiled as 32-bit i386 relocatable
  objects using GCC 14.2 `-m32 -ffreestanding`. Those are NOT SH4/QNX
  artifacts and were never executed.

Raw logs: `evidence/r02b_band_host.log`, `r02b_decoder.log`,
`r02b_sanitizer.log`, `r02b_i386_compile.log` (in evidence directory),
`r02b_elf_verifier.log`, `r02b_preflight_tests.log`.

Reproduce:
```sh
./run_r02b_host_tests.sh 80
./run_r02_decoder_bench.sh /absolute/path/to/h264bsd
```

## Graphics ABI notes

The supplied QNX installer index contains `graphics/display.h`,
`graphics/draw.h`, `graphics/vid.h` and SH little-endian libdisputil.so.2 /
libgri.so.2 paths. The exact GF application API development headers and
libgf import library were not found in the index scan. DDK driver headers
are not a substitute for the GF application ABI used by the reference BMW
libgf.so.1. Do not guess structures or call signatures. Existing FPGA
blitter or GPU capability remains unverified; keep the safe offline
sink abstraction separate from any future real surface backend.

## Next gate

1. Obtain an isolated compatible build environment; actual compilation
   must pass the new preflight and linker/ELF checks.
2. Reproduce the native build and assess section sizes, stack and symbols;
   a link alone does not prove compatibility with the target.
3. Confirm exact target ZUSB and GF ABI before any spare-unit execution.
4. Measure real decoder and surface throughput on spare bench hardware;
   defer actual phone transport, display integration and car deployment
   until these gates are satisfied.

Sources:
- Debian libc6-i386 package: https://packages.debian.org/trixie/libs/libc6-i386
- QNX 6.3.0 SP3 qcc: https://qdn.qnx.com/developers/docs/6.3.0SP3/neutrino/utilities/q/qcc.html
- QNX SDK environment: https://www.qnx.com/developers/docs/6.3.0SP3/ide_en/user_guide/concepts.html
- QNX legacy graphics DDK: https://www.qnx.com/developers/docs/6.3.0SP3/ddk_en/graphics/writing.html
- Supplied SDK index (proprietary payload not distributed).
