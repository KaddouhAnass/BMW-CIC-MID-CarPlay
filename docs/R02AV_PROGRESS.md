# R02AV — Owned frame scheduling integration

Scope: deterministic synthetic media, private RAM only. No QNX runtime, native
GF access, vehicle bus, device discovery, USB or actual phone transport.

R02AU's metadata scheduler now controls complete-record admission and output
selection within the R02AS stream session and R02Y pinned decoder / guarded
RAM presenter. The decoder output is borrowed only synchronously: a selected
frame is copied into an independent 576,000-byte 800×480 YUV420 allocation.
A single slot changes from empty to waiting to active; replacement requires
matching discard, and uncertain retirement locks the slot. No concurrent
decoder and presenter execution or double buffering is claimed. The harness
checks the slot canaries and zeroing after discard/retirement.

A generated source retains a complete next NAL until credit is granted,
then fragments it at 1, 3 and up to 4,093 bytes. All complete compressed NALs
are delivered in order, including those whose decoded outputs are dropped.
A separate terminal work credit permits delayed output only on explicit
clean EOF. A partial header abort never flushes. Restart uses a visually
different fixture and higher epoch; stale source, scheduler and slot
operations are rejected.

| Profile | Intended coverage |
|---|---|
| 0 | Immediate synchronous rendering of all decoder outputs |
| 1 | Delayed selection and latest-waiting replacement across decoder calls |
| 2 | Priority-held admission, priority drops and age expiry after a synthetic stall |
| 3 | Partial-record abort, slot discard, and clean new-epoch restart |

Independent verification reconstructs the scheduler state for every event,
reconstructs the trusted record/fragment counts, compares **all** decoded
YUV bytes to FFmpeg and compares **selected** copied YUV plus active
ARGB1555 candidate pixels to the scalar reference. A modeled skipped
publication is still a candidate comparison, not a real displayed frame.
Each completed transaction must match the epoch/frame ID, copy provenance
and confirmed mock retirement. Both strict base-SH4 Linux models must
produce identical complete trace hashes and accounting reports.

The test retains the previous 5 MiB arena limit. The expected persistent
baseline is 2,361,056 bytes in six blocks including the new protected slot.
Actual peak/reserved bytes, case counts and cleanup are recorded by the
dedicated CI verifier and review record. The host slot tests cover copy
independence, stale/overlapping input, active overwrite refusal, confirmed
wipe and uncertain retirement. Reproduce using the pinned public decoder:
```sh
bash run_r02y_pipeline_tests.sh /path/to/pinned/h264bsd host scheduled
bash run_r02y_pipeline_tests.sh /path/to/pinned/h264bsd sh4 scheduled
```

Remaining blockers: exact installed target identity, native ABI/loader,
actual target RAM and throughput, GF ownership/mapping/hand-back, physical
USB routing and authorized phone transport. The 5 MiB arena excludes
process code, stack, OS and other head-unit services; its occupancy is
not a measurement of available head-unit RAM. Synthetic time is not FPS.
No firmware, installation or in-car execution is supplied.
