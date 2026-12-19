# R02E — integrated decoder and renderer on base SH4

Date: 2026-12-19. Offline research only. No real iPhone, video transport,
graphics device, native QNX binary, firmware modification or ECU access.

## Test design

R02D established a working strict base-SH4 Linux GCC 14/QEMU path. The R02E
harness now compiles the full pinned, locally corrected h264bsd decoder and
renderer into a freestanding executable. The test invokes no cross-glibc
functions: memory primitives, a bounded test allocator and a Linux stdout
syscall are supplied locally. This is deliberately not a QNX backend.

Two locally generated 800x480, 30 fps, 30-frame limited-range constrained
baseline fixtures are embedded at build time. The second has four slices
and shorter GOPs. No command-line input or external media is accepted by the
test executable. Each fixture is decoded independently in three modes:
full reference frame, full fast candidate and 16-row band output. Each run
writes decoded YUV420P followed by packed little-endian ARGB1555 for every
frame, then a fixed-size metadata trailer. The band mode writes rows
directly to the test output, not to a real staging surface.

The host compares every byte of the decoded YUV against FFmpeg's decode of
the exact fixture, and every packed byte against an independent scalar
BT.601 host oracle that does not link the renderer. Frame counts, dimensions,
stream profile, complete byte lengths and no trailing bytes are mandatory.
SHA256 is also reported for traceability; it is not used instead of byte
comparison. On SH4, all decoder/renderer objects and final ELF must be
ELF32, little endian, SuperH, base SH4 flags 0x9, with no ELF interpreter.

The test allocator has a fixed configurable 4 MiB default static capacity (the first run used 32 MiB), 16-byte alignment
and at most 256 extents. It reuses freed extents without coalescing, tracks
requested live high-water and reserved extent bytes, rejects overflow and
records invalid/free errors. This is **not** a production allocator. The
reported peak covers intercepted decoder allocations, compressed fixture
copy and packed buffer, not the fixed reserved arena, decoder static storage,
stack, ELF mappings, display surfaces or actual iDrive/QNX use. Allocation
accounting requires zero live allocations, failures and faults at shutdown.
Host sanitizer checks cannot necessarily catch out-of-bounds access between
allocations inside a single static arena; this is not a security review.

## Reproduce

```sh
bash run_r02e_decoder_pipeline.sh /absolute/path/to/h264bsd host
bash run_r02e_decoder_pipeline.sh /absolute/path/to/h264bsd sh4
```

Host mode uses fail-fast ASan/UBSan. SH4 mode uses GCC 14 and QEMU (Debian
Trixie in CI), strict base SH4 `-O2`. The new workflow has read-only repo
access and builds with the public dependency at its exact pin. No binaries,
fixture media, proprietary resources or QNX SDK are committed or published.

## Host result

All six local host runs passed: 180 frame decodes across two different
fixtures and three conversion modes. Each output matched the independent
references, and the tracked allocations were fully released. See
[evidence/r02e_host_pipeline.log](../evidence/r02e_host_pipeline.log).
Local leak sanitizer is disabled due to ptrace; arena accounting, ASan and
UBSan are active. The first independent SH4 CI run also passed; see below.

## First integrated SH4 result: PASS

[Actions run 50542616345](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/50542616345/job/155953635498)
built the actual decoder and all three rendering paths with GCC 14.2.0
and ran the strict optimized little-endian base SH4 Linux binaries on
QEMU 10.0.13, SH7750R model. All six executions passed (180 decoded
frame executions across 60 unique source frames). For each execution,
17,280,000 decoded YUV bytes and 23,040,000 packed bytes matched
their independent host references exactly. Across all runs,
241,920,000 bytes were compared. No allocation leak or allocator fault
was reported. See [SH4 log](../evidence/r02e_sh4_pipeline.log).

| Fixture | Full reference / fast peak requested | Band16 peak requested | Difference |
|---|---:|---:|---:|
| Motion | 3,567,128 B | 2,824,728 B | 742,400 B |
| Multislice | 3,507,434 B | 2,765,034 B | 742,400 B |

The band output buffer uses 25,600 bytes instead of 768,000: 30x smaller,
or 96.67% less scratch. Peak requested memory covers tracked allocations
only, excluding actual display storage and the fixed 32 MiB arena
reservation used in this first experimental run. It does not prove actual
CIC MID RAM usage or real-time decode throughput.

## Tight heap-cap follow-up

Both the 4 MiB full-mode and 3 MiB band-only tests use actual fixed-size
static arenas. The 32 MiB first run can be reproduced by setting
`R02E_HEAP_MIB=32`. Seven tests now verify that the byte oracle fails on
corruption, truncation, extra bytes, wrong mode/capacity and bad allocation
accounting. The following checks are being run:

```sh
bash run_r02e_decoder_pipeline.sh /absolute/path/to/h264bsd sh4
R02E_HEAP_MIB=3 R02E_RUN_MODES=band bash run_r02e_decoder_pipeline.sh /absolute/path/to/h264bsd sh4
```

These are more stringent heap *capacity* experiments, not total memory
budgets. A real unit still needs native QNX compatibility, target memory
limits, target timing and graphics validation.

## Constrained heap results: PASS

[Actions run 50542862507](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/50542862507/job/155954412491)
passed every gate. The exact same two synthetic 800x480 fixtures, compiled
and run independently under GCC 14.2.0/QEMU 10.0.13, were exercised in the
three modes with a 4 MiB capacity (180 frame executions), then band16 only
with a 3 MiB capacity (60 frame executions). All 240 frame executions
matched the two byte oracles; total byte comparison 322,560,000 bytes.
The 4 MiB host sanitizer run also passed all six combinations. The seven
negative oracle tests passed in both CI invocations.

| Fixture / mode | Fixed heap capacity | Peak requested | Reserved extent high-water | Live after shutdown |
|---|---:|---:|---:|---:|
| Motion, full/fast | 4,194,304 B | 3,567,128 B | 3,567,184 B | 0 B |
| Multislice, full/fast | 4,194,304 B | 3,507,434 B | 3,507,488 B | 0 B |
| Motion, band16 | 3,145,728 B | 2,824,728 B | 2,824,784 B | 0 B |
| Multislice, band16 | 3,145,728 B | 2,765,034 B | 2,765,088 B | 0 B |

The band case reached 2.69 MiB peak tracked live allocations in the motion
fixture, within the fixed 3 MiB arena. The full frame paths reached 3.40 MiB
under 4 MiB. This does not account for static storage, stack, executable,
display or iDrive. These are correctness/footprint results for trusted
fixtures, not actual head-unit FPS, a production heap, or native QNX
compatibility. There are 60 unique source frames, repeated across modes
and capacity tests.

- [Constrained SH4 CI log](../evidence/r02e_sh4_constrained.log)
- [Constrained local host log](../evidence/r02e_host_constrained.log)

R02E integrated Linux SH4 correctness and bounded test-heap gates are
complete. R02 remains open for the native QNX toolchain and spare-unit
benchmark. The next offline gate is an integrated decoder-to-transactional
staging contract with bounded frame lifecycle (drops, cancellation and
reset), plus reproducible timing instrumentation for future native
benchmarks. Do not interpret QEMU wall clock as target FPS.
