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

The first shared-validation run ([50541491592](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/50541491592))
passed -O0, but default -O1/-O2 now stopped at code 24 (band preflight).
Compiling only the validation helper at -O0 did not resolve it. Size
optimization and disabling tree TER still stopped at code 22. See the
[diagnostic log](../evidence/r02d_sh4_diagnostics.log). No conclusion about
the actual QNX compiler or installed SH4 is justified. Additional per-unit
optimization experiments and a second GNU/Linux toolchain comparison are
being added; these are diagnostics, not relaxed correctness gates.

The full [local host regression](../evidence/r02d_host_regression.log) passed
on the refactored sources: five renderer sanitizer suites, 21 Python unit
tests, original and patched decoder comparison, and both patched fixtures.
All 180 sanitized decoded frames were byte-identical to FFmpeg. Local leak
detection was disabled because this execution environment runs under ptrace;
ASan and UBSan still failed fast on any reported error.

The independent [host CI run 50541491749](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/50541491749)
also completed successfully. See [CI excerpts](../evidence/r02d_host_ci.log).
The generated stream hashes differ from the local machine's (encoder/host
build and settings can affect synthetic bitstreams), so equality is checked
against the FFmpeg decode of the exact same stream within each run; the
unmodified and corrected motion outputs had identical hashes in each environment.

## Second toolchain — optimized smoke passes

[Actions run 50541708056](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/50541708056)
used the same source and strict base-SH4 ELF checks in two environments.
Debian Trixie's GCC 14.2.0 cross compiler passed the smoke for all 22
profiles, including unmodified default -O0, -O1, -Os and -O2. This is a
verified optimized **Linux base SH4 emulation** result (24,576 synthetic
pixels, staging parity/failure and invalid-input checks).

Bookworm's older compiler/emulator pair passed only -O0. Even single
optimized translation units failed at distinct checks: reference pixels,
candidate parity, frame preflight, staging parity. The workflow remains
red for the legacy job; no failed gate has been suppressed. Both compiler
and emulator versions changed, so the result alone is not proof that the
compiler alone caused failures. A cross-emulator experiment is prepared
to run the identical strict -O2 ELFs with each emulator version. No
executable is published or copied onto a vehicle.

## Identical binary cross-emulator comparison

[Actions run 50541897962, cross-emulator job](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/50541897962/job/155951426060)
built strict base-SH4, little-endian, freestanding Linux ELFs at default -O2
using the same source. No dynamic loader; both checked ELF flags 0x9.
Each exact executable was then run under both QEMU versions.

| Build toolchain | QEMU 7.2.22 | QEMU 10.0.13 |
|---|---|---|
| Bookworm GCC 12.2.0 | FAIL (24) | FAIL (24) |
| Trixie GCC 14.2.0 | PASS (0) | PASS (0) |

The result follows the build toolchain, **not** the emulator version.
The SHA256 values, version strings and individual exit codes are retained
in [r02d_cross_emulator.log](../evidence/r02d_cross_emulator.log). This narrows
the failure to the build-toolchain side (compiler, assembler, linker,
compiler runtime or their interaction); it does not prove a particular
GCC optimization bug or the ancient native QNX compiler's behavior.
Use the experimentally passing GCC 14 path for further Linux SH4 research.
The old failing optimization gate is retained transparently.

Next: prepare a freestanding SH4 decoder-to-render test on synthetic footage,
then obtain a compatible licensed QNX build host. Neither step needs the
installed ZUSB yet; it remains necessary for target-specific ABI and graphics
validation. No proprietary code or generated ELF is redistributed.
