# R02AG — first genuine GF native links; strict SH4 achieved, ambiguity remains

2026-12-30. Offline compilation, linking, and static ELF inspection only.
**Not deployable. No target ELF was executed, no real display frame was drawn,
no phone transport was tested, and no vehicle communication or flashing occurred.**

## Restored development environment

The saved Debian 3.1 i386 base disk and kernel/initrd matched their recorded
SHA-256 values. The saved public QEMU 10.0.13 bundle was restored. Its TCG guest
had no network interface. A separate private disk preserved the original base.
The original owner-authorized Momentics 6.3.0 SP3 ISO was reinstalled via the
unmodified installer (SDK and GNU utilities, no Eclipse). The authorized Java
1.4.2_19 runtime and the Core OS 6.3.2A upgrade from that ISO were installed
normally. qconfig listed both the SP3 base and Core OS 6.3.2, and qcc listed
3.3.5,gcc_ntoshle. Online activation was not verified. No licensing mechanism
was altered. A guest restart required the legacy Linux noapic boot option.

The genuine Patch 841 SHLE libgf.so.1 from R02AF was staged privately as a
standalone linker input; no patch installer ran or library was replaced in
the SDK target tree or car. The candidate declaration from R02R was unchanged.
Input file checks and output MD5s agreed across both sides of the VM transfer.
The original GF header is still missing; the narrow declaration is not the
complete vendor ABI.

## Results

| SDK and probe | O0 bytes / ELF flags | O2 bytes / ELF flags | Links |
| --- | --- | --- | --- |
| SP3, R02R narrow client | 4654 / 0x1 | 4686 / 0x1 | 2/2 |
| 6.3.2A, narrow client | 4780 / 0x1 | 4812 / 0x1 | 2/2 |
| 6.3.2A, narrow client + frame-bandwidth calculation | 5161 / 0x9 | 5049 / 0x9 | 2/2 |

Six successful genuine native links. No stand-in or fake DSO was used.
All six have ELF32 little-endian EM_SH, the QNX interpreter
`/usr/lib/ldqnx.so.2`, the two DT_NEEDED libraries libgf.so.1 and libc.so.2,
and a live R_SH_JMP_SLOT (164) relocation for gf_surface_get_info.
No RPATH/RUNPATH was observed.

The integer-only clients carry SH1 subtype 0x1 despite the explicit -m4
compiler selection. The existing audit correctly rejects them; no ELF flag
was rewritten and no gate was relaxed. With an independent, useful pitched
full-frame transfer bandwidth arithmetic function added in a separate object,
the same toolchain emitted strict SH4 subtype 0x9 in both optimization modes.
This is compile-only evidence, **not a measured playback rate or actual rendering**.

## Exact MID reference import check

All six clients require the same six names. Five resolve uniquely by the
existing name/kind/COPY-size rules. The GF query itself is a unique match,
including a live relocation. The sixth, __set_fpscr, is defined as a 48-byte
function by both exact MID libraries. Both definitions match the symbol kind;
neither is an absent requirement. The two reference function byte digests
differ. The Patch 841 definition has a third digest. No relocation begins
inside any of those 48-byte ranges in the inspected dynamic relocation
tables; this does not remove the possibility of external dependencies,
semantic differences, or different loader scopes.

The two strict SH4 outputs reached the original R02R audit's unique-provider
gate and failed on this ambiguity. The four 0x1 outputs were rejected at
the earlier architecture gate; an independent diagnostic name/kind check
reports the same five unique and one ambiguous requirement without changing
the existing audit. See [machine-readable evidence](../evidence/r02ag_genuine_gf.json).

## Reproduce the compile-only experiment

In the licensed isolated 6.3.2A host with the exact SHA-256 pinned private
provider from R02AF, copy gf_contract.h, gf_link_probe.c and the new
[bandwidth source](../bench/gf_frame_bandwidth.c) to a private scratch
directory. For each o=0 and o=2, run:

```sh
qcc -V3.3.5,gcc_ntoshle -Wc,-std=gnu99,-m4 -O"$o" -Wall -W -Werror \
  -c gf_link_probe.c -o client-O"$o".o
qcc -V3.3.5,gcc_ntoshle -Wc,-std=gnu99,-m4 -O"$o" -Wall -W -Werror \
  -c gf_frame_bandwidth.c -o bandwidth-O"$o".o
qcc -V3.3.5,gcc_ntoshle -Wc,-m4 client-O"$o".o bandwidth-O"$o".o \
  /private/patch841/libgf.so.1 -o client-O"$o"-genuine
```

Use the existing audit_gf_link.py with the two pinned private reference
providers. Expected audit outcome is **fail closed** until the duplicate
definition is resolved. Never execute or install the resulting ELF on a car.
The commands are the observed compile/link recipe with scratch paths
generalized. No proprietary files or license credentials are distributed.

## Next gate

Determine the actual QNX loader symbol resolution and ABI implications of
the duplicate __set_fpscr definitions, with isolated reference analysis;
do not suppress the strict audit. The installed MID ZUSB, graphics ownership,
safe spare-bench runtime and recovery remain independent, unsatisfied gates.
