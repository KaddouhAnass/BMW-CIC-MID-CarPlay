# R02Q — graphics header comparison and SH4 leaf-function probe

Date: 2026-12-26. Partial offline milestone following [R02P](R02P_PROGRESS.md).

## Candidate headers

The new owner-supplied archive contains six headers. ZIP integrity checks passed.
None of the headers includes a verifiable SDK version or original vendor
provenance. All six passed an isolated 32-bit host syntax check (C++ for
`gf_3.h`, C for the others). This does not establish target ABI equivalence.

| Source | Selected reference exports declared | Result |
|---|---:|---|
| Earlier Audi reconstructed gf.h | 4/12 | Useful baseline for structure layout and pointer return |
| New gf.h | 8/12 | Surface layout differs from the reference behavior |
| New gf_2.h | 7/12 | Surface layout agrees with the earlier candidate, but contains an incorrect return declaration |
| New gf_3.h | 3/12 | C++ declarations; additional drawing API evidence |
| New gf_4.h | 4/12 | Additional drawing and surface API evidence |
| New gf_priv.h and qnx.h | 0/12 | Internal declarations and supporting types; not established as SDK replacements |

Together the new public-facing declarations cover 10 of the 12 selected
reference exports. The two missing names are `gf_display_wait_vsync` and
`gf_layer_query_state`. This is declaration coverage, not a complete list
of required imports or verified signatures.

The following offsets are measured with GCC 14.2.0 on a 32-bit host.

| Field | Earlier Audi | New gf_2.h | New gf.h |
|---|---:|---:|---:|
| sizeof(surface info) | 68 | 68 | 48 |
| stride | 16 | 16 | 16 |
| virtual address | 20 | 20 | 32 |
| physical address | 24 | 24 | 24 |
| flags | 40 | 40 | 44 |

The palette's two words start at byte 32 in the earlier Audi header and
new gf_2.h. The new gf.h moves them to byte 36. Under the host's alternate
8-byte alignment setting, gf_2.h's total size becomes 72 and the earlier
Audi header's structure assertions fail. Target compiler checks remain
necessary.

## Independent SH4 probe

The privately held HIGH sample's exact SHA-256 matches the HIGH sample in
[evidence/firmware_comparison.json](../evidence/firmware_comparison.json).
That previous byte comparison found equal file sizes (103,677 bytes) and
only two differing bytes in ELF program-header physical load addresses
between the reference MID and HIGH libraries. We used the HIGH sample
because its unpacked copy was available for this probe.

A new original [probe script](../tools/probe_gf_surface_info.py) accepts
only these explicitly fingerprinted input libraries. It copies the
isolated position-independent leaf function into a temporary SH4 ELF with
a small Linux system-call shim and synthetic surface data. It runs under
QEMU SH4 user emulation and checks output values, return register and
canaries. In addition, a separate local subset instruction interpreter
corroborated the observed write extent.

Reproduce using separately obtained local reference files:

```sh
python3 tools/probe_gf_surface_info.py /private/libgf.so.1 --qemu qemu-sh4
```

All four cases passed with QEMU 7.2.22, covering two synthetic formats and
two flag values. The function returned the output pointer, placed the
virtual address at byte 20, physical address at byte 24, palette words at
bytes 32 and 36, and flags at byte 40. Bytes 44–63 stayed untouched.
The isolated instruction interpreter also observed output writes covering
bytes 0–43 for these cases.

The 32-bit host offsets and this SH4 function behavior agree for the
earlier Audi header and new gf_2.h. The latter's declaration of
`gf_surface_get_info` as returning int is incompatible with the demonstrated
pointer-return contract. The new gf.h has an appropriate return type but
incompatible offsets for the virtual address and flags. Do not adopt
either new header wholesale.

QNX 6.4 documentation corroborates the pointer-return API and describes
the surface creation, drawing and synchronization calls. Its surface
structure differs from the observed reference implementation in member
order; it must not be substituted mechanically for the older ABI.

- [Surface information](https://www.qnx.com/developers/docs/6.4.0/gf/dev_guide/api/gf_surface_get_info.html)
- [Surface creation](https://www.qnx.com/developers/docs/6.4.0/gf/dev_guide/api/gf_surface_create.html)
- [Blit operation](https://www.qnx.com/developers/docs/6.4.0/gf/dev_guide/api/gf_draw_blit2.html)
- [Draw completion](https://www.qnx.com/developers/docs/6.4.0/gf/dev_guide/api/gf_draw_finish.html)
- [Vertical synchronization](https://www.qnx.com/developers/docs/6.4.0/gf/dev_guide/api/gf_display_wait_vsync.html)

The test demonstrates an isolated function on a synthetic address space.
It does not validate the full 68-byte structure size, actual driver calls,
QNX runtime linking, hardware acceleration, graphics ownership, or physical
vehicle compatibility. No new native QNX client was built in this session.

## Next actions

Keep the earlier Audi surface layout and pointer return as the leading
candidate. Select additional declarations individually and validate the
remaining types, flags and functions before using them. Surface creation,
blitting and draw completion have additional candidate declarations and
corroborating documentation. Vertical sync is documented separately.
Layer state layout still needs independent verification if required by the
client. No additional third-party archive is necessary for the next offline
checks. Authorized original GF development files remain valuable as a
comparison source.

The QNX cross-compilation environment used in R02O is not present in the
current temporary workspace and must be recovered or recreated for the next
native client build. The intended vehicle ZUSB, phone transport and display
operation remain open.

No third-party headers, firmware bytes, SDK files, or generated executables
are included in this repository update.
