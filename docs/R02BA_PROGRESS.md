# R02BA — Decoder CPU/code-size compiler candidates

## Scope and motivation

R02AZ measured decoder reference-picture allocation pressure. R02BA investigates
whether unchanged decoder logic can consume less CPU, without suppressing
picture output, reducing reference counts, skipping filters, or changing the
native runtime build. This is an offline compiler experiment; not a QNX
executable, verified CIC MID performance, or live phone negotiation.

A local exploratory, instrumented GCC/gprof run of 4 × 60 frames of each
three-reference stream found many repeated decoder calls, including about 1.48
million ShowBits32, 1.41 million FlushBits, 0.61 million residual CAVLC and
0.36 million inter-prediction calls for the motion stream. The sampling run was
short (only 16 samples per family) and instrumented, so its percentages are not
a credible hardware bottleneck ranking. Deblocking, reconstruction and
parsing all warrant attention. This motivates looking at compiler optimization
and cross-translation-unit inlining before changing decoder algorithms.

## Experiment

Retain the R02AZ source lock, its existing seven-site UB patch, two generated
800×480 stream families at each of three independently verified SPS reference
limits, two complete decode sessions per stream, guarded NAL input and 5 MiB
arena model. Existing production flags remain unchanged.

Compare three GCC decoder-only configurations:
- Baseline: established optimized -O2 build.
- O3: decoder objects compiled with -O3.
- LTO: decoder objects compiled with -flto and linked using -O2 -flto (SH4
  target and freestanding options retained at link time). Non-decoder
  objects remain ordinary separately compiled objects.

The host sanitizer configurations retain ASan/UBSan; the baseline uses
-O1, O3 uses -O3 for decoder objects, and LTO uses -O1 -flto on decoder
objects with -O2 -flto at link. No candidate is deployed or made the default.

For every fixture and configuration, reuse the R02AZ checker: compare each
pixel byte against the independently decoded FFmpeg oracle and replay every
allocation/free event. Assert identical capture and allocation traces between
all candidates and both test builds/CPU models for the architecture. In CI,
validate strict ELF32 LE SH4 flag 0x9 and no dynamic interpreter, then verify
capture digests across host and SH4. Code sections are measured from ELF
section headers, not compressed files or proprietary head-unit RAM.

Timing: for the two three-reference fixtures per model, warm each executable
then rotate three candidates over five repeats each. Measure median child CPU
(user + system) and wall time as separate observations. Timed runs send
stdout to /dev/null (the full exact-frame validation runs use capture files).
Timing includes decode, harness/trace, process startup and output calls; SH4
additionally includes QEMU translation/host emulation. Timing is informational,
not a CI pass/fail threshold or native frame rate.

## Verified local host results

GCC 14.2.0, FFmpeg 7.1.6, Linux host: **2,160 exact frames** (6 streams × 3
candidates × 2 sessions × 30 frames × 2 build types). All allocation traces
match. Detailed report: [r02ba_host_compiler.json](../evidence/r02ba_host_compiler.json).
Local ELF section sizes were cross-checked with readelf; local timing is one
sample set and may vary. Host optimization observations:

| Candidate | .text bytes | Motion child CPU median (ms) | Multislice child CPU median (ms) |
|---|---:|---:|---:|
| Baseline | 98,593 | 61.362 | 52.691 |
| O3 | 136,737 | 58.314 | 51.810 |
| LTO | 94,113 | 55.679 | 48.373 |

O3 increased code section size ~38.7%, with ~5.0% and ~1.7% lower median
child CPU in these two observations. LTO reduced code size ~4.5% and median
child CPU ~9.3% and ~8.2%. Wall medians were close, so these are not verified
end-to-end wall-time improvements. The .bss and arena allocation trace did
not change in optimized host candidates. The strict SH4 measurements are
performed by the new CI workflow and will be recorded with its run.

## Limitations and decision

The compiler build flags use modern Linux GCC tooling. They have not been
validated with the licensed QNX 6.3.x SH4 SDK/linker, and LTO may not be
available in that historical compiler. No compatibility with native QNX ABI,
graphics, actual CIC MID performance, cache behavior, process RAM, stack,
or phone transport has been established by these tests. No timing-based
selection is made unless separately confirmed on native hardware. Leave
the default decoder and renderer unchanged. The exact vehicle ZUSB is
still required before any on-unit compatibility assessment; no OBD, vehicle
connection, ECU programming, or flashing is performed here.

## Reproduce

Use public h264bsd pinned at commit
`42bcb5d753ad86d84903354bf3c68423c28adb7b`, GCC, FFmpeg/libx264,
Python 3 and binutils (SH4 additionally cross GCC and QEMU user mode).

```sh
python3 tools/benchmark_r02ba.py /path/to/pinned/h264bsd host /tmp/ba-host.json
python3 tools/benchmark_r02ba.py /path/to/pinned/h264bsd sh4 /tmp/ba-sh4.json
```
