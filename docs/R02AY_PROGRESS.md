# R02AY — Memory pressure and optional immutable LUT renderer

2027-01-02. Offline only: no QNX native runtime, vehicle, device/graphics
access, untrusted bitstream, phone or physical frame. Prior native binaries
are not recompiled in this revision. Default renderer and allocator cap do
not change.

## Observed memory pressure of the scheduled fixture

Independently extracted the 16 complete R02AV_RESULT records from
[the successful R02AV workflow on R02AX's PR](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/53289761007).
Both host configurations and both SH4 CPU models match their respective
architecture's four case reports. See the
[recorded prior allocator evidence](../evidence/r02ay_prior_arena.json).
The most demanding of the four cases gives:

| Arena quantity | x86-64 host | Strict SH4 Linux |
|---|---:|---:|
| Allocator capacity | 5,242,880 | 5,242,880 |
| Persistent requested bytes (six blocks) | 2,361,056 | 2,361,056 |
| Peak requested bytes | 5,060,508 | 5,000,236 |
| Reserved extent high-water | 5,060,544 | 5,000,288 |
| Headroom below cap | 182,336 | 242,592 |
| Reserved / cap | 96.52% | 95.37% |

The six persistent test allocations are two guarded NAL buffers (65,568
and 65,632 bytes), two padded RAM mock surfaces (798,752 and 829,472),
a 16-row band (25,600), and the guarded waiting/active YUV slot (576,032).
The SH4 peak requested bytes beyond this baseline are 2,639,180. These
are not measurements of the actual GF/DMA surfaces or installed unit
memory. A 4.75 MiB cap would be smaller than the recorded SH4 extent
high-water by 19,552 bytes: simply lowering the cap is not justified.
No failing low-cap decoder run is attempted. The owner slot and factory
surface guards are retained; removing them for a memory number would
not demonstrate production viability.

Historical R02M host-only 30-frame normal throughput medians (different,
older full_lut two-surface profile) were 33.91 ms decode / 29.61 ms staged
present for motion and 27.77 / 26.36 ms for multislice. Its verification
took 47.75 / 46.67 ms respectively. These distinguish likely work areas,
but are neither current pipeline nor target timings.

## Candidate converter

The optional compile flag `MID_FAST_CONST_TABLES` replaces the five
256-entry per-call stack tables in the existing integer converter with
nine immutable tables: shared luma and four chroma tables for each
matrix. The entries use exactly the existing BT.601/BT.709 integer
expressions and the existing quantization, validation, pixel loop and
band sink. There is no global mutable table, initialization race, on-device
write or changed renderer ownership rule. The coefficient tables occupy
9,216 bytes for 32-bit int, versus 5,120 bytes of per-call table storage.
The trade-off is static read-only data/cache pressure; this does not
reduce the private decoder arena. The old default build remains intact.

Host ASan/UBSan (leak detector disabled as in earlier tests) passed the
existing exhaustive 33,554,432 matrix/Y/U/V combinations, padded input
and rejection tests, and 80 band, geometry, padding, sink-failure cases.
On local GCC 14.2 x86-64 -O2, the compiler-reported converter stack use
was 5,264 versus 224 bytes; converter object file size was 3,168 vs
12,632 bytes (includes ELF overhead, not loaded size).

## Benchmark procedure / observed host results

New standalone renderer bench uses fixed pseudorandom YUV420 800x480
planes, both matrices, three even band heights, and a synchronous copy
into private RAM. Each run converts 48 frames (24 per matrix), checks
sink order on every band and records full-frame FNV digests after both
matrices. Separate exhaustive tests independently compare real bytes.
Each renderer is warmed up per band/profile, then measured three times
alternating execution direction. Host wall and child CPU times include
process startup, input initialization, RAM copy and final digest.
No decoder or I/O is part of this isolated timing. Scalar, stack LUT
and constant LUT variants have matching digests, separately checked
across both strict base-SH4 Linux CPU models in CI.

| Band rows | Scratch bytes | Host stack LUT median wall / 48 frames | Host const LUT median wall / 48 frames |
|---:|---:|---:|---:|
| 2 | 3,200 | 170.30 ms | 165.51 ms |
| 16 | 25,600 | 170.31 ms | 162.70 ms |
| 64 | 102,400 | 174.49 ms | 163.70 ms |

See [host raw measurement report](../evidence/r02ay_host_renderer.json).
This shared host result is modest and environment-dependent; no pass/fail
speed threshold is imposed. QEMU measures *host* elapsed/CPU time for
instruction translation and test memory copies, not SH7785 cycles or
real target FPS. The freestanding SH4 test memcpy is deliberately not
the real QNX libc. All benchmark profiles keep output digest parity;
the scalar binary links the unused fast object, so only stack versus
const object's stack/size should be compared. Candidate integrated
scheduled tests are separately enabled only in the original synthetic
harness and verified against the prior FFmpeg and scalar oracles.

## Reproduction

```sh
python3 tools/benchmark_r02ay.py host /tmp/r02ay-host.json
python3 tools/benchmark_r02ay.py sh4 /tmp/r02ay-sh4.json
R02AY_CONST_TABLES=1 bash run_r02y_pipeline_tests.sh /path/to/pinned/h264bsd host scheduled
R02AY_CONST_TABLES=1 bash run_r02y_pipeline_tests.sh /path/to/pinned/h264bsd sh4 scheduled
```

The dedicated workflow repeats the candidate tests and preserves timing
reports in its logs. Native QNX rebuild, actual SH7785 RAM/CPU,
first physical frame, GF ownership and authorized USB/phone transport
remain open. Prefer the unchanged default until isolated target
benchmark evidence justifies selecting a candidate.
