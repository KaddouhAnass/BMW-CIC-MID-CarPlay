# R02Y — integrated decoder, RAM renderer and guarded lifecycle

2026-12-26. Offline checkpoint only, **not flashable**. No vehicle, QNX
runtime, GF device, real ownership/fence/readback, firmware modification,
or phone transport was exercised.

## Why a new coordinator was needed

The earlier RAM presenter models commit failure as "no publish".
R02U/R02V/R02X demonstrated that the actual reference wrappers may clear
pending state after an error or change local bookkeeping without a
confirmed service outcome. Reusing the old mock's commit/abort contract
for a real adapter would incorrectly assume an unsuccessful update has
no effect.

`src/mid_gf_pipeline.{h,c}` joins the existing band renderer, R02W memory
guard and R02X synchronization/hand-back guard without changing those
modules. A phase authorizes an individual modeled action, not an
unconditional device call. Separate result and independently modeled
readback gates are required.

1. Validate the complete original/candidate mapping extents and link the
   observed baseline layer, device/display and original surface token.
2. Bind one frame, candidate, mapping generation, context and lease;
   require verified binding before rendering.
3. Require newer matching original-state observations. Check all input,
   scratch, map and coordinator storage intervals for overlap before any
   conversion or write. Render sequential 16-row bands into candidate RAM
   only; never touch the original front or either allocation's padding.
4. Require a successful finish report **and** matching independent
   frame/candidate/generation completion. Vsync alone is rejected.
5. Authorize exactly one update, report its result and freshly reconcile
   the candidate front/state before treating it as visible.
6. For a priority request after confirmed completion but before update,
   stop without publishing. For a confirmed visible candidate, authorize
   original-state restoration, report result and confirm original
   state. No restoration is authorized when an update is unresolved.
7. Fresh original state / no pending references gate unbinding. Require
   independent context-cache clearance, then a fresh original-state
   observation before both guards authorize release. Require independent
   release confirmation of the same generation to retire.
8. Any unresolved live operation, stale/mismatched evidence, error,
   partial render or unexpected phase latches the **coordinator** blocked.
   Child guards are never reused directly. No automatic retry, restore
   guess, unbind or release is issued on this path.

The model distinguishes a coordinator's last observation from the sync
guard's sequence, so a readback already consumed by the render, unbind
or another extra transition cannot be reused to authorize a later action.
All test IDs and evidence sources are project-local; there are no asserted
real GF handles, leases, cache fences or hardware state-digest algorithms.

## Fault matrix

The public RAM service model is deliberately separate from the coordinator:
its owner, front, priority, binding/mapping flags, completion and action
counters are explicitly modeled. The test suite checks actual buffer
contents, canaries, executed actions, phase latching and no post-block
mutation/retry.

51 scenarios, 37,033 assertions each, tested on both scalar and optimized
band rendering, at optimized and ASan/UBSan settings. The four runs pass
148,132 total assertions, including per-byte/canary checks. These are not
148,132 unique fault cases. Examples:

- Failed bind after it logically took effect, unverified bind, wrong
  generation, stale or priority observation before render.
- Mapping, input and scratch alias/size errors; mid-band cancellation
  leaves only the already written prefix and blocks.
- Finish error, vsync-only proof, wrong frame or mapping generation.
- Update failures both before and **after** simulated front mutation,
  success without mutation, pending reference, ownership loss,
  stale observation across the separate policy layers.
- Unresolved update/stop and out-of-order release, priority while the
  candidate is being confirmed, restoration failure before/after
  mutation, stale or wrong restore state.
- Unbind/clearance error, stale or lost-owner release, logical unmap
  followed by failed/uncertain report and wrong release generation.

The model retains the original or candidate exactly as the simulated
service left it on ambiguous failures. It grants no further action. It
does **not** demonstrate automatic recovery or guaranteed real hand-back.

## Decoder integration and independent pixel oracle

The pinned public h264bsd commit
`42bcb5d753ad86d84903354bf3c68423c28adb7b` is verified by all 55
source blob hashes and prepared with the existing seven-site signed-shift
correction. Two locally generated 800x480, 30-frame limited-range BT.601
Baseline fixtures (motion and multislice) use the previous FFmpeg
generation procedure; no proprietary firmware, media or credentials.
The independent decoder oracle is FFmpeg's full YUV420P output; the
independent ARGB1555 oracle is the existing standalone scalar packer.

Candidate active pixels are captured **before logical unmap**. When a
candidate is modeled visible, capture occurs before hand-back; on a
prepublication priority stop the sealed candidate is captured only as
test evidence, not as a displayed frame. Transaction metadata is
recorded after complete retirement. Any process error, missing record,
byte mismatch or arena error fails the suite. The harness reads no
candidate data after its reported logical release.

The 5 MiB bounded RAM arena holds the decoder and two padded allocations:
front pitch 1664, candidate pitch 1728, both with 16-byte boundary
canaries; scratch is 25,600 bytes. A fresh logical lease per output frame
is started only after complete retirement of its predecessor. This
proves one-shot transaction composition, **not continuous video
scanout** or a repeated hardware lease. The original front stays intact.

| Local host metric | Optimized | Sanitized | Total |
| --- | ---: | ---: | ---: |
| Full decoded frame executions | 120 | 120 | 240 |
| Active candidate pixels independently compared | 46,080,000 | 46,080,000 | 92,160,000 |
| Simulated candidate publications and original restorations | 108 | 108 | 216 |
| Clean priority stops before publish | 12 | 12 | 24 |
| Priority during candidate confirmation (then hand-back) | 12 | 12 | 24 |
| Completed logical retirements | 120 | 120 | 240 |

All decoded bytes and candidate pixels match the corresponding
independent reference. Digest parity is also checked across modes and
host optimization/sanitizer runs. Largest requested arena live bytes:
4,513,224; largest reserved extent: 4,513,264; capacity 5,242,880.
Maximum reserved headroom: 729,616 bytes at the worst case. Live
allocated bytes, arena failures and arena faults at cleanup: zero.
This is bounded fixture allocation accounting, not system RAM or
performance on the target. No timing or target FPS is claimed.

Local evidence: `evidence/r02y_host_pipeline.json`,
`evidence/r02y_host_pipeline.log`, `evidence/r02y_prior_regression.log`.
Leak detection is disabled for the sandbox sanitizer run; fail-fast
address/undefined-behavior checks were enabled. The public workflow also completed successfully; its host reports matched
all eight local cases exactly. Separately, four ELF32 LE static/no-interpreter
executables passed strict base-SH4 flag 0x9 checks under QEMU SH7750R
Linux user emulation (GCC 14.2.0; QEMU 10.0.13). All 120 SH4 frame
executions (46,080,000 active candidate pixels) passed the independent
oracle, and fixture/YUV/ARGB1555 digests and outcome counts matched
corresponding host runs. The 108 modeled publications/restorations, 12
clean prepublication stops and all 120 retirements passed. Worst SH4
requested allocation was 4,452,952 bytes, with 4,453,008 reserved and
zero live allocated bytes/failures/faults after cleanup. The earlier
policy regressions passed in CI too. These results are **Linux user-mode
emulation**, not a QNX or real head-unit test.

- [Successful GitHub Actions run 52025905618](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/52025905618)
- [Verified SH4 CI evidence](../evidence/r02y_ci_sh4.json)

## Reproduction

Public Linux host, no SDK, firmware or private files:

    # Retrieve the public pinned decoder from its upstream repository.
    git clone https://github.com/oneam/h264bsd.git /tmp/h264bsd
    git -C /tmp/h264bsd checkout --detach 42bcb5d753ad86d84903354bf3c68423c28adb7b
    bash run_r02y_pipeline_tests.sh /tmp/h264bsd host

For the separate base-SH4 Linux user-mode test with GCC 14 cross compiler,
binutils, cross headers and QEMU installed:

    bash run_r02y_pipeline_tests.sh /tmp/h264bsd sh4

No produced program is a QNX target executable.

## Remaining gaps / R02Z

R02Z: compile the integrated pipeline with the authorized QNX 6.3.2A
toolchain, inspect genuine SH subtype, emitted instructions/dynamic
imports and exact reference-libc compatibility. R02X's two native links
were tagged SH3E (0x8), not strict SH4 (0x9); no relabeling. Native
compile/link is still not target loader/runtime proof.

The graphics adapter remains unimplemented. Mapping provenance, authentic
layer ownership and priority arbitration, complete-state readback,
frame-specific completion, atomic evidence-to-command exclusion, actual
context cache release, target identification and recovery are still
required. The coordinator assumes serialized calls and truthful evidence;
it cannot authenticate them, prevent a real concurrent ownership change,
or perform real recovery. Original TDK and patch remain useful for
authorized ABI comparison but are not prerequisites for the next restricted
offline native compile-only checks. No hardware or QNX source request now.
