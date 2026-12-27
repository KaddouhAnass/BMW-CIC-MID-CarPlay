# R02AA — blocked-transaction diagnosis and observer contract

2026-12-27. **Offline research, non-mutating diagnostic policy only. Not
a recovery backend, flashable payload or verified hardware observer.**

## Why this is necessary

R02Y's one-shot RAM coordinator deliberately blocks on uncertain operation
results, ill-timed notifications, missing independent evidence, and lost
ownership. R02Z linked the unchanged integrated render pipeline with the
legacy native QNX SDK, but did not execute it. A BLOCKED result does not
mean that the screen has reverted to its original state or that a candidate
surface has been released.

The pre-existing fake service can fail both before and after a mutation.
For example, an update error can leave either the baseline or candidate
visible, a restore error can leave either visible, and a release error
can leave the staging allocation mapped or already logically unmapped.
Neither retrying the command nor assuming a wrapper failure means
"nothing happened" is justified.

R02AA adds a **separate** const/read-only classifier,
`src/mid_gf_recovery.{h,c}`. The existing R02Y pipeline and child guards
are unchanged, preserving the scope of the R02Z native build evidence.
It returns only a diagnostic classification. There are no GF callbacks,
device commands, resets, actual frees, unmaps, retries, direct child-guard
calls or new mutation permissions. A classification is a claim about
two sampled past observations, not a durable authorization.

## Incident and two-read contract

First freeze all project mutation submission in the independently validated
adapter and invalidate the serialized coordinator. Capture an identity-only
anchor from an already blocked transaction with complete validated
identity: layer/device/display/token, owner/lease, frame, context, candidate
token/generation, baseline token/generation and both complete-state tags,
plus observer-provided incident/boot/epoch, observation cut and mutation
watermark. Incomplete early incidents and retired/live guards cannot be
classified through this mechanism. Output storage must not overlap the
coordinator or either recorded mapping; no mapped address is dereferenced.

Both snapshots must individually match every anchor identity and present
all eight proof domains. They must use the same non-wrapping observation
counter domain as the coordinator, with strictly disjoint read intervals
after the incident cut. Both reads must report a mutation watermark before
and after equal to the independently captured frozen revision. No assumption
that revisions actually exist in the real driver is made. A changed or
unknown revision, counter wrap/reuse, boot/observer restart, stale or
mismatched evidence, uncertain references, contradictory context/lifetime
claims, or difference in the two classifications leaves the result unresolved.
Even a priority change or different candidate completion state is rejected.
An anchor and its snapshots are caller-supplied and not cryptographically
authenticated; matching IDs and proof bits alone cannot establish truth.

| Classification | Meaning solely within the trusted RAM model |
| --- | --- |
| UNRESOLVED | Missing/contradictory evidence; no conclusion about actual resources. |
| BASELINE_BOUND | Original token and full-state tag observed, candidate retained and bound to expected context. |
| BASELINE_UNBOUND | Original observed, candidate retained, all candidate bindings/context caches independently absent. |
| BASELINE_RELEASED | Original observed, exact candidate generation independently confirmed released, no candidate references or bindings. |
| CANDIDATE_VISIBLE | Candidate token and full-state tag observed, mapped/bound and independently complete. |

All five results leave the original transaction blocked. No result is
permission to restore, unbind, re-release, reboot, restart, reuse an
identifier or create a fresh lease. The model requires a released
generation's explicit tombstone and defines its current completion bit
as zero; historical completion is not proof of present allocation.
A complete candidate still visible is an escalation condition, not a
safe-to-continue result.

## Eight proof domains a real observer would have to establish

| Domain | Independent validation required before any target adapter may assert it |
| --- | --- |
| Layer | Identify actual committed scanout and complete relevant state (format, dimensions, geometry, alpha, order, etc.), not a GF combined query that overlays pending fields. Confirm original/candidate identities and state tags have validated full-state meaning. |
| Owner | Service-granted exclusive ownership/lease for exact layer and context; identity/generation not reused; no competing or lost ownership. |
| References | Authoritative coverage of actual display, queued, active, foreign and driver references, not just a local list; no pending work or references. |
| Mapping | Authoritative allocation/mapping lifetime and exact generation, validated extent/pitch/format/permissions; for a released object, authoritative absence and a generation-specific tombstone, not a NULL pointer or wrapper success. |
| Context | Independently verified context-to-surface association and cache/binding clearance, including all relevant contexts; no stale address references. |
| Work | Draw/completion status bound to exact frame and surface generation, including proof that outstanding asynchronous work is quiescent. Vsync alone is not completion. |
| Baseline | Preserved original surface and complete original state/content, not just an equal token, pending state or wrapper status. |
| Order | A verified coherent read mechanism and event watermark covering all relevant driver/service changes; same boot/observer epoch, post-stop barrier, no wrap, no hidden mutation, and no time-of-check/time-of-use assumption. |

These are **requirements**, not discoveries about an implemented QNX
observer. The MID GF wrapper investigations still show why wrapper success,
vsync, combined layer query and local list cleanup cannot meet them by
themselves. Neither the mutable driver state nor independent committed
hardware readback has been validated. Absent any required proof, the
observer must decline to classify and the transaction remains blocked.
On a real spare bench unit, separate externally approved non-mutating
diagnostics and a validated recovery plan are still prerequisites; R02AA
does not provide commands to manipulate or reset the unit.

## Tests

The test fixture advances the actual R02Y coordinator using its existing
separate RAM service model. In 24 incidents, including error-before/error-
after cases and a partial-band cancellation, known frozen state is
classified. Six additional adverse model incidents (ownership/lease loss,
pending work, unreconciled state, incorrect state tag, foreign front)
are unresolved. Systematic corruption tests each proof bit, identities,
read barriers, lifetime claims, stale/overlapping/reversed read intervals,
counter wrap, contradictory captures, and null/aliased capture inputs.
All model objects and surface bytes are checked unchanged by assessment;
the fake service rejects subsequent mutation calls. No actual reference
libc or device memory is required.

| Host configuration | Blocked incidents | Assessments | Unresolved | Assertions |
| --- | ---: | ---: | ---: | ---: |
| Optimized reference | 30 | 4,620 | 4,596 | 32,085 |
| ASan/UBSan reference | 30 | 4,620 | 4,596 | 32,085 |
| Optimized fast | 30 | 4,620 | 4,596 | 32,085 |
| ASan/UBSan fast | 30 | 4,620 | 4,596 | 32,085 |
| CI strict SH4 Linux reference | 30 | 4,620 | 4,596 | 32,085 |
| CI strict SH4 Linux fast | 30 | 4,620 | 4,596 | 32,085 |

Each configuration has 24 stable diagnostic classifications; 4,596
unresolved results count rejection invocations, not distinct real-world
failures. The 32,085 assertions include setup and immutability checks.
Leak detection is disabled consistently with the previous local sandbox.
R02Y host regression also passed: four 51-scenario/37,033-assertion runs,
and all 240 generated frame executions (92,160,000 candidate pixels).

The independent GitHub Actions run
[52093895805](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/52093895805)
also passed all four host configurations and both strict 0x9 ELF32 LE SH4
static/no-interpreter executables on QEMU sh7750r (10.0.13), with identical
summaries in all six configurations. These are Linux-user tests, not native
QNX execution or verification of a real observer. Combined across the six
CI configurations: 180 incident executions, 27,720 assessment invocations
(27,576 unresolved, 144 diagnostic classifications), 192,510 assertions.
Repeated local runs are not counted again in these CI totals.

Evidence: [R02AA host tests](../evidence/r02aa_host_recovery.json),
[CI result and verified log lines](../evidence/r02aa_ci_recovery.json).
Run `bash run_r02aa_recovery_tests.sh host` to repeat; `sh4` selects
strict base-SH4 Linux user-mode emulation (not QNX).

## Next

R02AB: prepare spare-bench read-only identification, independently
validated observation and abort/recovery prerequisites and runtime test
gates. The actual head-unit ZUSB, loader behavior, physical graphics
ownership, mapping and frame-completion mechanism remain unverified.
No real first frame, CarPlay receiver, phone protocol, or in-car work was
attempted, and this checkpoint requires neither new SDK files nor a cable.
