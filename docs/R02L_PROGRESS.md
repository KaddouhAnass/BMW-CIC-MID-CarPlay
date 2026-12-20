# R02L — reference firmware dynamic-contract audit

Date: 2026-12-20. Static comparison only; no ECU communication, execution,
firmware write, injection, HMI hook, or graphics attach.

## Recovered reference provenance

The previously supplied three-part CM63F1 archive was restored privately.
Only the reference `9283251A.0pb` was read. The uncompressed boot filesystem
was obtained with the original licensed QNX 6.3.0 SP3 `dumpifs` inside the
network-disconnected legacy VM, using an input disk mounted read-only.
The extracted libc and GF library were independently byte-compared to
file extents in the uncompressed image. The extracted GF SHA-256 also
matches the existing R01 reference exactly. `dumpifs` listed these paths:

- `/lib/libc.so.2` -> `/proc/boot/libc.so.2`
- `/usr/lib/ldqnx.so.2` -> `/proc/boot/libc.so.2`

This reference's loader is supplied by the boot libc itself. Its ELF is
32-bit little-endian SuperH, e_flags 0x9 (SH4), SONAME `libc.so.2`, no
DT_NEEDED dependencies, and no symbol-version tags detected. The SDK
and firmware libc hashes differ, so equal names do not prove equal code.

## Dynamic symbol and relocation results

The new [audit tool](../tools/audit_qnx_imports.py) reads PT_DYNAMIC,
PT_LOAD, the SysV hash/symbol/string tables and dynamic relocations, without
relying on section headers (the processed reference libc lacks useful
section headers). It follows actual SysV symbol lookup chains and verifies
external symbol kinds and COPY-relocation object sizes. It refuses
unsupported symbol-version tags or relocation forms rather than guessing.
A symbol named by `R_SH_COPY` can appear *defined* in the executable; a
simple undefined-symbol-only check would miss it.

| Program | Required symbols per build | -O0 | -O2 |
|---|---:|---|---|
| QNX ABI smoke | 6 | matched | matched |
| Playback lifecycle mock | 7 | matched | matched |
| POSIX clock test | 9 | matched | matched |
| Full H.264 playback benchmark | 16 | matched | matched |

All eight exact R02K hashes were rechecked: 76 per-artifact symbol
requirements, 18 distinct names, zero unmatched. All requirements also
matched the installed SDK libc. Independent GNU `readelf -Wr` and
`readelf -D -Ws` cross-checks agreed with the requirements and provider
symbol metadata. In particular, `errno` is 4 bytes and `_Stderr` is 80
bytes in both the benchmark's COPY requirements and the reference provider.

Use the tool with **local private files only**:

```sh
python3 -B tools/audit_qnx_imports.py /private/benchmark /private/reference-libc.so.2
```

Omitting libc inventories the required symbols without claiming a match.
See [R02L machine-readable evidence](../evidence/r02l_reference_abi.json)
for digest provenance and per-artifact results. All 66 repository Python
tests passed, including 12 new synthetic ELF tests. No firmware, SDK
files or compiled executables are shipped.

## Graphics and memory gate

The same boot image supplies `libgf.so.1`, with `libc.so.2` as its only
DT_NEEDED library. Twelve selected callable exports are reachable in
its dynamic symbol hash, including `gf_surface_get_info`,
`gf_layer_choose_format`, `gf_draw_blit2`, and `gf_display_wait_vsync`.
This is useful evidence of an API path but **not** proof that the FPGA
accelerates those calls, nor that the relevant layer is safe to acquire.
The installed base SDK includes graphics driver headers but no GF client
header directory or SH little-endian libgf link library was identified
in the checked standard SDK directories. A separately licensed Advanced
Graphics TDK is a candidate source of correct headers and development
libraries; the exact version/signature match remains to be determined.
QNX documented a separate 6.3-era TDK package for Linux hosts:
https://qnx.com/download/feature.html?programid=14393
The corresponding installation note describes 6.3.0 SP2; do not assume
it matches SP3 or BMW's GF ABI without verification:
https://www.qnx.com/developers/articles/inst_1950_2.html

The optimized executable's PT_LOAD memory sizes total 5,511,452 bytes
(about 5.26 MiB), of which 5,250,836 bytes are zero-fill (principally the
5 MiB bounded arena). That is static segment accounting, not RSS, total
working set or available CIC memory. Stack, shared libraries, OS, decoder
runtime overhead and real graphics surfaces remain unmeasured.

## Next acceptance gates

- R02M: evaluate bounded memory/throughput variants on synthetic streams,
  and scope a matching, licensed GF client header/ABI source. Keep real
  layer operations disabled until ownership and restoration are verified.
- Confirm actual installed unit identity/ZUSB and matching loader/libc ABI.
- Establish a lawful isolated spare target runtime; run the smoke tests
  before any benchmark or GF exercise. Reference symbol success does not
  establish calling conventions, semantics, clock functionality, loader
  behavior, process permissions, available memory or actual FPS.

This milestone removes a static dynamic-symbol blocker for the reference
firmware only, not the target-runtime or CarPlay feasibility gates.
