# R02G — native QNX benchmark preparation and real-clock portability

Date: 2026-12-19. No firmware, ECU, graphics device, phone, network transport
or native target execution. The private licensed SDK and any generated
executables stay local.

## Standalone benchmark

The new `bench/playback_bench.c` integrates the pinned and locally corrected
decoder, band16 renderer, private double-buffer presenter and R02F scheduler.
Only a locally generated, embedded 800x480 constrained-baseline fixture is
accepted. No media file arguments, network, device access or GF operations.
The two modes are:

- `throughput`: unpaced decoding and full mock frame presentation. Time
  decoder calls, output retrieval, staged conversion/copy and verification
  separately; present all 30 source frames.
- `paced`: real POSIX monotonic 30 fps timeline with 12 ms admission budget.
  The scheduler may drop only decoded output, never compressed references.
  Retry an early image only while it is valid, using a bounded nanosleep.
  Measure late/early counts, commits, completion lateness and wall timing.
  An overdue mock commit is recorded truthfully. A clock, decode, reference
  or transaction error fails the test rather than automatically recovering.

The wall time includes waits, reference hashing, orchestration and decoder
work; individual times are measured separately. The real clock is the
clock of the **machine running the benchmark**. Hash overhead also affects
paced deadlines. Host times are not CIC MID FPS or native QNX latency.

Fixture generation uses FFmpeg to produce two trusted one-second fixtures
and decode independent YUV reference, with the independent scalar packed
reference from R02E. The C bundle embeds per-frame FNV-1a comparison
checks (not a security/authenticity hash); R02E/F retain exact byte
verification. Every decoded frame and visible mock front is checked,
including retaining the previous front on a late drop. The source bundle
manifest uses SHA256 to detect changes against that local manifest, not
cryptographic origin attestation. Generate it yourself; never use
downloaded/untrusted C/media bundles.

The 5 MiB bounded test heap includes two mock surfaces, scratch and
decoder/copy allocations. Static storage, executable mappings, stack,
GF and iDrive allocations are excluded.

## Native build recipe

The user-supplied SDK copy was inspected privately; it lists the required
QNX 6.3.0 GCC 3.3.5 SHLE variant and all 26 files in the new minimum
layout check (file names only). Configuration selects SH4 little endian
and the installed headers expose monotonic clock, nanosleep and needed
integer constants. This does not establish a usable installation.

The **partial extraction**, deliberately not a full installed SDK, fails
minimum layout inventory (20 paths missing, 2 sampled tool files not
executable). The independent Linux i386 probe still returns ENOEXEC (8)
and the 32-bit loader is absent. No QNX compiler was executed, and no
native QNX binary has been created. See
[evidence](../evidence/r02g_qnx_preflight.json).
A compatible, licensed i386 Linux build environment and a full installed
SDK are prerequisites, not automatically solved by possessing an ISO.

New build-only recipe:

1. On a modern trusted host with FFmpeg, GCC and Python, generate the
   local fixture source bundle:
   `bash prepare_r02g_fixture.sh /path/to/new/local-motion motion`.
   Optionally generate a separate multislice bundle.
2. In an isolated local Linux x86 VM supporting i386, with valid licensed
   SDK properly installed, copy only this public project source, exact
   public decoder source and the self-generated fixture bundle. Set the
   actual absolute `QNX_HOST` and `QNX_TARGET` as directed by the SDK.
   Use an appropriate compatible VM (not a privileged car-connected host).
   Do not publish or send SDK files, credentials or firmware to CI.
3. Verify the license; only if confirmed, set
   `QNX_LICENSE_CONFIRMED=1` for the following command:
   `sh build_qnx_playback_bench.sh /absolute/path/to/h264bsd /absolute/path/to/local-motion`.
4. The script fails closed at the minimum SDK layout, independent i386 or
   qcc variant preflight, fixture source checksum, compiler or static ELF
   gate. Compile **both -O0 and -O2** explicitly with the inspected variant.
   Require native QNX/SH4/LE compile macros and 32-bit sizes for the benchmark.
   Audit dynamic ELF loader, entry, flags, load bounds, and restrict
   DT_NEEDED to SDK-listed `libc.so.2` with no RPATH/RUNPATH. If actual
   linker output differs, stop and review (do not relax silently).
   Publish validated executables and readelf/hash reports **only locally**
   after both builds succeed. Never run target binaries in the build script.

The recipe builds ABI smoke, scheduler mock test, real-clock adapter test and
playback benchmark. A future authorized isolated spare-target lab must
validate the actual loader/dependencies, ABI, timing and memory; none of
these files are flash images. No car transfer/installation is included.

## Host test results

Local x86-64 host sanitizer run passed both fixtures in throughput and
paced modes (120 frame executions). Real-clock adapter and static recipe
tests also passed. The benchmark uses first-party warnings as errors;
upstream h264bsd emits compiler warnings (including possible-uninitialized
concealment values) and is still restricted to trusted synthetic streams.
No arbitrary input decoder safety claim. Local leak sanitizer disabled due
to ptrace; fail-fast ASan/UBSan and arena accounting enabled.

- [Host benchmark evidence](../evidence/r02g_host_bench.log)
- [Static SDK host/preflight evidence](../evidence/r02g_qnx_preflight.json)

Public [CI run 50545628426](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/50545628426) passed all static tests, 64-bit ASan/UBSan and 32-bit Linux checks. The independent i386 execution probe passed on the runner; the four 32-bit benchmark executions ran directly (not emulated). All 240 CI frame executions were presented with matching per-frame references, zero late drops and zero live arena allocations at shutdown. The 32-bit peak requested heap was 4,360,728 bytes (motion); the 64-bit peak was 4,421,000 bytes. The timing numbers are Linux runner measurements only. See [CI evidence](../evidence/r02g_host_ci.log). No proprietary SDK was used. **32-bit Linux is not native QNX.**

The native recipe also returned exit 2 on the incomplete private SDK inventory, without producing a build output directory.
