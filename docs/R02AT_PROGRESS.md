# R02AT — sustained synthetic decoder/session endurance

All inputs are locally generated trusted Baseline H.264; all display
surfaces and ownership observations are RAM models. No vehicle, ZUSB,
target firmware, native QNX, live phone, real USB or physical scanout.

## Design and acceptance

Reuse the R02AS lifecycle callbacks, R02Y guarded presenter and same
5 MiB explicit allocator without reinitializing the arena or controller.
Each of four rounds contains eight interrupted/clean old-stream scenarios
from R02AS, each followed by a complete fresh 30-frame stream, plus a
distinct 180-frame single-slice clip with periodic IDRs. The 180-frame
clip represents six seconds of source material at 30 fps, not a wall
clock playback measurement. It is fully decoded within one session and
not six copies of a 30-frame compressed stream.

Epochs 100–167 are strictly increasing. The old and first epoch are
probed during later active sessions. A deterministic epoch-dependent
feed schedule mixes 1-byte, 7-byte, 257-byte, 4093-byte, 64 KiB, 3-byte
and 1021-byte chunks. Every session must retire its modeled leases and
return to the exact five-buffer arena baseline; interrupted sessions
must not flush. Open/close, rejection, framing and feed counts are
independently checked. Final cleanup must leave zero active arena
allocations, failures or faults. Any reservation or live high-water
growth after the first full round is a failure for this fixed sequence.
The allocator's cumulative allocation count must continue growing as
allocations are reused; repeated identical scenario allocation counts
must match. This establishes only bounded fixture-specific reuse.

The verifier reads a pipe, compares every YUV byte and active ARGB1555
candidate byte to FFmpeg/scalar references and validates each frame's
retirement record, then checks each session summary and the final
cleanup summary. It hashes all capture bytes while reading rather than
storing multi-gigabyte captures. SHA-256 and entire summaries must match
between both strict ELF32 LE SH4 Linux CPU modes. Four configurations:
host O2, host ASan/UBSan, QEMU sh7750r and sh7785. LeakSanitizer is
disabled as before; explicit arena accounting detects retained private
allocations, not arbitrary process leaks.

Per configuration acceptance: 68 session openings/closures, 2,024
frame executions, 777,216,000 candidate pixels, four 180-frame sessions,
40 flushes, 532 stale operation rejections and fixed warmed-up arena
reservation. Across four configurations the matrix is 8,096 frames.

Local preflight: shell and Python syntax, original 127/33-record
fixtures and new 193-record/180-picture fixture generation and embedded
C compilation passed. The first CI attempt revealed the scalar oracle's deliberate 30-frame
limit. A separate compile-time 180-frame oracle was added while keeping
the original default strictly at 30. Local long YUV and packed outputs
were exactly 103,680,000 and 138,240,000 bytes.

## Observed results

[GitHub Actions run 52962864576](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/52962864576) passed both host and strict SH4 endurance steps. All four configurations completed four rounds (17 sessions/506 frames each).

| Metric | Host O2 + ASan/UBSan | SH7750R + SH7785 Linux | Total |
|---|---:|---:|---:|
| Confirmed opening/closure pairs | 136 | 136 | 272 |
| Frame executions and logical retirements | 4,048 | 4,048 | 8,096 |
| Active candidate pixels independently compared | 1,554,432,000 | 1,554,432,000 | 3,108,864,000 |
| Explicit flushes | 80 | 80 | 160 |
| Rejected stale calls | 1,064 | 1,064 | 2,128 |
| Delivered NAL record occurrences | 6,640 | 6,640 | 13,280 |
| Accepted feed calls | 2,278 | 2,278 | 4,556 |
| Injected consumer refusals | 8 | 8 | 16 |

Each process reported 917 cumulative arena allocations including the
five persistent buffers (228 allocation occurrences in each round),
1,785,024 live bytes in five blocks at every confirmed close, and zero
active blocks or bytes after final cleanup. Requested/reserved high-water
bytes were 4,484,476/4,484,512 on host and 4,424,204/4,424,256 on strict
SH4. Both stayed unchanged throughout rounds 2–4. All four reports
showed zero arena failures, faults, late reservation growth or retained
live bytes. Host optimized and sanitized captures matched SHA-256 and
summaries; the two SH4 CPU captures also matched SHA-256 and summaries.
Each capture comprised 2,720,361,952 bytes, exactly compared frame by
frame and processed incrementally; total 10,881,447,808 bytes. See
[recorded CI evidence](../evidence/r02at_endurance.json).

R02AS and the existing direct and synthetic streaming regressions also
passed on the same tested head commit. These measurements concern a
fixed sequence and private allocator only; not actual target RAM,
steady-state wall-clock performance, untrusted bitstreams or native QNX.

## Reproduce

With pinned h264bsd and dependencies as documented in R02AS:
```sh
bash run_r02y_pipeline_tests.sh /tmp/h264bsd host endurance
bash run_r02y_pipeline_tests.sh /tmp/h264bsd sh4 endurance
```

No result is a real FPS, physical head-unit memory figure, permission
to run on a head unit or guarantee of actual CarPlay compatibility.
