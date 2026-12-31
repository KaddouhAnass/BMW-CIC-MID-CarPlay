# R02AU — bounded decoded-frame scheduling and input admission

Date: 2026-12-31. **Metadata-only synthetic policy.** There is no live
receiver, real clock, byte queue, video buffer allocation, concurrency,
QNX/GF/display operation, vehicle connection, ZUSB or firmware change.

## Design

The new C99 `mid_scheduler` is a serialized state machine, separate
from R02AS lifecycle and R02Y presentation guards. It grants at most
one complete compressed-record credit; only matching completion
retires that credit. Record IDs are contiguous starting at one.
If busy, the source must wait without skipping records. The workload
models a cooperative source retaining at most its next item;
there is no claim about real USB or network backpressure, buffering,
sender behavior or CarPlay protocol. If actual ingress cannot pause,
a separately reviewed session shutdown is needed, not arbitrary
compressed H.264 record loss. Flush behavior remains in R02AS.

Only fully decoded frame metadata can be offered during a matching
decode credit. Frame IDs strictly increase, capture timestamps never
decrease. One waiting candidate may be superseded by a newer
decoded candidate. One active candidate may exist concurrently, and
may **never** be overwritten or dropped by the scheduler. A future
adapter must own appropriate bounded storage and separately establish
that any discarded candidate is unbound/unmapped; metadata removal is
not physical release permission. No retained borrowed decoder pointers.

Admission requires fresh independent priority evidence (not produced
by this module), no factory-priority request and no previously latched
stop. Synthetic thresholds: maximum candidate age 100 ms, maximum
evidence age 40 ms; inclusive boundaries, non-wrapping uint32 clock.
These are test assumptions, not measured hardware requirements.
Stale evidence, priority, age expiry of an active candidate, end, or
decoder refusal can latch a stop request. This is only a local policy
notice, not a physical hand-back or cancellation command. A subsequent
clear observation cannot remove a pending stop. Matching independently
confirmed retirement is required. Completion with uncertain evidence
or clock regression permanently blocks the instance. No new epoch until
explicit end, all outstanding work retired, and independently confirmed
decoder closure. Stale IDs and invalid operations have no effect.
Software calling this policy must still supply timely ticks and
independent observations and use R02Y/R02AS, not infer real evidence.

## Verification

Six directed traces test boundary ages, epoch/record/frame/observation
ordering, multiple decoded outputs, newest-waiting replacement,
priority change and clear before retirement, stale and unknown
evidence, incomplete teardown, decoder refusal, clock regression,
uncertain retirement/close and uint32 limits. Eight deterministic
workloads vary source cadence, decode and presentation costs,
priority intervals and missing evidence. Each workload simulates
a 2,400 ms admission window and drains outstanding work. An independent
Python model compares every operation result and the complete
scheduler state, and checks conservation of every offered candidate,
confirmed decode completion and presenter retirement. The C harness
also asserts invariants. Exact trace bytes and reports must match
across host optimized, host ASan/UBSan, strict ELF32 LE 0x9 SH4 Linux
sh7750r and sh7785. No real video or real wall-clock throughput.

## Observed local results

Optimized and sanitized host traces were byte-identical and independently
verified. Per configuration: **13,659** complete events and
109,295 C assertions; six directed cases and eight workloads.
See [host evidence](../evidence/r02au_scheduler_host.json). The dedicated
GitHub R02AU workflow repeats these tests on both emulated CPU models
and checks the full trace digest and independent report parity. The PR
verification record contains the CI result.

| Across eight synthetic workloads (per configuration) | Count |
|---|---:|
| Compressed record credits issued / confirmed returned | 748 / 748 |
| Source wait calls (polls, not distinct records) | 1,366 |
| Wait calls specifically while decoder busy | 904 |
| Decoded candidate offers | 795 |
| Waiting candidate evictions | 488 |
| Of these, newer-candidate replacements | 473 |
| Decoded inputs rejected immediately | 86 |
| Presenter starts / matching confirmed retirements | 221 / 221 |
| Retirement reports while stop was latched | 66 |
| Independently confirmed closes | 8 |

Candidate conservation: 795 = 488 + 86 + 221. Maximum admitted
candidate age was 95 synthetic ms under the 100 ms test limit.
All workloads had at most one waiting candidate, one active candidate
and one outstanding decode credit; no actual payload bytes are stored
by the policy. The 68 age-related discards (both input and waiting)
and priority/evidence/stop/end discards were counted independently.

**Negative result:** workload 14 (80-ms synthetic decode cost, 20-ms
source cadence) started only one of 28 offered candidates; workload
17 (60-ms decoder cost, 16-ms source cadence) started only one of
38. A bounded queue/age policy prevents backlog but does not make a
slow decoder fast, guarantee a smooth picture, or establish that a
real sender can be backpressured. Real CPU/graphics cost is unknown.
The no-contention workload 10 started and retired all 69 candidates.

## Reproduce

```sh
bash run_r02au_scheduler_tests.sh host
bash run_r02au_scheduler_tests.sh sh4
```

Next: integrate one explicitly owned waiting-frame buffer with the
existing trusted synthetic decoder and guarded presenter within a
measured RAM budget; preserve the R02AS closure and R02Y independent
retirement requirements. No hardware run until the separate target
identification, bench, loader, ABI and recovery gates.
