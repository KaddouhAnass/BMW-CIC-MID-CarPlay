# R02Z — integrated native QNX compile and exact reference import audit

2026-12-27. **Offline compile/link and static analysis only; NOT flashable.**
No head unit was connected, no QNX SH executable was run, no HmiMain/firmware
was modified, and no real graphics service, display, iPhone, camera or
transport was tested.

## Reproducible inputs

The temporary workspace needed to be restored. The project source was
retrieved at R02Y commit `fd5cf0430de7da051efca9dd3bc4522aef8f1178`
and checked against Git blob hashes. A fetched decoder source failed its
pinned hash check; rather than silently substitute it, the new public
[decoder recovery workflow](../.github/workflows/recover-decoder-inputs.yml)
cloned the pinned upstream revision, verified all 55 source blobs and
produced an unmodified licensed upstream-source artifact (successful
[run 52091556558](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/52091556558)).
The downloaded artifact matched its SHA-256. All 55 sources reverified
locally before applying the existing seven-site deblocking UB patch.
The two trusted synthetic H.264 fixtures were regenerated; both hashes
match R02Y. No QNX or BMW proprietary file was sent to CI.

Restored the authorized QNX Momentics 6.3.0 SP3 SDK and the Core OS 6.3.2A
upgrade supplied on the original ISO, in an offline Debian i386 QEMU VM.
The installer completed, and its QNX configuration lists the core upgrade.
The explicitly selected QCC variant is `3.3.5,gcc_ntoshle` with
`-Wc,-std=gnu99,-m4` (compile) and `-Wc,-m4` (link).
A separate verbose compilation verified the selected 3.3.5 compiler and
little-endian SH4 options, rather than assuming the legacy default.
Source transfer and binary output transfer MD5s were independently matched
on both sides. No activation data was transmitted from the offline VM.

## Results

| Check | Result |
| --- | --- |
| Host policy regression | 51 scenarios, 37,033 assertions x 4 configurations |
| Host generated media regression | 240 frame executions; 92,160,000 candidate pixels |
| Native unit model links | 4/4 (reference/fast x -O0/-O2) |
| Native decoder/renderer/guard links | 8/8 (motion/multislice x priority 0/1 x -O0/-O2) |
| Independent readelf and ELF parser | 12/12 ELF32 LE SuperH, genuine emitted e_flags 0x9 (SH4) |
| Native interpreter | 12/12 /usr/lib/ldqnx.so.2 |
| Native direct DT_NEEDED | 12/12 only libc.so.2 |
| Exact MID reference import contract | 100/100 requirement occurrences, all 12 binaries passed |

The 100 import occurrences are four unit binaries x nine and eight
decoder binaries x eight, not 100 distinct functions. The section-header-
independent script compares SysV symbol lookup, kind, COPY size and
supported relocation forms against the exact 9283251A private MID libc
(SHA-256 `3efad924ac6b537a17eb3437aac494a3275bdd05c226e8a12ee7538aa573170e`).
All emitted ELF flags were read directly from linked outputs with no header
editing. The 0x9 condition is satisfied for R02Z's 12 outputs; the prior
0x8 R02V/R02X outputs remain historical observations, not retroactively
fixed. Static audit is **not** a guarantee of compatible instructions,
ABI, dynamic loader, real device behavior, or startup on a CIC.

The decode binaries' total PT_LOAD memory extents are approximately
5.20–5.31 MiB, including compiled fixture and static arena reservation.
This is **not** actual head-unit RAM consumption or measurement of free
memory, and excludes runtime stack, loader, libraries and driver overhead.

Evidence: [full native import audit](../evidence/r02z_native_audit.json),
[build/host provenance](../evidence/r02z_build_provenance.json).
Only project-authored scripts and static evidence are published.

## Reproduce (authorized SDK owner)

1. Run `bash tools/stage_r02z_inputs.sh /path/to/pinned/h264bsd /new/staging`
   on a modern host with Python 3 and FFmpeg/libx264. It refuses a
   mismatched source tree and emits only private staged sources/fixtures.
2. Transfer the staged directory by verified offline media into the
   licensed Linux i386 SDK host. Source its SDK environment and run
   `sh tools/prepare_r02z_native.sh /absolute/new/output` from the staged
   sources. This builds private test ELFs only; do not execute them on CIC.
3. Transfer the outputs to a modern host without modifying them.
   `python3 tools/audit_r02z_native.py /path/to/output /path/to/exact/private/ref-libc.so.2`.
   It returns nonzero unless all twelve have the required static contract
   and 0x9 flags; it refuses a different provider fingerprint.

## Next gate

R02AA: review the failure/recovery model, specify independent observer
requirements and safe non-mutating recovery gates. R02AB: prepare bench
read-only identification and runtime test requirements. Actual unit ZUSB,
native loader behavior, exact graphics ABI/direct development link path,
ownership, mapping, completion and independent state readback remain hard
gates before any real frame. No claim of a working CarPlay receiver or
in-car feasibility yet. The original graphics TDK and patch are useful for
future comparison, but are not needed for the completed libc-only
compile/link experiment.
