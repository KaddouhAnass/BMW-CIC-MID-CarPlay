# R02AR — Synthetic streaming receiver to guarded RAM frame pipeline

Date: 2026-12-31. **Offline trusted generated media only.** This is not a
CarPlay implementation, live transport adapter, QNX executable, real GF
display or installable/flashable artifact. No vehicle connection.

## Design

R02AJ reassembled opaque framed records; R02Y decoded complete fixtures
into two padded RAM surfaces with modeled ownership, completion, priority
and hand-back gates. The new `src/mid_nal_stream.{h,c}` connects the
receiver to a synchronous mutable-NAL consumer. One complete raw H.264
NAL (no Annex B prefix) is carried per original project-local 4-byte
big-endian length record. This is not Apple framing. Only ordinary
generated Baseline NAL types 1, 5, 6, 7, 8 and 9 are admitted; invalid
header, unescaped start-code sequences and invalid prevention bytes reject
the record and latch the receiver. This limited lexical check cannot
validate an arbitrary H.264 bitstream or safely admit untrusted media.

The pinned h264bsd byte-stream extractor removes emulation prevention
bytes in place. Its top-level decoder can request the same NAL pointer
again without consuming bytes (e.g. headers ready). The adapter therefore
copies each complete record into a distinct mutable workspace, zeros 64
padding bytes, and calls its consumer synchronously. The integration
retries the same address and length at most four times before failing.
It requires full consumption on the final call and does not accumulate a
complete compressed stream in the runtime arena. The caller must reset
decoder state for every future session; R02AR uses a fresh process for
each case. No callback reentry, retaining pointers, concurrency or
live/untrusted inputs. A rejected consumer never advances statistics or
authorizes later records; already completed frames cannot be rolled back.
No flush unless the framed input ends cleanly.

The integration reuses the original guarded R02Y presenter, retirement
checks, front/padding canaries and independent FFmpeg YUV420P/scalar
ARGB1555 oracle. The original direct fixture path remains the default.
The new Python sender splits **locally generated** Annex B into raw NAL
records, embeds only the synthetic wire array, and records counts and
digest. Test profiles deliver every byte separately or up to 64 KiB per
feed (coalescing records). This checks segmentation, not real latency,
transfer rate or USB semantics. The stream path reserves 64 KiB receive
space, 64 KiB + 64 bytes mutable decoder input, and 64 boundary-canary
bytes across both allocations, inside the existing 5 MiB test arena.
The embedded test fixture is program data outside that accounting.

## Tests

Local optimized and ASan/UBSan adapter tests each passed 19,975
assertions (all two-cut partitions of a two-record fixture, basic NAL
validation, disjoint buffers, mutable borrow, padding, stale epochs and
consumer failure). Local generated source fixtures had 33 motion NALs and
127 multislice NALs, with respective maxima 12,490 and 4,881 bytes on
the local FFmpeg version. CI generates its own fixtures and checks the
actual manifest; hashes can differ across encoder versions.

The CI matrix: 2 fixtures x 2 priority modes x 2 fragmentation profiles
on optimized and sanitized host and strict ELF32 little-endian SH4 Linux
user emulation (SH7750R and SH7785). Each 30-frame run must match all
decoded YUV bytes and all 384,000 active candidate pixels per frame,
plus independent transaction records, expected receipt counts, zero
live arena allocations/failures/faults, and bounded same-address retries.
Both SH4 CPU captures must also match byte-for-byte.

## Observed results

[GitHub Actions run 52958139950](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/52958139950) passed both host and strict SH4 streaming steps and both adapter unit configurations.

| Metric | Host optimized + sanitized | SH7750R + SH7785 Linux | Total |
|---|---:|---:|---:|
| Fixture/profile/priority cases | 16 | 16 | 32 |
| Full frame executions | 480 | 480 | 960 |
| Independently compared candidate pixels | 184,320,000 | 184,320,000 | 368,640,000 |
| Modeled publications/restorations | 432 | 432 | 864 |
| Clean prepublication priority stops | 48 | 48 | 96 |
| Logical retirements | 480 | 480 | 960 |

All 2,560 delivered NAL record occurrences passed, with 2,089,016 feed
calls across the 32 runs. Each run observed exactly one same-address
decoder retry; maximum NAL size was 12,490 bytes. Eight SH4 CPU pairs
matched full capture bytes. All stream captures matched independent
FFmpeg/scalar oracles and corresponding fixture/YUV/ARGB1555 digests and
publication/retirement counts from 16 direct-input case reports
([R02Y CI run 52958139728](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/52958139728)),
with zero mismatched case groups. See [recorded CI evidence](../evidence/r02ar_stream_pipeline.json).

Worst host arena requested/reserved: 4,484,476 / 4,484,512 bytes.
Worst strict SH4 requested/reserved: 4,424,204 / 4,424,256 bytes.
Every run had zero live arena bytes, allocation failures and faults at
cleanup. This is fixture accounting within a 5 MiB arena, not physical
target RAM, steady-state throughput or measured playback FPS.

These are modeled publications, not physical frames; no real FPS, free
target RAM or QNX runtime result.

## Reproduce

With pinned public h264bsd source at
`42bcb5d753ad86d84903354bf3c68423c28adb7b` (55 upstream blobs verified
by existing preparation tool), FFmpeg, C compilers and QEMU:
```sh
bash run_r02y_pipeline_tests.sh /tmp/h264bsd host stream
bash run_r02y_pipeline_tests.sh /tmp/h264bsd sh4 stream
```
Existing direct input tests are unchanged by omission of third arg.

## Remaining gates

R02AS can investigate deterministic interrupted-stream/reset behavior on
trusted fixtures, before longer R02AT memory/stability checks. Real USB
routing/ownership, authorized receiver identity/protocol, actual installed
ZUSB, compatible native QNX and separate bench recovery, authentic GF
mapping/first frame, and hardware performance remain unresolved.
