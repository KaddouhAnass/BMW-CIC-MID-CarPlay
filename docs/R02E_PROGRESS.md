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

The test allocator has a fixed 32 MiB static capacity, 16-byte alignment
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
UBSan are active. The SH4 result is pending its independent CI run.
