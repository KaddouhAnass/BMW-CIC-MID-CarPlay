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
reservation. Across four configurations the planned matrix is 8,096
frames. These are acceptance targets, not observed results until CI.

Local preflight: shell and Python syntax, original 127/33-record
fixtures and new 193-record/180-picture fixture generation and embedded
C compilation passed. Actual integrated verification is performed by
the dedicated GitHub Actions workflow.

## Reproduce

With pinned h264bsd and dependencies as documented in R02AS:
```sh
bash run_r02y_pipeline_tests.sh /tmp/h264bsd host endurance
bash run_r02y_pipeline_tests.sh /tmp/h264bsd sh4 endurance
```

No result is a real FPS, physical head-unit memory figure, permission
to run on a head unit or guarantee of actual CarPlay compatibility.
