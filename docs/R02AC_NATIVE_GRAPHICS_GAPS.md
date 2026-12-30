# R02AC — exact-reference native graphics gap audit

2026-12-30. Actual private reference binaries were inspected again, **not executed**. No new simulation, QNX native build, vehicle communication, device access, graphics calls or firmware change was performed. This report is a static continuation of R02AB and the R02Z test-only review, not a completion of the physical graphics gate.

## 1. Recovered reference and linker barrier

Private reference archive restored from the owner's saved research files. Both extracted files matched the existing R02R/R02AB SHA-256 pins exactly.

| Local reference | File bytes | SHA-256 |
| --- | ---: | --- |
| libgf.so.1 | 103677 | `6434e3742f3fbe524a7a70c0dff40de8f57b8b8ae268b9ed7d97224e190c7f5b` |
| libc.so.2 | 421888 | `3efad924ac6b537a17eb3437aac494a3275bdd05c226e8a12ee7538aa573170e` |

Using the existing ELF parser, independent GNU readelf 2.44, and the direct-dependency comparison from the reviewed main commit `5a6931211f30097e34c9b30eb56869fac6b0315c`:

- GF is ELF32 little-endian SH4 (e_flags 0x9), SONAME libgf.so.1, sole DT_NEEDED libc.so.2. Its 45 direct symbol requirements all uniquely matched the exact reference libc again.
- 291 distinct dynamic exports are hash-reachable: 272 functions, 15 objects, four NOTYPE; no ambiguous definitions in that inventory.
- The runtime image has three section headers (NULL, QNX_info and the section-name table). There are **no** normal .dynamic, .dynsym or .dynstr section headers, although the PT_DYNAMIC segment retains the dynamic symbol/hash/string tables. Readelf reports the missing .dynamic section. This independently corroborates the unusual linker-input metadata described in R02R.
- R02R historically demonstrated failure of the direct native SDK link, and successful build-only stand-in links with 0x8 rather than strict 0x9. Neither result proves runtime loading. R02Z's 12 strict 0x9 native links were libc-only; they do not resolve the GF link path.
- The current small private archive contains only GF and libc plus the manifest; no FFB library or QNX compiler was available for a new FFB/development-library comparison in this session. Earlier R02N/O FFB conclusions remain historical evidence.

Do not reconstruct/patch the installed library, change the ELF flags, use the aborting stand-in as a runtime provider, or replace the SDK or installed FPGA driver. A matching development link provider and exact ABI remain the real blockers.

See [R02R](R02R_PROGRESS.md), [R02O](R02O_PROGRESS.md), [R02Z](R02Z_PROGRESS.md) and [R02AB](R02AB_PROGRESS.md).

## 2. Reconcile earlier private probes with the actual reference

For each function named in the prior exact-MID isolated reports, independently derived its extent from the PT_DYNAMIC symbol table and SysV hash lookup, required a unique defined function and verified the full nonempty extent lay in a file-backed executable PT_LOAD segment. Recomputed SHA-256 over the extent and compared the recorded digest.

| Previous MID evidence | Matching function digests | Historical synthetic cases represented |
| --- | ---: | ---: |
| [R02R leaf](../evidence/r02r_mid_leaf_probe.json) | 1/1 | 4 |
| [R02T wrappers](../evidence/r02t_mid_wrapper_probe.json) | 4/4 | 8 |
| [R02U transactions](../evidence/r02u_mid_gf_transactions.json) | 6/6 | 70 |
| [R02V layer](../evidence/r02v_mid_layer_contract.json) | 2/2 | 25 |
| [R02W memory](../evidence/r02w_mid_memory_contract.json) | 11/11 | 77 |
| [R02X sync](../evidence/r02x_mid_sync_contract.json) | 5/5 | 31 |
| Total | 29/29 | 215 |

The 29 comparisons cover **25 distinct functions** because several milestones overlap. The 215 cases are prior synthetic observations whose function identities were confirmed, **not** 215 newly rerun cases. No QEMU or native runtime was executed in this audit.

## 3. Newly screened entry points

The following 13 functions are unique hash-reachable functions in the exact MID GF library with nonempty file-backed executable extents. They do not have a function-level isolated execution report in the six earlier MID evidence files checked above. They are a research priority list, not a list of required client imports or verified prototypes.

| Candidate | Extent (bytes) | Function SHA-256 |
| --- | ---: | --- |
| gf_dev_attach | 1084 | `0a6d86dd0f9277c139a08af502a57aa7c654d87dddd59fce709c9c9fe6fc7a8e` |
| gf_dev_detach | 468 | `ae9c1142f7b805a09f7c49318f5e621be346b83dfd42c12d8fe0f38f37d2d545` |
| gf_display_attach | 340 | `23cee67ba32d915f7e64b22207b74ab720eddc6109f15ce2874224aa177b865c` |
| gf_display_detach | 168 | `53404b86407a0567af56d36b2054dec1fafd2896445afceb3bb41c967c2467a2` |
| gf_display_query | 52 | `f7a7cb2244f9613b0199624223df474e7d661b3e58468fb56ac7759d6be1cc72` |
| gf_display_query_mode | 360 | `0978a79d6a89667a057741f6acc55b4e010b099645e5e92da2d518d33c51c3b7` |
| gf_layer_query | 96 | `fa10a7ea11e2efeab88f3e97f4801b29046d66355720e5186c4436dcc00c2182` |
| gf_display_get_layer_order | 96 | `175d1b0752d520a969d43622d9bc94f4425990806197dca8b8c1db16887c1ac0` |
| gf_display_snapshot | 140 | `ae3f8ef7ab9f59b0d2c66fec61ffc7da9cf1a4afb04b0e7e62bc2643eab70923` |
| gf_read_pixels | 68 | `d5edeccbf85f33a4d810a956009fdacf1bfa12132f33dc880002a4ff92c66682` |
| gf_draw_begin | 300 | `1be3ea3f1d94daf28ab59d6795c3973119d67b2366f9f567ee70c5e9b9e7455e` |
| gf_draw_end | 80 | `33e99197896a31ed4b1a36a6262c44dd785c4a30b613bc158ef7a0175a43b275` |
| gf_draw_blit2 | 1300 | `f371a078d0f5a4a51e2acf7746992d753fcac3d2d4c83dad6ba7d65e3eaef23e` |

A limited static scan used the relative call pattern and exact PLT relocation/tag checks described by the existing R02U probe to associate candidate call sites with exported names. No disassembler control-flow or runtime callee execution was performed; indirect calls, additional instruction forms and private targets are not covered. Two pattern targets (one in each device attach/detach extent) were unresolved. Only selected matches are reported below, not exhaustive effects or proven paths.

| Group | Resolved static call-pattern examples | Consequence for the next gate |
| --- | --- | --- |
| Device attach/detach | open, shm_open, mmap, iod_query, mutex operations, iod_unregister, munmap | Do not treat acquiring or releasing a handle as a passive read. Review service/resource lifetime as a separate prerequisite. |
| Display attach and query | calloc, _gf_display_query, mutex operations; gf_display_query also references _gf_display_query | Query results need an independently verified struct layout and exact native signature, not the newer SDK layout by assumption. |
| Layer capabilities/order | iod_layer_query, iod_display_get_layer_order | Potential capability/state evidence only; ownership, queue state, and ordering proof remain separate. |
| Snapshot and memory read | iod_msg in snapshot; memcpy in gf_read_pixels | Neither establishes actual scanout, ownership, independence or non-mutation. |
| Draw begin/end and blit2 | mutex calls; context update, error paths, allocation and color translation in blit2 | More complete drawing and failure-contract review remains required if this path is chosen. |

### Important negative finding: snapshot is not an established independent observer

The archived public QNX 6.4.0 [snapshot documentation](https://www.qnx.com/developers/docs/6.4.0/gf/dev_guide/api/gf_display_snapshot.html) describes a destination-surface write and identifies support as limited to Fujitsu Carmine hardware; it also warns about locking/deadlock restrictions. Our R02M/U reference evidence identifies a devg-fpga graphics path. Export presence and the iod_msg call pattern do not establish that this reference driver implements the snapshot request. The newer documentation is not proof of the older MID ABI or of actual absence of support. Keep this candidate **unverified / unsuitable as a presumed non-mutating independent observer**. An external observation could corroborate scanout but cannot alone verify the eight R02AA proof domains.

Archived QNX 6.4.1 [device attachment](https://qnx.com/developers/docs/6.4.1/gf/dev_guide/api/gf_dev_attach.html), [display attachment](https://qnx.com/developers/docs/6.4.1/gf/dev_guide/api/gf_display_attach.html), [display query](https://qnx.com/developers/docs/6.4.1/gf/dev_guide/api/gf_display_query.html) and [layer query](https://qnx.com/developers/docs/6.4.1/gf/dev_guide/api/gf_layer_query.html) describe the API concepts. They are leads for comparison, not replacement headers for QNX 6.3.2.

## 4. Decision: prioritize real blockers, not another RAM mock

1. Recover an authorized original QNX 6.3.x GF development header and matching development-link library for SHLE (plus version/manifest evidence), if available. The previously requested Advanced Graphics TDK 2.0.0 and Core Patch 331 remain valuable. A standalone original matching header and library may suffice for the first ABI/link comparison; neither package is needed for read-only vehicle identification.
2. Focus private, offline ABI analysis on device/display attachment and cleanup, exact display/layer query structure sizes and error contracts. Verify any proposed observer against the reference and the R02AA eight-domain requirements. Treat all new function fingerprints above as identity metadata, not permission to call them. Do not implement a live observer or renderer from inferred declarations.
3. A genuine native client must use a reviewed development link provider, strict emitted SH4 0x9, exact dependencies and audited calling conventions. A static import match is necessary but not sufficient. An actual native RAM-only startup remains a separate bench gate.
4. When the cable arrives, the owner's next input is **read-only ZUSB and ECU variant**. The vehicle path ends at identification. A separate qualified review of a spare unit, its installed fingerprints, baseline and recovery is required before any execution or acquisition experiment, as specified in R02AB.

This is new actual-reference static evidence, not a target frame or CarPlay result. No private bytes, addresses, headers, SDK credentials, proprietary executable artifacts, owner identifiers or install procedures are included.
