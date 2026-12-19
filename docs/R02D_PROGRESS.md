# R02D — reliability and reproducibility

2026-12-19. Offline work only; no ZUSB, vehicle, QNX execution or iPhone
connection. This is not installable software.

## Audit findings and corrective changes

- Upstream h264bsd at the pinned commit triggered UBSan on a negative signed
  left shift at seven deblocking sites on the original motion fixture. These
  shifts have been replaced by multiplication in a private generated copy
  (difference of two 8-bit pixels is bounded). Source is verified before the
  correction; original input remains untouched. Upstream attribution and full
  Apache terms are retained under [third_party/h264bsd](../third_party/h264bsd/README.md).
- Build scripts now verify all 55 upstream C/header Git blob hashes and reject
  missing, changed, extra or symlinked sources. The dependency is not vendored.
  The QNX recipe uses the same verification, but its execution remains blocked.
- Shared pointer-based preflight removes duplicate geometry and footprint
  checks across the reference, fast and band renderers; public APIs remain the
  same. No relaxed bounds or clipping conditions.
- The full regression script adds fail-fast ASan/UBSan and an additional
  multislice synthetic stream (90 frames, 800x480, constrained baseline).
  CI uses a public pinned upstream checkout; neither proprietary firmware
  nor the QNX SDK is required.
- These tests do not establish safety for malformed or untrusted phone streams.
  Static firmware comparison still needs an independently reproducible scanner
  and original samples; existing comparison evidence is historical.

## Linux SH4 optimization experiment

First diagnostic run: [Actions run 50541094428](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/50541094428),
commit `cc97189bb08082440f1be02c47f829658181a0c0`. Default -O0 passed.
Default -O1 and -O2 returned code 11 (reference black-frame conversion);
-Os returned code 22 (bounds). Building only the reference frame unit at
-O0 moved the failure to code 14 (optimized candidate conversion). Disabling
if-conversion, scheduling, GCSE, delayed branches or inlining did not resolve
the failure. Disabling tree TER moved it to bounds. This localizes symptoms,
not the root cause.

The revised separately compiled validation helper and negative tests are
being evaluated. Default -O0 and -O2 remain independent mandatory gates.
A diagnostic profile passing must not be represented as a default optimized
pass. The emulation is Linux SH4, never QNX ABI or target performance.

## Reproduce

```sh
sh run_r02d_host_tests.sh /absolute/path/to/h264bsd
sh run_sh4_diagnostics.sh
```

The second command requires Debian-compatible SH4 GCC, binutils and QEMU.
Actual native compilation requires a properly licensed, compatible QNX SDK host.
No on-car tests or flashing are part of this checkpoint.
