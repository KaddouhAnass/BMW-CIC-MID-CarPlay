# R02BC — Original QNX compiler acceptance and code-size review

## Scope and environment

R02BB's opt-in C99 reader was previously tested in host and Linux SH4
emulation, but the historical QNX compiler was unavailable for that
revision. On 2027-01-02 the authorized original SP3 ISO and verified
Debian 3.1 i386 base were restored in an isolated offline VM. The original
vendor installers completed Momentics 6.3.0 SP3 plus Neutrino Core OS
6.3.2A. No SDK binaries, private license information, objects or VM disk
are included here. Activation was not performed over a network.

Verified source commit: `42bcb5d753ad86d84903354bf3c68423c28adb7b`.
The preparation verified 55 pinned upstream blobs; all 59 staged
file checksums passed again inside the VM. The candidate was built with
the existing R02BB compile-only script. The baseline used the same
prepared source and the same compiler settings, omitting only
`-DR02BB_INLINE_BITS` (the stream implementation guard is otherwise
inert). The verbose driver identified GCC 3.3.5's SuperH cc1 with
`-m4 -ml -std=gnu99 -O2`; every object's .comment reports GCC
3.3.5 (qnx-nto).

## Results

**8/8 compile-only objects passed**: stream, CAVLC, VLC and boundary
unit for each variant. Guest/host transfer checksums matched for all
eight. An independent ELF header/section audit and host readelf confirmed
ELF32, little-endian, EM_SH, ET_REL. All eight have actual e_flags
`0x3` (SH3); these are integer relocatable objects, not strict 0x9 SH4
executables. The recorded compiler target is SH4 little-endian but the
assembler emitted the narrower architecture flag for these objects.
No flags or object bytes were modified. This is not proof of native
linking or loader acceptance.

| Object | Baseline .text (B) | Candidate .text (B) | Delta (B) |
|---|---:|---:|---:|
| h264bsd_stream | 352 | 352 | 0 |
| h264bsd_cavlc | 3,200 | 4,480 | +1,280 |
| h264bsd_vlc | 800 | 1,376 | +576 |
| Decoder subset total | 4,352 | 6,208 | +1,856 (42.65%) |
| Boundary test object (not production decoder) | 864 | 1,184 | +320 |

The original stream implementation is byte-identical across variants.
Defined global and undefined global/weak symbol name sets match for all
four object pairs; this is not a full ABI or behavioral verification.
The sizes are section sizes of three selected decoder translation units,
not final linked size or overall decoder growth. R02BB's independent
boundary and frame tests remain unchanged; these QNX objects were never
linked or run.

See [structured evidence](../evidence/r02bc_qnx_compile.json) for the
immutable object fingerprints, sizes, actual flags and symbol sets.
Public CI can verify the public code and prior synthetic tests, not
re-run this private licensed compiler environment.

## Decision

Keep the existing default decoder and R02BB optimization opt-in.
The compiler acceptance gate is satisfied but the older compiler's
42.65% growth in the affected decoder subset is a material trade-off.
There is no native CPU or FPS measurement and no reason to promote the
candidate without native performance/size evidence. Next offline work
may compare a smaller candidate or perform a separate compile/link-only
evaluation under the same licensed environment; do not infer hardware
behavior from the old toolchain. Nothing here changes firmware, HMI,
vehicle coding, graphics ownership, transport, or the physical target
identification gate. ZUSB and separately approved spare bench validation
remain outstanding.
