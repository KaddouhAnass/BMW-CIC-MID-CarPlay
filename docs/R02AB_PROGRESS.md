# R02AB — spare-bench preparation and read-only identification gate

2026-12-27. **Planning and offline validation completed. Physical gates
remain open. No device connected, no target code executed, no firmware
or vehicle state modified. Not flashable.**

## 1. Identification: what we need from the owner now

The owner reported a 2011 BMW E90 316d LCI with CIC MID/Business
Navigation, the Motion map family, armrest USB and AUX. Those observations
are useful context, not a verified head-unit firmware ID. The media/phone
compatibility version (MX/TX) is not the installed assembly number.
The studied package is **9283251A.0pb**; do not infer the installed ZUSB
from that filename or assume all CIC MID variants have identical firmware.

**The next useful input is a read-only ECU identification/UIF readout of
the installed head unit**, obtained using authorized BMW-compatible
diagnostics by someone familiar with the tool. The previously discussed
K+D-CAN interface is for identification only, if confirmed compatible
with the specific vehicle and diagnostic software. It is not a method for
installing CarPlay or transferring the current test binaries.

Send privately:

- the exact head-unit ZUSB/assembly number as displayed (preserve leading
  zeros);
- the ECU name/variant shown by the diagnostic tool;
- hardware and software identifiers if the tool exposes them;
- one cropped identification screenshot or export with vehicle VIN,
  serial numbers and other personal identifiers masked; a second separate
  read-only capture can confirm the first for the formal review bundle.

A screenshot/number is sufficient to start the next correspondence and
static compatibility comparison. Do not request programming, coding,
security access, a reset, adaptation, fault clearing, bootloader access,
firmware readback, installation or any vehicle write for this step.
If the diagnostic interface or method is uncertain, stop and seek an
appropriately qualified operator. Do not share raw identification exports
publicly. No additional QNX package is required merely for identification.

The owner's vehicle path stops at read-only identification. Any further
installed-fingerprint or experimental evidence requires a separately
identified **spare bench head unit**, an approved non-mutating acquisition
method, and its own review records. A matching spare does not establish
equivalence to the car; the owner's readout and spare records must stay
distinct.

## 2. Exact reference identity

These are fingerprints of the previously supplied private reference
files, reproduced from existing derived public evidence, not the owner's
installed file hashes. The checker cross-checks its three pins with the
prior evidence in its tests.

| Reference | SHA-256 |
| --- | --- |
| MID package 9283251A.0pb | `3841339655f1f5339715effa6fae8cf8f0dd1d0e3a3865ad853bddd74ce15c3a` |
| HmiMain | `9980fff2906ca25084a7156aa00593825b7b4dbf008b5135b235e797a5a5ef01` |
| libgf.so.1 | `6434e3742f3fbe524a7a70c0dff40de8f57b8b8ae268b9ed7d97224e190c7f5b` |
| libc.so.2 | `3efad924ac6b537a17eb3437aac494a3275bdd05c226e8a12ee7538aa573170e` |

Reference HMI string: CICMid_1107_Release B1107-501-1123L Build 27,
rev 66473. Reference display configuration: 800x480 ARGB1555.
Source: [firmware comparison](../evidence/firmware_comparison.json),
[R02R](R02R_PROGRESS.md),
[MID GF leaf evidence](../evidence/r02r_mid_leaf_probe.json), and
[R02Z native audit](../evidence/r02z_native_audit.json).
The package digest is informational; it is not a mapping from ZUSB
to installed files. A matching ZUSB is only a lead. The three exact
installed fingerprints (from a lawful, independently reviewed spare
read-only acquisition) are necessary for this **specific reference
profile**, not sufficient for a hardware compatibility claim. Any
mismatch requires separate offline analysis; never adapt by guessing.
No sample files are distributed in this update.

## 3. Bench and runtime evidence gates

R02Z verified twelve genuine emitted 0x9 native QNX compile-only
executables and 100 exact-reference libc import requirement occurrences.
R02AA verified an offline diagnostic classifier, not a native observer.
Neither checkpoint authorizes target execution. The following is the
**review dependency plan**, not an execution recipe. Each physical step
requires a separate, qualified human approval and validated lawful
access; this project supplies no wiring, flashing, loader, native shell
access, device-write or recovery commands.

| Planned stage | Required evidence before considering the following stage |
| --- | --- |
| Identity | Two separate read-only identification captures, matching reported unit/variant and assembly number. Review hardware/software IDs where available. Do not assume the reference matches the car. |
| Spare bench and installed fingerprints | Separate sacrificial/replaceable unit, identified by its own capture records; no vehicle connection. Exact three reference file hashes from authorized, independently reviewed, non-mutating acquisition. No extraction instructions included. |
| Bench setup / factory baseline | Qualified review of service documentation, correct bench equipment, isolated and appropriately protected power and communications, physical safety, baseline stock boot, display/input/audio and applicable priority/camera behavior. Do not improvise wiring or electrical values. Record independent baseline evidence, including unavailable equipment; unavailable is not equivalent to passed. |
| Recovery plan | Independently reviewed, tested vendor-supported recovery on suitable spare equipment, known-good lawful recovery resources, baseline validation and operator stop criteria. No software retry, reset or power cycling on the strength of a classifier. Missing recovery method blocks any runtime attempt. |
| RAM-only artifact review | New, bounded, test-specific artifact for the exact reference; verify actual SHA-256, native ELF32 LE SH4 0x9, expected interpreter/loader/libc and complete dependency/ABI contract. Independent review of source, disassembly, permitted runtime behavior and termination. No graphics, device, HMI, vehicle, network or persistent writes. Earlier compile-only binaries remain non-deployment artifacts. |
| Native startup and RAM output | Separately approved spare-only native test; verify actual loader resolution and finite clean termination, bounded memory and time under approved instrumentation. Run only trusted generated fixture, compare actual bytes/frame digests and canaries with independent host oracle. Record measured native timing, CPU, RAM, output integrity and factory baseline. Linux/QEMU results do not count as native. |
| Graphics contract | Exact native GF prototypes, structures, ABI and direct development link path reviewed against installed runtime providers; no build-only aborting stand-in, no SDK driver replacement, no inferred layout/addresses, no Carmine register access. Verify actual target format, pitch, extent, lifetime and supported operations. A failed direct link or unverified signature blocks. |
| Independent observer | Demonstrated non-mutating observation method on exact spare/runtime for all eight domains below, including independently proven observation ordering and no hidden mutations. Wrapper return, vsync, combined query or local list cleanup alone cannot establish any of these. |
| Hand-back and artifact review | Independent protocol/abort review for bounded one-shot candidate, real ownership, completion, publication, factory-state restoration, cache/binding clear and candidate lifetime; exact display artifact hash and full source/ABI review. Prove approved recovery path before any visible trial. |
| First frame / hand-back / post-test baseline | Only after independently reviewed and separately authorized prior gates. Capture independent evidence of actual candidate scanout, matching generated output, then validated original-state restoration, absence of live/queued candidate references, binding/lifetime clearance and factory functionality. If any required evidence is absent, do not claim success or authorize further mutation. |

For any future first-frame report, record an independent external display
observation plus the separately validated committed-state/ownership and
completion evidence. A photo alone is not proof of correct surface
lifetime; claimed framebuffer bytes alone are not proof of scanout.
One-shot test acceptance is not a continuous CarPlay stream, iPhone
connection, FPS claim, road-use approval, or safe installation.

### Eight proof domains (carried forward from R02AA)

- Layer: actual committed scanout and complete relevant state.
- Owner: exclusive service-granted identity/lease with no competing or lost ownership.
- References: actual active, queued, foreign and driver references.
- Mapping: exact generation, extent, pitch, format, permissions and authoritative lifetime.
- Context: all relevant bindings/caches and absence of stale addresses.
- Work: frame/generation-specific completion and outstanding-work quiescence.
- Baseline: preserved original surface and complete relevant content/state.
- Order: stable, verified non-wrapping ordering and coherent independently observed mutation watermark.

See [R02AA's detailed contract](R02AA_PROGRESS.md). These mechanisms are
not implemented or proven on the MID. If any domain cannot be established
without unsafe or unavailable access, the project must remain blocked or
reconsider feasibility.

### Stop conditions

Stop submitting project actions and escalate to the qualified bench
operator for any identity conflict, unexpected mutation, power issue,
factory function loss, ownership/observer uncertainty, runtime fault,
unverified rollback, or operator stop. Preserve available non-mutating
observations under the separately approved plan. No automatic retry,
restore, unbind, free, reboot, recovery, flash, or live-car experiment
follows from a diagnostic classification or a checklist result. Even if
the baseline looks correct, uncertain pending work or lifetime remains
unresolved.

## 4. Offline review-bundle checker

`tools/r02ab_bench_review.py` is an original Python-standard-library
bookkeeping checker. It reads one bounded local JSON manifest, checks
strict field sets/types, and produces only gate statuses. It has no
BMW/QNX/device/network functionality, never reads a path embedded in
the manifest, never writes the input, and does not execute any target
artifact. Every report, even a structurally complete bundle, explicitly
denies hardware, target-execution and flash authorization.

The blank [intake template](../bench/r02ab_intake_template.json) has 23
ordered evidence gates (identity, spare restriction, installed
reference, then 20 review records). A deliberately blank template blocks
at identity. An in-vehicle identity assessment always stops at the spare
restriction, even if somebody supplies later bench review claims.

To generate or check a private manifest on a modern PC:

```sh
python3 -B tools/r02ab_bench_review.py --template > private-r02ab-intake.json
python3 -B tools/r02ab_bench_review.py private-r02ab-intake.json
python3 -B tests/test_r02ab_bench_review.py
```

Use random non-identifying project aliases `target-<12 lowercase hex>`,
`session-<12 lowercase hex>`, and `person-<12 lowercase hex>` for the
operator/reviewer. They are not VINs, serials, actual device handles or
authentication. Keep the actual identification evidence and mappings
from aliases to people/units privately with the authorized reviewers.
Do not commit filled manifests, logs, screenshots, firmware, SDK files,
license information, identifiers or generated binaries.

The schema requires two captures with matching ECU label, reviewed MID
family, ZUSB string and reported hardware/software ID fields (nullable
if unavailable). The local format accepts 7–8 digit ZUSB strings
without numeric normalization; nonconforming reported formats require
manual interpretation, not truncation. Fields for identification use
only the two allowed read-only source labels. Each supplied record must
have an evidence-envelope digest, subject/session match, sequence in
the agreed review order and distinct operator/reviewer aliases. Each
envelope must be separately reviewed even when referencing the same
raw capture. Review sequence is bookkeeping, **not** R02AA's hardware
mutation watermark. Installed hashes must be reported as authorized
installed readback, not a downloaded reference archive.

Review records have fixed stage-specific source labels, result
`reviewed`, `unresolved` or `rejected`, and an exact artifact digest
where applicable. RAM and display artifact roles are distinct. All
eight observer proof domains have their own record. Later records
cannot skip a missing/rejected earlier gate, a declared stop or a
different spare/session. An absent reference, incomplete record,
mismatched hash/subject/artifact or missing review stops the sequence.
Duplicate/replayed envelopes and malformed/private extra fields are
rejected. The output does not repeat identifying values or raw digests.

The checker cannot establish that labels, digests, operator identities,
or approvals are truthful, prove distinct humans, inspect a live unit,
prove the acquired files came from it, or validate a real recovery
method. It can only route the bookkeeping bundle for independent manual
review. Syntax limits/privacy filters are not a substitute for redaction;
never enter personal identifiers in the permitted fields either. It
cannot provide proof of hardware freshness or prevent an operator from
taking actions outside this program.

Exit codes: 1 for unresolved/blocked or synthetic-only input; 2 for
malformed/unreadable input; 0 for template generation or a structurally
complete private bundle labeled MANUAL_REVIEW_ONLY (not a pass to run).
There is deliberately no READY/EXECUTE/AUTHORIZE state.

## 5. Local verification

38 named unit tests (including parameterized subcases) passed locally.
They cover prior reference fingerprint provenance, blank and complete
synthetic forms, all stage omissions, explicit rejects, ordering,
all eight observer domains, wrong reference/subject/session/artifact,
reused review envelope, operator/reviewer alias equality, vehicle-only
restriction, declared halts, malformed JSON, invalid schema and digest
types, privacy, non-mutation of input and CLI disposition. Synthetic
complete forms never authorize target actions.

The actual blank template stops at `identity_intake`. No actual unit
identification, bench setup, installed fingerprint, native startup,
native RAM benchmark, graphics ownership, real observer or real frame
has been verified. R02AB completes only the offline planning
deliverable, not the R02 native-runtime or R03 graphics milestone.

Independent GitHub Actions [run 52098503948](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/52098503948)
also passed all 38 tests and independently confirmed the blank template
blocks at identity, without hardware or target-execution authorization.
[Verified local and CI evidence](../evidence/r02ab_offline_review.json)
includes the blank report and source hashes. All evidence is synthetic
or prior public reference digests; no owner readout is embedded.

**Next:** obtain the owner's read-only head-unit identification (ZUSB
and ECU name/variant first). R02's actual native bench benchmark and
R03's physical graphics backend/first-frame experiment remain pending.
No additional SDK file is needed for this read-only identification step.
