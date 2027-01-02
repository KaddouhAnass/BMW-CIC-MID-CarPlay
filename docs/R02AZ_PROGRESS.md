# R02AZ — Trace decoder allocation pressure and evaluate reference-picture count

## Scope

Offline research only. R02AY showed limited arena headroom and reduced optional
renderer stack demand. R02AZ asks where the decoder allocates its memory, and
whether a valid lower-reference encoded stream can reduce this demand. No
production code, runtime default, source lock, decoder patch, target executable,
vehicle settings, or transport implementation changes. No proprietary inputs.

The pinned h264bsd source allocates a decoded picture in
`h264bsd_dpb.c:1026`: macroblock count × 384 + 32 + 15 bytes. At 800×480 this
is 576,047 bytes per picture. With no reordering, the allocation loop reserves
`max(max_num_ref_frames, 1) + 1` picture blocks. The reference limit is
signalled by the encoder's SPS, not manually reduced inside the decoder.

## Method

- Generate two 30-frame 800×480 baseline H.264 fixtures (motion and multislice),
  separately encoded with 1, 2 and 3 reference frames, no B frames.
  FFmpeg's trace_headers independently confirms every SPS reference limit.
- Keep all original pinned source blobs verified, with the previously reviewed
  seven-site deblocking patch. Instrument allocations at their source call sites
  using an include-time wrapper, with the existing 5 MiB first-fit arena.
- Reserve the same six persistent block sizes as the prior scheduled fixture
  (2,361,056 bytes). Two guarded NAL buffers are used; the other four are
  sentinel-filled **reservations**, not active rendering/scheduler surfaces.
  Trace counters, static decoder storage, allocator metadata, executable,
  fixture and stack are outside this arena, so this is not total process RAM.
- Run two successive sessions per fixture, compare every output YUV frame
  byte-for-byte against the FFmpeg reference for that exact bitstream, and
  independently replay each allocation/free event in Python. Validate
  reference-picture allocation count, first-fit reserve, maximum live bytes,
  end-of-session baseline, no arena failures/faults, zero final live allocations
  and guard/sentinel integrity. The test asserts host optimized/sanitized
  parity and is configured to compare results on both strict SH4 CPU models.
- Reporting uses the arena's reserved extent high-water mark (not merely
  requested live bytes). It is a model, not a hardware memory budget.

## Verified local host results

Two successive sessions per stream × six streams × two builds = **720 exact
frames** on the host, including ASan/UBSan. The host traces match between
builds. Detailed source-site groups and digests:
[evidence/r02az_host_allocations.json](../evidence/r02az_host_allocations.json).

| Stream | SPS reference frames | Picture blocks | Peak live B | Reserved B | Free reserve B |
|---|---:|---:|---:|---:|---:|
| Motion | 1 | 2 | 3,907,414 | 3,907,440 | 1,335,440 |
| Motion | 2 | 3 | 4,483,485 | 4,483,520 | 759,360 |
| Motion | 3 | 4 | 5,059,556 | 5,059,584 | 183,296 |
| Multislice | 1 | 2 | 3,908,366 | 3,908,400 | 1,334,480 |
| Multislice | 2 | 3 | 4,484,437 | 4,484,480 | 758,400 |
| Multislice | 3 | 4 | 5,060,508 | 5,060,544 | 182,336 |

Within either family, 3 → 1 reference frames saves **1,152,144 bytes** of
reserved extent space (~1.10 MiB). This is a controlled host experiment;
the prior R02AY figures were a different scheduled test on a 32-bit
emulator, not interchangeable with these 64-bit numbers. Strict SH4
validation is defined by the new CI workflow, which will print the
actual SH4 measurements and cross-check decoded output digests.

## Limitations and next decision

The original default remains unchanged. Reference count is configured in
the **encoder**: neither overriding SPS nor silently discarding needed pictures
is a safe optimization. A real phone may choose different references, profiles,
sizes, bitrates and slices. Different encoded streams need not have identical
decoded pixels or quality; this experiment establishes decoder correctness
against each stream's own oracle, not equal quality, a bitrate saving or FPS.
Do not infer native QNX GF availability, memory budget, live phone negotiation,
hardware decode, or first-frame readiness from Linux/QEMU. Before testing a
real unit, establish exact ZUSB/firmware identity and a supported read-only
access path. No vehicle connection/coding/flashing is needed for R02AZ.

## Reproduce

Use the public source pinned at `42bcb5d753ad86d84903354bf3c68423c28adb7b`.
With GCC, Python, FFmpeg/libx264 (and for SH4, cross GCC and QEMU user mode):

```sh
python3 tools/benchmark_r02az.py /path/to/pinned/h264bsd host /tmp/az-host.json
python3 tools/benchmark_r02az.py /path/to/pinned/h264bsd sh4 /tmp/az-sh4.json
```
