# R02Z native auditor synthetic negative tests

2026-12-30. Test-only follow-up to the [offline coverage review](R02Y_R02Z_OFFLINE_COVERAGE_REVIEW.md). These cases invoke the actual `audit_r02z_native.main()` entry point against non-executable synthetic ELF fixtures and a synthetic provider. No native binaries, real libc, QNX SDK or hardware were used.

The test suite independently lists the expected twelve names: four unit variants (`unit-O0-reference`, `unit-O0-fast`, `unit-O2-reference`, `unit-O2-fast`) and eight decoder variants covering O0/O2, motion/multislice and p0/p1. Passing synthetic-provider cases patch only the test-local `REFERENCE_SHA` to the generated provider's digest. The wrong-provider case retains the production pin. No parser, comparison or strict-flag behavior is patched.

## Cases and observed results

| Case | Expected | Observed |
| --- | --- | --- |
| Valid twelve-artifact aggregate | Exit 0; exact ordered names; 12 audited, 12 symbol matches and 12 strict SH4 flags. Runtime claims remain false. | Passed: all counts were 12 and both `runtime_compatibility_verified` and `actual_target_runtime_tested` were false. |
| One missing expected artifact | Exit 1; per-file error and reduced counts. | Passed: missing file had an error; audited, symbol-match and strict counts were each 11. |
| One truncated artifact | Exit 1; malformed file reported and excluded from counts. | Passed: error entry; audited count was 11. |
| One ELF with flags 0x8 | Exit 1 even when imports match. | Passed: 12 symbol matches but only 11 strict SH4 results. |
| One COPY object-size mismatch | Exit 1 even when flags are strict. | Passed: 11 symbol matches and 12 strict SH4 results; the `obj` requirement reported `type_or_copy_size_mismatch`. |
| Wrong interpreter | Exit 1 with executable-contract error. | Passed: one error entry; audited count was 11. |
| Wrong `DT_NEEDED` library | Exit 1 with executable-contract error. | Passed: one error entry; audited count was 11. |
| Synthetic provider with production digest pin unchanged | Reject provider before auditing artifacts; no success summary. | Passed: exit 2, no stdout summary, explicit exact-reference rejection on stderr. |

Every unsuccessful summary explicitly retains false runtime-verification booleans; individual comparison reports also remain false. The digest rejection occurs before a summary is produced. No reproducible production auditor defect was found.

## Commands and counts

```sh
python3 -B tests/test_audit_qnx_imports.py
python3 -B tests/test_audit_qnx_shared.py
```

Observed: **20 tests passed** in the imports suite (the original 12 remain, plus eight CLI cases) and **13 tests passed** in the shared-object suite.

## Limits and historical result

These tests cover summary aggregation, per-file failures, provider fingerprint rejection, and the separate static import and ELF-flag exit gates using synthetic inputs only. They do not validate real binaries, calling conventions, QNX loader behavior, ABI/runtime compatibility, target execution, display behavior or hardware.

The historical R02Z result remains unchanged: **12/12 genuine native compile-only links** and **100/100 exact-reference libc requirement occurrences** were previously audited with strict `e_flags == 0x9`. Those private build artifacts were not obtained, rebuilt or rerun for this test-only change. Native QNX runtime and spare-hardware results remain unverified.
