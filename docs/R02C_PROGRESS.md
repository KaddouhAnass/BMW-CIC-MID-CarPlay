# R02C — staging-surface contract and SH4 architecture test route

Date: 2026-12-19. Still offline. No ZUSB, firmware write, real display
access, phone connection or native QNX executable is required or claimed.

## Transactional staging-surface abstraction

The R02B band renderer delivers rows synchronously. A failed callback can
leave earlier rows consumed; presenting each band directly on visible
scanout would risk partial frames. The new portable `mid_presenter` imposes
an explicit transaction on a backend implementing these operations:

1. Validate complete frame geometry, plane lengths and scratch footprint.
   Reject invalid input before any backend operation.
2. Cooperatively check cancellation, then acquire PRIVATE staging with
   `begin`. A failed begin must have acquired no ownership.
3. Write tightly packed ARGB1555 rows using bounded reusable scratch;
   check cancellation before each write.
4. Check cancellation before commit. Commit must publish one complete
   frame and release the transaction. If commit fails, it must publish
   nothing and leave ownership available for discard.
5. On cancellation after begin, write failure or commit failure, call
   `abort` once. If abort fails, latch the presenter in a recovery-required
   state: subsequent presents do not call the backend.

The mock backend uses ordinary RAM, with separate staging and visible arrays.
It verifies complete-frame byte-for-byte parity with the R01 reference,
including padded destination bytes; it preserves the old front on every
simulated failure. Host tests cover invalid preflight without callbacks,
reentry rejection, a successful transaction, cancellation at each of five
boundaries, acquisition failure, each of three write failures, commit failure,
and the abort-failure lockout. ASan/UBSan passed the presenter test with leak
detection disabled. Prior 80-band-configuration tests passed after validation
was factored out. See `evidence/r02c_host_presenter.log` and
`evidence/r02c_presenter_sanitizer.log`.

This is a *required backend contract*, not a claim that GF implements it.
The mock allocates full staging and visible arrays; scratch reduction is
separate from total surface memory. The API is synchronous, cooperative,
single-threaded; callbacks must obey the documented ownership and atomicity
rules. Cancellation cannot interrupt a blocked callback or guarantee
factory-camera hand-back. Recovery from failed discard is deliberately not
implemented. A real backend needs verified GF ABI, ownership, layer lifetime,
atomic visibility, bounded execution, camera arbitration, restoration and a
separate safe spare-unit test. Never map a raw register or guessed structure.

Reproduce host tests:
```sh
sh run_r02c_host_tests.sh
```

## SH4 architecture check (not QNX)

The local environment still has no usable QNX i386 execution path (R02B
ENOEXEC), no QEMU binary, no SH4 cross-compiler and no VM runtime observed.
A publicly reproducible intermediate test is therefore prepared using
Debian Bookworm's GNU SH4 Linux cross-compiler, glibc cross development
files and QEMU Linux user emulation. This uses the actual SH4 instruction
set in an emulator, not BMW hardware or QNX system calls. It cannot prove
QNX binary compatibility, target speed, real driver availability or CarPlay.

### First CI run and correction

GitHub Actions run 50513114928 installed GCC 12.2 and QEMU 7.2.22;
the hosted x86 tests passed. The first hosted SH4 Linux executable linked
against Debian's cross glibc had ELF flag `0xc, sh4a` despite `-m4 -ml`.
QEMU then faulted with exit 139 before finishing the reference test.
The exact crash cause is not proven. This result is not a passing
base-SH4 or QNX test.

The revised `run_sh4_linux_tests.sh` compiles the four renderer modules
plus a small freestanding test with explicit base-SH4 options, verifies
each object and the final ELF as base SH4, links without libc (using
compiler support library only), and runs with QEMU's sh7750r model.
The harness checks 32-bit size, byte order, black pixel encoding,
24,576 deterministic pixels for reference/candidate parity, full staged
submission, and simulated later-band failure retaining the previous front.
It uses the Linux SH exit syscall only, not QNX. The workflow runs on
public standard CI with a pinned checkout, read-only input mount and
no proprietary dependencies. Version output is retained in CI; package
versions can vary over time.

### Verified later CI results

The initial freestanding retry stopped on QEMU's CPU-list diagnostic
status; that non-test diagnostic was corrected. A subsequent run showed
even a relocatable GCC object had the SH4A flag. Explicit assembler
`--isa=sh4` constrained the generated instruction set without rewriting
ELF metadata. Run 50513631298 verified every renderer object and a linked
ELF32 little-endian **base SH4** executable (flag 0x9). QEMU sh7750r
executed the smoke to exit 11, meaning the initial black-frame conversion
returned an error instead of succeeding. The exact cause is unknown.
A shared overflow-safe 32-bit multiplication bounds check was introduced
and compared against the division reference on 20,736 boundary combinations
and 100,000 deterministic random inputs. Host tests passed; run 50513792736
again built verified base-SH4 ELF but returned exit 11. The bounds rewrite
therefore did not resolve the emulator failure and must not be described
as having done so. Added finer diagnostic exit codes to isolate initialized
planes, runtime footprint arithmetic and cross-module validation.

### Breakthrough: optimization-sensitive SH4 smoke

Action run 50513988390 passed the new initialized-plane, local arithmetic,
and cross-module band validation checks before again failing initial
conversion (exit 11). The disassembly was captured. This narrowed the
problem but did not establish its root cause.

Action run 50514126118 compared `-O0` and `-O2` using the same explicit
base-SH4 ISA, freestanding harness and QEMU sh7750r model. **The -O0
test passed**: the 32-bit little-endian black-frame check, 24,576
deterministic pixels for both matrices, reference/candidate parity,
staged frame parity and simulated later-band failure all completed.
The `-O2` executable still returned 11 on the first conversion.
The combined workflow is correctly red because one run failed.
This establishes optimization-sensitive behavior in this particular
compiler/emulator/test configuration; the cause (compiler code generation,
undefined behavior, ABI detail or emulation issue) is not proven. The
unoptimized result is a correctness smoke test, not a performance result.
See selected exact log lines in `evidence/r02c_sh4_ci.log`.

**Verified: Linux base SH4 cross-compilation, linking, and a successful
unoptimized emulated renderer smoke. Not verified: optimized SH4 correctness,
QNX native ABI or any device FPS.** Never install these Linux test
executables in BMW QNX. See Actions run logs for the full record.

- https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/50513631298
- https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/50513792736
- https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/50513988390
- https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/50514126118

Manual equivalent on a compatible disposable Debian Linux VM:
```sh
sudo apt-get update
sudo apt-get install gcc-sh4-linux-gnu libc6-dev-sh4-cross qemu-user binutils
sh run_sh4_linux_tests.sh
```
Never deploy Linux SH4 binaries to the BMW QNX head unit. QNX build recipe
also now includes the portable staging mock test as a separate executable,
but its actual compilation remains pending until a compatible, legitimately
licensed SDK host is available.

## Sources

- Debian gcc-sh4-linux-gnu: https://packages.debian.org/bookworm/amd64/devel/gcc-sh4-linux-gnu
- Debian libc6-dev-sh4-cross: https://packages.debian.org/bookworm/amd64/libdevel/libc6-dev-sh4-cross
- QEMU user mode: https://www.qemu.org/docs/master/about/
- Standard GitHub-hosted runners: https://docs.github.com/en/actions/reference/runners/github-hosted-runners
- R02B prior blocker evidence and supplied reference graphics files (not redistributed).

## Next

Isolate the optimized SH4 failure by comparing translation units and
compiler options; retain -O0 as a correctness baseline, not a performance
solution. Continue
pursuing an isolated licensed QNX host for the native ABI. A real GF
implementation is deferred until exact target ABI and ZUSB are established.
