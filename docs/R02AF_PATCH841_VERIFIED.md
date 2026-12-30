# R02AF — QNX Patch 841 verified; genuine SHLE GF development provider recovered

2026-12-30. The owner supplied the exact archive identified in [R02AE](R02AE_GF_DEVELOPMENT_PROVIDER.md). Read-only archive and ELF/STABS inspection only. No patch installation, compiler execution, native link, graphics calls or vehicle communication occurred.

## 1. Archive identity and inventory

| Verification | Observed |
| --- | --- |
| File name | patch-630SP2-0841-Image-AGTDK.tar |
| File size | 29,829,120 bytes |
| MD5 | 9af3f98ee65a2d7607b43aea92a92fe1 |
| POSIX cksum | 2264608338 |
| Local SHA-256 | 539dbda1b441425eddbf05c14d42363262701741b662b10bf17769c957ac9d9c |
| TAR entries | 104 |
| Patch number/baseline | 0841 / 630SP2 |
| Build number (version metadata) | 20073461030 |

Size, MD5 and cksum exactly agree with the [official QNX listing](https://www.qnx.com/download/feature.html?programid=17308). This is a strong identification match against the published historical metadata, not proof of entitlement, a security review or permission to install.

The following files were read individually as regular TAR members in a private workspace. No patch scripts were run, and no archive symlink was followed or installed.

| SHLE GF archive member basename | Bytes | SHA-256 |
| --- | ---: | --- |
| libgf.so.1 | 102436 | `fd2b425ab1f63734c0fe0dd2c9805c622b57753fd917b60d6c36c1f3e0e02f3e` |
| libgf.a | 131934 | `a4870164826125adde2a4600387e1f61dc4c6ea59ec35e715f16a7204db31f2e` |
| libgfS.a | 144822 | `c74ae30c5d7b2748f82bf3c8295a30ced72c0b64b0b35e03c374ee8bbc93550e` |
| libgf_g.a | 3176760 | `c53962a06cee0e29e593e1195259a88ec3e1ebd89b0cc80347fb325bed0d69a7` |
| libgf_gS.a | 3191844 | `87dfe4bc90d968c4c6d8d037a970ec39dba01344e9f6da2f7176a741f292a235` |

The archive also lists libgf.so as a symlink to libgf.so.1 and contains the original version and shiplist. There are no GF client header entries under usr/include and no libffb replacement in this patch, consistent with the published [841 release list](https://www.qnx.com/developers/articles/rel_2710_1.html). The TDK base and Patch 331 remain useful for those other files, but **the missing genuine GF development-library input has now been recovered**.

## 2. Actual provider comparison

GNU readelf 2.44 and the existing section-independent parser both identified a shared ELF32 little-endian SuperH SH4 (0x9) library, SONAME libgf.so.1 and sole DT_NEEDED libc.so.2. Crucially, the 841 library has 23 section headers, including named .dynsym, .dynstr, .dynamic and executable .text. The historical exact MID runtime library has only three section headers and failed the R02R direct linker experiment. The original 841 library is thus a concrete development-link candidate, not an aborting link-only stand-in. No new native link has yet been attempted.

| Export comparison | Count |
| --- | ---: |
| Exact MID reference hash-reachable exports | 291 |
| Patch 841 hash-reachable exports | 296 |
| Common names with matching symbol-kind/object size | 288 |
| MID-only names | 3 |
| 841-only names | 8 |
| Kind/object-size mismatches among common names | 0 |
| Selected 24 public graphics API names matching | 24/24 |
| Patch 841 direct requirements uniquely matched to exact MID libc | 45/45 |

The three MID-only names are `_gf_global_refcnt`, `_gf_global_shmem`, and `gf_context_disable_dst_alpha`. The eight 841-only names are in the added gfi input API. These library differences are real; do not substitute the patch library into the head unit, or import patch-only functions in a proposed MID client. The 45 matches use the exact pinned MID libc; they do not prove runtime loader binding or calling conventions.

The 24-name sample is device/display attachment and query, layer query/state/attachment and update, surface creation/info/free, context lifetime and binding, draw begin/blit/finish/end and display vsync. It is a static comparison set, not a completed backend or required-import manifest.

## 3. Original 6.3.x compiler debug metadata

Both supplied debug static archives libgf_g.a and libgf_gS.a contain 36 SH ELF32 relocatable object members each. Their .stab and .stabstr metadata (not DWARF) contain original typed structure information. Each of the five named typedef structure-size records was found in 32 distinct members in each archive. The same size was recorded in all 64 occurrences per type across the two build variants.

| Type | Patch 841 debug sizeof | Occurrences | Relation to earlier static reference observations |
| --- | ---: | ---: | --- |
| gf_dev_info_t | 36 | 64 | Matches R02AE's observed 36-byte MID copy. |
| gf_display_info_t | 44 | 64 | Matches R02AD's 44-byte initialization/copy extent. |
| gf_layer_info_t | 108 | 64 | R02AD's MID 84-byte success-field output corresponds to the prefix; the 841 metadata includes reserved storage beginning at 84, 24 bytes. |
| gf_surface_info_t | 68 | 64 | R02R's narrow conservative 68-byte storage and 44-byte observed field extent are corroborated. |
| gf_layer_state_t | 144 | 64 | Do not conflate full client type size with the separate 124-byte old service reply. |

The selected display metadata also identifies the 24-byte reserved tail from offset 20. The selected surface metadata identifies the 24-byte reserved tail from offset 44. The surface-info routine's debug function and parameter records corroborate the pointer return and two-parameter calling shape from R02Q/R; the return references the same surface-info typedef as its output argument. The device/display/layer query records establish original parameter-count/type evidence for subsequent private declaration review.

The size records are unambiguous for the inspected 841 compilation units. Some nested type/member encodings differ between compilation units, particularly the device info representation; a complete type graph and all field/prototype meanings have not been verified. No vendor header is reconstructed or redistributed. Patch 841's type sizes are strong evidence for a contemporary QNX 6.3.x provider, **not** proof of complete exact-installed MID struct layouts, format support, state semantics or hardware ownership.

## 4. What this resolves and what it does not

- The exact previously missing development-link library **is available**. The full official GF client header is still absent from this archive, but original compiler debug records now provide a credible comparison source for the narrow ABI research contract.
- Next, with separate confirmation of entitlement/authorization to use the commercial graphics patch, recover the licensed offline SDK environment. Compile the existing narrow R02R GF link probe against the genuine private 841 library in a separate build directory rather than the stand-in. Do not install the patch onto a vehicle, copy any SDK runtime onto it, run a native output, or relabel its ELF subtype. Review the emitted link, strict 0x9 flags, direct dependencies and full import set against the exact MID providers.
- Patch 331 and TDK headers are not prerequisites merely for the existing narrow compile/link experiment, if the specific declarations are independently reviewed using the recovered debug evidence. They remain valuable for a full official ABI and graphics-stack reproduction.
- The owner's read-only ZUSB and ECU variant, separate spare-bench identity, exactly matching installed fingerprints, recovery and real observer gates remain open. No native startup, actual first frame, CarPlay, or physical hardware result follows from this audit.

Public reproducibility: use only lawfully available local inputs, GNU readelf to check section metadata, the repository's `tools/audit_qnx_shared.py` for direct/static export comparisons, and section-bounded STABS inspection of the two private archives for the size records. Do not distribute the archive or any extracted member. This report contains only derived numerical metadata, public product information and file digests.

No commercial patch, proprietary headers or binaries, license information, credentials, or user identifiers are uploaded.
