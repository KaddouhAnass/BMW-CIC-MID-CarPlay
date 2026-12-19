# R02F — synchronous decoded frame lifecycle and transactional staging

Date: 2026-12-19. Offline research only. No native QNX/GF, vehicle, phone
transport, firmware changes or physical display operations.

## Admission and lifetime

A portable `mid_playback` controller sits above the existing band renderer
and presenter, using a caller-supplied monotonic millisecond clock:

- Each epoch maps the initial presentation timestamp (PTS) to monotonic time.
  Reject backward/duplicate consumed PTS and deadline arithmetic overflow.
- Early output may be retried only while the caller still owns the same
  decoded image. No queue, retained plane pointer or asynchronous callback.
- Drop decoded output that is later than the configured inclusive budget.
  Never discard compressed reference NALs: every input frame is still decoded.
- Present a due image through the private staging transaction. Record
  completed, late, early, cancelled, failed and blocked outcomes separately.
- An epoch reset only resets presentation timing, never the decoder or
  a blocked graphics backend. An abort failure latches recovery-required;
  subsequent offers and epoch resets cannot acquire/write/commit anything.
- Collect count, aggregate and maximum elapsed attempt time from the clock.
  A clock failure after a commit cannot undo it: preserve the true result,
  stop the epoch and require an explicit new epoch. Counters saturate.

This is a synchronous admission contract, not a production player, packet
jitter buffer, decoder synchronization mechanism, or actual scrolling/FPS
improvement. There is no automatic recovery from uncertain backend ownership.

## Independent test

Two 30-frame H.264 800x480 constrained-baseline fixtures are generated,
decoded with the pinned corrected upstream decoder and presented using a
mock double buffer and band16 scratch. Two schedules per fixture:

- Normal: 30 commits, two early retries and two clock epochs.
- Fault: delayed outputs, cancellation before acquisition/mid-write/before
  commit, begin/write/commit failure and a failed abort. Four subsequent
  decoded frames and an epoch reset are blocked. The actual decoded pixels
  must remain correct even after presentation drops and lockout.

The oracle compares **every decoded YUV and visible-front byte** with an
independent reference. On discarded, rejected or failed presentations,
the visible mock front must stay byte-identical to the last good commit.
Metadata asserts callback counts, timing outcomes, front identity and
allocator stats. The clock advances by scripted callback costs; those
values validate instrumentation, **not measured latency or device FPS**.
A fixed 5 MiB test allocator holds both mock 768,000-byte surfaces,
25,600-byte scratch, input copy and decoder allocations; this is not total
head-unit memory, and the mock double buffer does not prove GF allocation
or atomic flip behavior.

Host fail-fast sanitizer unit checks cover time regression/error,
early retry, inclusive deadline, duplicate/overflow PTS, reentry, epoch
reset, post-commit clock failure and latch. Six oracle regression tests
exercise successful parsing and deliberately corrupted records.

Reproduce:

```sh
bash run_r02f_lifecycle.sh /absolute/path/to/h264bsd host
bash run_r02f_lifecycle.sh /absolute/path/to/h264bsd sh4
```

Local host integrated run passed all four executions of 30 frames each.
Local leak sanitizer detection disabled due to ptrace; ASan/UBSan and
arena accounting remain active. See [local evidence](../evidence/r02f_host_lifecycle.log).
Both independent SH4 CI runs passed; see below.

## Completion lateness telemetry

Admission is not a promise of an on-time commit. The second revision
counts successful commits finishing beyond the budget, and tracks worst
commit lateness relative to scheduled due time (only with a valid clock).
The fixture intentionally admits frame 20 exactly at the 12 ms budget; the
scripted 5 ms transaction finishes at 17 ms relative to due. Each scenario
must still report the honest successful commit and one late completion.
The updated local host regression passed; see
[completion telemetry log](../evidence/r02f_host_telemetry.log).
The numeric 17 ms value is synthetic, not a measurement of the SH4.

## Final base-SH4 result: PASS

The [first CI run](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/50544129946/job/155958359309)
passed with the initial instrumentation. The
[final CI run](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/50544264244/job/155958775312)
also passed after adding completion lateness. Both compiled strict
base-SH4 ELF32 little-endian static Linux objects and executables (flag 0x9)
at -O2 with GCC 14.2.0 and executed under QEMU 10.0.13 SH7750R. No QNX ABI
or physical framebuffer access is implied.

Final run: 120 decoded frame executions (60 distinct synthetic source
frames, repeated across two schedules), 161,280,000 YUV and visible-front
bytes compared exactly. Across both normal and fault fixtures:

| Outcome | Count |
|---|---:|
| Successful mock commits | 94 |
| Late decoded-output drops | 4 |
| Cancelled presentations | 6 |
| Injected backend failures | 8 |
| Subsequently blocked decoded frames | 8 |
| Early retries (not additional decoded frames) | 8 |
| Blocked epoch-reset calls | 2 |
| Timed successful commits that finished late | 4 |

All failed/cancelled/rejected attempts preserved the previous visible
mock frame. After each failed abort, four further decoded images and a
timing-epoch reset were refused without backend operations. The synthetic
late-completion check reported one late successful commit per execution;
actual latency, FPS and CPU load on CIC MID remain unknown.

| Fixture | Peak tracked requested | Reserved extent high-water | Heap cap |
|---|---:|---:|---:|
| Motion (either schedule) | 4,360,728 B | 4,360,784 B | 5,242,880 B |
| Multislice (either schedule) | 4,301,034 B | 4,301,088 B | 5,242,880 B |

Both 768,000-byte mock surfaces and 25,600-byte scratch are included
in these tracked allocations. Zero live allocations or allocation faults
at shutdown. Static storage, stack, actual GF/iDrive memory and executable
mappings are excluded. The fixed 5 MiB test heap is not a measured CIC MID
memory budget.

- [First SH4 lifecycle evidence](../evidence/r02f_sh4_lifecycle.log)
- [Final SH4 timing evidence](../evidence/r02f_sh4_telemetry.log)
- [Final host sanitizer evidence](../evidence/r02f_host_telemetry.log)

R02F is complete as an offline test gate. R02 remains open for native QNX
build and spare-unit validation. The next meaningful target-facing gate
is R02G: integrate the scheduler/presenter into a standalone native QNX
benchmark recipe, using a compatible licensed SDK host. No live head-unit
actions are authorized by these tests. Installed ZUSB and actual GF
layer/ABI validation remain required before real target work.
