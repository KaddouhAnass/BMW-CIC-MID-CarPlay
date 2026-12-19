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
SH4 CI result pending.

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
