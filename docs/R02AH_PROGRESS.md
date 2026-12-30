# R02AH — normalized FPSCR helper comparison

2026-12-30. Read-only static inspection, no vehicle access or target execution.
R02AG's genuine native SH4 links are unchanged. This investigation does **not**
waive their strict duplicate-provider audit or establish deployment readiness.

## Private comparison

The exact R02AF/R02AG three library inputs were recovered from the owner's
private archives and matched their pinned SHA-256 values. The small reference
archive sufficed; no QNX reinstall was needed. No licensed binary was sent to
GitHub Actions or the public repo.

The three 48-byte `__set_fpscr` definitions have different full digests but
identical first 40 instruction bytes. Only the two trailing address literals
differ. The decoded PC-relative addressing resolves to each DSO's own
DT_PLTGOT base plus a slot offset. Each slot has exactly one R_SH_GLOB_DAT
(163) relocation with zero addend to an 8-byte global default-visible object
called `__fpscr_values`. All three definitions have the same initial data
digest and are in writable file-backed segments. No overlapping dynamic
relocation was observed in any helper body or data object.

| Check | Result |
| --- | --- |
| Pinned private providers | 3/3 |
| Identical instruction region | 40/40 bytes across three providers |
| Address literals normalize to each provider's GOT | 3/3 |
| Matching GLOB_DAT relocation and object layout | 3/3 |
| Matching initial object data | 3/3 |
| Actual startup symbol/provider selection | Not tested |
| Strict R02AG graphics gate | Still blocked, unchanged |

The results make a layout/build-address difference a strong explanation for
the different full function hashes. They do **not** prove that the loader
binds both libraries to the same mutable object, that all startup effects are
identical, or that the installed vehicle uses these fingerprints.

## Runtime boundary

The original [QNX 6.3.2 architecture documentation](https://www.qnx.com/developers/docs/6.3.2/neutrino/sys_arch/dll.html)
describes how runtime symbol selection depends on library search scope and
ordering. The [6.3.2 dlopen reference](https://www.qnx.com/developers/docs/6.3.2/neutrino/lib_ref/d/dlopen.html)
describes startup-global and dynamically loaded objects; its dlopen rules
alone do not prove the exact startup relocation resolution on CIC MID.

Next gate: gather evidence of real loader selection and object binding on an
isolated, authorized reference environment, before progressing from static
graphics checks to genuine rendering. Do not run the client in a vehicle,
force a symbol choice, or modify loader/firmware.

## Reproduction

```sh
python3 tools/audit_fpscr_layout.py \
  /private/mid/libgf.so.1 /private/mid/ref-libc.so.2 \
  /private/patch841/libgf.so.1
```

See [observed evidence](../evidence/r02ah_fpscr_layout.json). The script is
pinned to the three exact private binary hashes, emits only structural data
and digests, and is separate from the strict R02AG audit. The GitHub workflow
runs synthetic regression tests only. No target DLL, SDK, firmware, keys,
vehicle communication, flashing, or licensing change is involved.
