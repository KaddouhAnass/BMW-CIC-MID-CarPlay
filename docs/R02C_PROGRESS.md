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

`run_sh4_linux_tests.sh` compiles the reference, exhaustive alternative
kernel, band and mock-presenter tests with `-m4 -ml`, checks ELF32
little-endian SH4 headers and executes with `qemu-sh4` and the Linux
sysroot. No proprietary dependency or untrusted input. The workflow uses
the standard Linux runner, a read-only working tree mount, read-only
repository token, a pinned checkout revision, and disposable Debian
container. Package/image versions may vary over time; versions are
reported in logs. This is a proposed reproducible architecture check,
not an exact historical QNX toolchain reproduction. The SH4 build and
execution status must be read from actual Actions logs; as of preparing
this checkpoint, no such result has been verified.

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

Verify the SH4 Linux checks if workflow execution is available; continue
pursuing an isolated licensed QNX host for the native ABI. A real GF
implementation is deferred until exact target ABI and ZUSB are established.
