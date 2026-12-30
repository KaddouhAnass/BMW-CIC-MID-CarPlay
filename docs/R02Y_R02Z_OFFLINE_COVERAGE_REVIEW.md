# R02Y/R02Z offline coverage review

2026-12-30. Source and synthetic-test review only. No production code,
historical evidence, native binary, SDK, target, vehicle or graphics service
was changed or exercised.

## R02Y transaction boundaries

The existing 51 scenarios (test table lines 41–91) remain; nine cases were
added at `tests/test_mid_gf_pipeline.c:92–100`. The expectations follow the
one-shot RAM contract: render validates storage and cancellation before its
first write, checks cancellation between bands and after the last band, and
blocks on any interrupted render (`src/mid_gf_pipeline.c:100–127`,
`src/mid_gf_pipeline.h:42–49`). Evidence sequences must strictly increase;
invalid or stale observations block (`src/mid_gf_pipeline.c:40–49`).
Invalidation blocks the coordinator, and unbind follows confirmed restoration
only (`src/mid_gf_pipeline.c:181–194,222–227`).

| Case and test location | Expected behavior | Observed in the four test runs | Remaining limit |
|---|---|---|---|
| Cancel before first write (`tests/test_mid_gf_pipeline.c:92,153–162`) | Block before `mid_mem_begin`; zero candidate rows and no completion/publication. | Blocked; zero rows; no completion, update, restore, unbind or release. | Tests a cooperative callback, not asynchronous hardware cancellation. |
| Cancel after final band (`:93,153–162`) | Block after all rows are written but before finish; retain original front and prohibit later actions. | All 8 active rows matched the scalar reference; no finish marker or later modeled action. | Full candidate RAM is not evidence of display publication. |
| Input overlaps original mapping (`:94,147`) | Reject before conversion or candidate writes. | Blocked with zero candidate rows; original bytes and all padding/canaries intact. | Uses a valid local array, not a real mapping. |
| Input overlaps candidate mapping (`:95,148`) | Reject before writing through an aliased source. | Blocked with zero candidate rows; candidate remained at its initial contents. | Does not establish device mapping provenance. |
| Input overlaps coordinator (`:96,149`) | Reject the input interval overlapping the live coordinator object. | Blocked with zero candidate rows; no modeled action beyond the prior bind. | The overlap is within valid test-owned object storage; no concurrent access is modeled. |
| Input planes overlap (`:97,150`) | Reject overlapping Y and U storage before conversion. | Blocked with zero candidate rows; original and candidate sentinels/canaries intact. | Does not test arbitrary invalid pointers; all ranges refer to allocated arrays. |
| Observation sequence wraps at update boundary (`:98,141–142,176–177`) | Accept the last increasing sequence for render, then fail closed when the next observation wraps; no update permission/action. | All 8 rows rendered, then update authorization blocked; original stayed front, candidate remained mapped/bound, no update or cleanup action executed, and a later render was rejected. | The model uses a 32-bit sequence; it cannot prove that a real observer supplies authentic, non-wrapping ordering. |
| Invalidate after confirmed restoration (`:99,195–196`) | Block before unbind/release even after the original front is confirmed. | Original front remained selected; unbind and release counters stayed zero; blocked follow-up requests were refused. | Notification is synchronous in the single-threaded model, not an atomic hardware ownership protocol. |
| Finish report before rendering (`:100,139`) | A wrong-phase report during a live transaction blocks; no render/finish completion or later action. | Blocked with zero candidate rows and no completion marker; subsequent action attempts were denied. | Does not exercise simultaneous/re-entrant callers, which the API excludes. |

The shared end-of-scenario assertions at `tests/test_mid_gf_pipeline.c:209–241`
check blocked-phase behavior, independent bind/update/restore/unbind/release
counters, front-token state, every original byte, active candidate bytes,
padding and canaries. The unchanged band/cancellation scenario and all nine
additions passed: **60 scenarios and 43,568 assertions per configuration**.
The R02Y milestone's former 51-case matrix remains represented; the nine new
scenarios bring the total to 60, not a replacement of prior cases.
The existing invalid-initialization assertion leaves the guard in NEW at
`tests/test_mid_gf_pipeline.c:210`. The existing RETIRED wrong-phase assertions
at `tests/test_mid_gf_pipeline.c:227–228` remain unchanged; the early finish
case is a live-transaction wrong-phase operation and therefore expects blocked.

### Commands and results

The policy-only unit portion of `run_r02y_pipeline_tests.sh` was run with its
existing compiler variants and flags (decoder preparation and frame fixtures
were not needed or run):

```sh
set -eu
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
sources='src/mid_gf_pipeline.c src/mid_gf_memory.c src/mid_gf_sync.c src/mid_frame.c src/mid_frame_fast.c src/mid_validate.c src/mid_bands.c tests/r02y_ram_model.c'
for variant in reference fast; do
  extra=
  [ "$variant" = reference ] || extra=-DMID_BAND_FAST
  cc -std=c99 -O2 -Wall -Wextra -Werror -pedantic $extra $sources tests/test_mid_gf_pipeline.c -o "$w/unit"
  "$w/unit"
  cc -std=c99 -O1 -g -Wall -Wextra -Werror -pedantic -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie $extra $sources tests/test_mid_gf_pipeline.c -o "$w/unit"
  ASAN_OPTIONS=detect_leaks=0 "$w/unit"
done
```

Observed for reference/fast, optimized/sanitized respectively: **60 / 43,568**
in all four runs; zero failures. Leak detection was disabled as in the existing
host harness. The decoder integration and strict SH4 emulation were not rerun;
no decoder was fetched for this policy-only review.

## R02Z static native-link contract and test gaps

`tools/audit_qnx_imports.py` is a section-header-independent ELF32
little-endian SuperH parser. It validates program/dynamic ranges, SysV hash
dimensions and lookup chains, dynamic symbol entries, relocation tables and
targets, and rejects unsupported versions, search paths and relocation forms.
Its executable contract requires the QNX interpreter and only `libc.so.2`;
imports are compared by symbol name/kind, with exact size for COPY objects
(`tools/audit_qnx_imports.py:21–80,104–151,154–216`). The comparison does not
validate calling conventions or runtime behavior.

`tools/audit_r02z_native.py:9–46` fixes the expected twelve binary names and
the exact reference-libc SHA-256, records import and ELF flag results, and
returns failure unless all twelve satisfy both symbol-match and strict
`e_flags == 0x9` conditions. It explicitly reports target runtime and runtime
compatibility as unverified. Missing/unparseable build files are reported as
errors and therefore cannot contribute to a passing 12-of-12 count.

| Existing synthetic coverage | Missing negative coverage; not a demonstrated defect |
|---|---|
| `tests/test_audit_qnx_imports.py` has 12 tests: a matching consumer/provider, COPY import/size, wrong symbol kind, missing/unreachable export, version metadata, unknown relocation, truncated data, malformed hash count, hash-chain cycle and relocation target bounds. | Additional malformed ELF identity/header/program-header cases; malformed interpreter/dynamic tags and missing `DT_NULL`; bad string encoding/offset; duplicate/mismatched relocation tags, entry widths, overlap and invalid symbol indices; invalid COPY/binding/visibility combinations. |
| `tests/test_audit_qnx_shared.py` has 13 synthetic shared-object tests for direct dependency matching, ambiguity, import/export kinds and sizes, COPY/relocation rejection, version/rpath/flags, and SONAME. | It exercises the shared-object auditor, not the fixed twelve-build R02Z CLI summary or its provider fingerprint and strict-flag exit gate. |
| Existing parser checks return negative/exception outcomes for their covered invalid fixtures. | No dedicated synthetic/CLI tests for `audit_r02z_native.py`: missing one of the twelve files, wrong private-provider digest, malformed individual output, one non-0x9 binary, or summary/exit-code behavior. These are test gaps only; this review did not reproduce a defect. |

The test fixtures are synthetic and do not contain or execute native outputs.
Commands run:

```sh
python3 -B tests/test_audit_qnx_imports.py
python3 -B tests/test_audit_qnx_shared.py
```

Observed: **12 tests passed** and **13 tests passed**, respectively.

Independent follow-up review reproduced all four host policy configurations
at 60 scenarios and 43,568 assertions each and both synthetic Python suites
(12/12 and 13/13) from PR #11's reviewed source. The 51 pre-existing case-table
entries were compared against the baseline and retained exactly. No decoder
integration, native QNX runtime, or hardware test was run in this follow-up.

The R02Z report's **12/12 native compile-only links, 100/100 exact-reference
libc requirement occurrences, and strict 0x9 evidence are historical** results
from its authorized isolated build. This review does not rebuild or retest
those binaries. These new host policy cases do not retrospectively validate
native binaries, an ABI, loader/runtime compatibility, graphics behavior or
hardware execution. The static audit's input files, QNX loader semantics,
calling conventions and real target environment remain outside the modeled
API and its synthetic tests.

## Finding classification

- **Reproduced production defects:** none in the reviewed paths.
- **Coverage additions:** the nine R02Y boundary scenarios listed above.
- **R02Z gaps:** missing synthetic negative/CLI cases listed above; not evidence
  that the checks are faulty.
- **Outside the model:** truthful independent observations, real mapping and
  ownership/lifetime, target loader/ABI/runtime, display scanout and physical
  hand-back remain unproven. R02AB remains blocked on actual read-only identity.
