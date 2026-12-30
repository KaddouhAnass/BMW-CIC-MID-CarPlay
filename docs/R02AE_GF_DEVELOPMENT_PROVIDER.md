# R02AE — development-link provider triage and debug-type comparison

2026-12-30. Read-only research on the already supplied private archives and official QNX release documentation. Follows [R02AD](R02AD_DISPLAY_QUERY_CONTRACT.md). No SDK installation, native compiler/linker execution, runtime library replacement, vehicle connection, native code execution or graphics operation occurred.

## 1. Archive recheck: no verified 6.3.x development-link library

The privately saved archive `CIC_MID_QNX632_Archive_20261224_2053.zip` (134 members) and `qnx_extract.zip` (163 members) were inspected by normalized member names; the Windows-style separators in the larger archive were handled explicitly. The inspected library entries were extracted locally and their SHA-256, ELF metadata and section tables verified. The smaller archive is an extraction/inspection collection, not a GF SDK.

| Candidate | Observed type/metadata | Decision |
| --- | --- | --- |
| Exact MID `libgf.so.1` | SH4 0x9, libc.so.2, 3 section headers, missing named dynamic linker sections | Reference for auditing. R02R's direct development link failed historically. |
| Same-revision HIGH `libgf.so.1` | SH4 0x9, libc.so.2, 3 section headers, same missing sections | Does not solve the development-link problem. |
| Archive-labeled QNX 6.5 SHLE `libgf.so.1-201007091524.sym` | SH4 0x9, SONAME libgf.so.1, **libc.so.3**, 36 section headers, real .text/.dynamic/.dynsym/.dynstr plus DWARF information | Excellent comparison source, not a compatible MID 6.3.x development provider. |
| Archive-labeled QNX 6.5 SHLE `libffb.so.2-201007091524.sym` | SH4 0x9, libc.so.3, 35 section headers and debug sections | Reference comparison only; do not substitute for MID FFB. |

Recovered HIGH GF digest: `d963af0f80995cded6a050275b9df06bd1e0f77c56f26bbe177bf7b37a10294a` (matches the previously characterized HIGH sample).
Newer debug GF digest: `1f484f122198713319d9507ca0c05a673727a5444f2115a5f1c4bf5c922cddf0`.
Newer debug FFB digest: `a5c0c92bf6168010ce059596c5603c3c54e613d5150b91f2c6f1072e09ab369d`.
The newer files are described by the archive as QNX 6.5 comparison data; independent original vendor distribution provenance was not established in this session.

The existing section-independent ELF parser found 291 unique hash-reachable exports in exact MID GF and 256 in the newer GF. 231 are common with matching symbol kinds and object sizes; 60 are MID-only and 25 newer-only. Ten selected device/display/layer/context-related API names (including gf_dev_attach, gf_dev_detach, gf_display_attach, gf_display_query, gf_layer_query, gf_layer_query_state, gf_surface_get_info, gf_surface_create, gf_draw_blit2 and gf_draw_finish) are among the matches. Name/kind/size matching does not establish function ABI or approve substitution. The different libc dependency is itself a concrete incompatibility with the desired 6.3.x link/runtime contract.

No matching genuine 6.3.x GF development library or official GF header was found in these two inspected archives. This is not a claim about every possible owner backup.

## 2. New evidence from the actual debug information

Using GNU readelf 2.44 to parse the newer GF's DWARF information, each named typedef was resolved to its structure DIE, then compared by byte size and member-location metadata across compilation units. The results below are derived numeric metadata only, not a reproduction of proprietary declarations.

| Type | Newer debug sizeof | Consistent typedef occurrences | Comparison with exact MID evidence |
| --- | ---: | ---: | --- |
| gf_dev_info_t | 36 | 19 | New MID static check: optional device-attach information copy has 36-byte length. |
| gf_display_info_t | 44 | 19 | R02AD: 44-byte clear and optional copy; 20 explicit field bytes. |
| gf_layer_info_t | 108 | 2 | R02AD: 84 contiguous explicit output bytes; newer reserved member begins at byte 84. The remaining 24 bytes are a newer-layout observation, not proven MID storage. |
| gf_surface_info_t | 68 | 1 | R02Q/R: first 44 bytes written, including offsets 16, 20, 24, 32, 36, 40; newer debug metadata also places the reserved member at byte 44. This corroborates the candidate without proving complete old sizeof. |
| gf_layer_state_t | 144 | 1 | Do not equate newer sizeof with the old 124-byte service reply. No complete old structure match is claimed. |

Across all repeated typedef definitions, the sizes and member-offset patterns were identical within the supplied newer file. The exact MID device-attach function was additionally fingerprint-checked using the existing R02AD inspection helper and its 36-byte immediate size operand and memcpy PLT relocation independently checked. Static inspection identified that copy on the optional output path; there was no live device attach.

This is significant independent corroboration of the 36/44-byte device/display information extents, and a strong comparison lead for layer/surface layout and reserved storage. The 108- and 68-byte full sizes remain newer-file evidence rather than verified old SDK declarations; calling conventions, field meanings, service replies, physical behavior and ownership remain unresolved.

## 3. Better documented acquisition lead: Patch 841

The official [QNX Patch 841 release notes](https://www.qnx.com/developers/articles/rel_2710_1.html) explicitly list the SHLE GF libraries; the [product page](https://www.qnx.com/download/feature.html?programid=17308) identifies the exact commercial archive:

- `patch-630SP2-0841-Image-AGTDK.tar` (December 2007; 29,829,120 bytes / 28.45 MiB as listed).
- Published MD5 identifier: `9af3f98ee65a2d7607b43aea92a92fe1`. This is historical identification metadata, not a modern authenticity guarantee.
- The vendor lists QNX Neutrino 6.3.0 SP2, SP3 and 6.3.2 compatibility in its release/installation notes.
- Highest-priority SHLE file for the next private static comparison: `$QNX_TARGET/shle/usr/lib/libgf.so.1`. Also preserve the companion `libgf.so` (symlink or development file as actually supplied) and package manifest/provenance. The same published list includes GF static-library variants.

This is a more targeted lead for the genuine GF link-provider problem than Patch 331 alone. The 2006 [Patch 331 release notes](https://www.qnx.com/developers/articles/rel_1952_1.html) list replacements for FFB, drivers and graphics headers, not SHLE libgf.so.1 or gf/gf.h in the enumerated files. Patch 331 remains relevant to the graphics-stack reproduction question. The [Advanced Graphics TDK 2.0.0 Linux host product](https://www.qnx.com/download/feature.html?programid=14393) remains relevant for the corresponding authorized GF headers and development package. The Patch 841 file list does not establish the presence of the GF client headers.

Prioritize finding the original development GF file with valid authorization; never assume that a newer provider has the same old layout or that an update package grants license rights. The commercial patch is not downloaded or installed by this work. If the owner can obtain it from QNX or another authorized holder, validate provenance privately and compare its actual ELF before any isolated SDK install or compile-only link. No use of the patch on the vehicle or replacement of its installed libraries.

## 4. Next decision gate

For the native-link investigation, pause speculative client construction until an authorized 6.3.x SHLE GF development provider is available (prefer the published Patch 841 artifact), plus verified matching GF declarations. Check its actual SH4/SONAME/dependency/section metadata and exact reference imports; then use the licensed isolated QNX environment for a new compile-only experiment. The old R02R stand-in remains research-only and the QNX 6.5 debug file is not a substitute.

No new archive is required merely for the owner's read-only ZUSB/ECU identification. The intended MID version, independent spare bench setup/recovery, real GF service, native loading and first-frame hand-back remain open as specified in R02AB. The current work is a static source/provenance and ABI comparison, not a successful native link or runtime test.

No archive, proprietary debug image, vendor header, executable, firmware, serial or credential is distributed in this update.
