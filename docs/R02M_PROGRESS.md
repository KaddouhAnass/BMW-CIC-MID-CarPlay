# R02M — bounded playback profiles and reference graphics evidence

Date: 2026-12-20. Offline synthetic host/compile-only QNX lab, never
car communication, firmware flash, device access, actual display surface
acquisition, or QNX target execution.

## Playback profiles

The 5 MiB R02K/R02L mock playback benchmark allocated two 768,000-byte
ARGB1555 surfaces. We retained the original default and compiled four
separate experimental profiles, using exactly the verified decoder pin
and the same two 800×480, 30-frame synthetic fixtures. The 16-row scratch
band remains 25,600 bytes. A 4.5 MiB arena retains both pixel surfaces;
3 MiB digest-only variants have no pixel surface at all. The latter
stream each band into a transactional FNV-1a digest, preserve the prior
committed digest on abort, and check the embedded oracle. They do **not**
retain or display pixels, simulate graphics allocation or prove that
real staging/scanout memory is free.

| Profile | Capped arena | Retained pixel surfaces | Converter |
|---|---:|---:|---|
| baseline | 5 MiB | 1,536,000 B | reference |
| full_ref | 4.5 MiB | 1,536,000 B | reference |
| full_lut | 4.5 MiB | 1,536,000 B | LUT candidate |
| digest_ref | 3 MiB | none | reference |
| digest_lut | 3 MiB | none | LUT candidate |

The LUT candidate uses the previously exhaustively checked integer
converter, selected at compile time for all bands. It adds ~5 KiB of
per-call stack tables; that stack is not accounted in the bounded heap.
Existing default behavior is unchanged except for profile observability.

## Host evidence

Three normal throughput repetitions per profile per fixture, alternating
forward/reverse order, plus one paced run per profile. GCC 14.2 x86_64
`-O2` on shared AMD EPYC host, FFmpeg 7.1.6. Repeated results are host-only;
no CPU-cycle extrapolation to SH4 is justified. The separate ASan/UBSan
profile sweep used `-O1` and disabled leak detection; bounded allocator
statistics still checked live allocations, allocation failures and faults.

| Fixture | Two-pixel-surface peak request | Digest-only peak request | 4.5 MiB remaining extent headroom |
|---|---:|---:|---:|
| Motion | 4,421,000 B | 2,885,000 B | 297,552 B |
| Multislice | 4,361,306 B | 2,825,306 B | 357,248 B |

The full-surface fixed cap is reduced by 524,288 bytes (10%) without
reducing the observed allocation peak. Removing the two simulated
surfaces in digest mode saves exactly 1,536,000 bytes of requested memory;
it is a lower-bound diagnostic, not a production memory saving.

| Fixture | full_ref median staged present (30 frames) | full_lut | Difference |
|---|---:|---:|---:|
| Motion | 37.77 ms | 29.61 ms | -21.6% |
| Multislice | 32.31 ms | 26.36 ms | -18.4% |

Comparisons use the same two-pixel-surface profile/cap; digest timing
includes hashing inside the write callback and is not directly comparable
with RAM copy timing. The normal/sanitizer profile matrix passed 60 runs
(1,800 decoded and presented frames, zero dropped); one sanitizer-paced
commit finished outside its timing budget. A separate legacy R02G
regression also passed its expected scheduling/verification logic but
its multislice paced run dropped 11 of 30 frames. This is evidence that
these shared-host timings vary, NOT a target throughput guarantee.
GCC warned about potentially uninitialized picture-order-count variables
in the pinned upstream decoder; do not assume arbitrary input safety.
Digest transaction checks, 80 band geometry checks per converter,
existing presenter and playback fault/cancellation tests with both
converters, and all 66 Python static tests passed. See
[full host evidence](../evidence/r02m_host_profiles.json).

## Native compile-only evidence

Staged public sources and locally generated fixtures were byte-compared
against all 122 files extracted from the legacy guest after clean shutdown.
With the original installed QNX SP3 GCC 3.3.5 `gcc_ntoshle` explicit `-m4`
`-O2`, all ten profile executables linked. All ten are SH4-flagged (0x9),
ELF32 LE, with the QNX loader and only `libc.so.2` DT_NEEDED. All 16 required
symbol checks per binary passed both the SDK and reference boot libc audit.

| Motion variant | PT_LOAD memory sum | Static zero-fill bytes |
|---|---:|---:|
| baseline | 5,513,788 | 5,250,836 |
| full_ref | 4,989,500 | 4,726,548 |
| full_lut | 4,989,484 | 4,726,540 |
| digest_ref | 3,416,228 | 3,153,688 |
| digest_lut | 3,416,228 | 3,153,696 |

PT_LOAD includes embedded fixture, text and data, not total runtime process
RSS or actual GF/OS footprint. The full_lut reduces static load size by
524,304 bytes vs the new baseline. No target ELFs have been executed or
distributed; see [native evidence](../evidence/r02m_native_profiles.json).

Reproduce host tests: `bash run_r02m_profiles.sh /private/pinned-h264bsd`.
For compile-only reproduction, prepare and verify the pinned decoder and
fixture bundles with the existing host tools, copy the public src/bench/tests
and `build_qnx_r02m_profiles_guest.sh` into a private guest build directory,
then run the guest script only with valid authorization. Independently
check staged bytes, ELF, dependency and reference symbol contracts on the
modern host. No USB/OBD/install instructions to a vehicle are included.

## Stronger graphics provenance

The same exact reference boot filesystem includes `devg-fpga.so`, which
is an SH4 ELF with dependencies on `libffb.so.2` and `libc.so.2`. The
configured ARGB1555 display mode has a blitter enabled in its configuration.
Nine selected hash-reachable callable exports include core/context and
memory/mode registration, `fpga_core_blit1`, `fpga_core_blit2`, and
`fpga_blitter_copy` / blend / fill. This is better evidence of an existing
copy/blend/fill path than the config flag alone, but neither the callable
signatures nor real hardware execution or YUV conversion were verified.
Software fallback, layer ownership, pitch and cancellation remain open.

The embedded reference libc marker is `632-1539`, GF `632-1862`, FPGA
driver QNX version `632`, GCC `3.4.4`; `io-display` reports `630SP2-1517`.
The installed SDK libc identifies itself as `6.3.0SP2` despite the SP3
installer. These are component build markers, not proof of the complete
OS version or compatibility of every component. The original supplied SDK
ISO contains the separate vendor 6.3.2A Core OS upgrade and release notes.
No additional upload is necessary for that candidate. It is not yet
installed: preserve the original working sysroot/VM, review the upgrade
requirements and compare the new development library ABI in a separate
private environment. QNX's contemporary Advanced Graphics TDK patch notes
also list 6.3.2 as a supported target family, but the exact client header
and vendor GF ABI are not yet matched:
https://www.qnx.com/developers/articles/inst_2709_2.html

[Graphics evidence](../evidence/r02m_reference_graphics.json) contains only
summary metadata and hashes. It does not contain device binaries, full
configurations, register mappings, proprietary SDK or firmware files.

## Next: R02N

Evaluate the existing authorized Core OS 6.3.2A upgrade on a separate
snapshot (no modification to the car), compare reference libraries and
resolve the matching GF client development headers. Native compile-only
results do not replace the ZUSB and isolated target runtime checks.
