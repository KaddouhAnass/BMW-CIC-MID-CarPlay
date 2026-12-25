# R02P — graphics header candidates and reference inventory

Date: 2026-12-25. Partial offline research milestone following [R02O](R02O_PROGRESS.md).
No target run, graphics attachment, firmware change or phone connection occurred.

## New reference material

The owner supplied several additional archives while seeking authorization
for the legacy QNX graphics development packages.

| Source | Finding | Limitation |
|---|---|---|
| Audi MMI tools, `sdk/include/gf/` | A minimal reconstructed `gf.h` and companion `gf3d.h` | Third-party reconstruction; the header describes 6.3.2 structure evidence and some declarations derived from 6.4.1 documentation. Its ABI has not been verified on CIC MID. |
| CIC HIGH project | GF declarations and example client code | Targets CIC HIGH; sample declarations require independent validation before any use on MID. |
| CIC HIGH emulator research | GF API prototype notes, reference runtime libraries and layer-manager material | Inferred signatures and HIGH-specific assumptions cannot establish the MID ABI or graphics ownership. |
| Additional 9283426A filesystem extraction | Layer-manager client library | HIGH reference material only. |
| Owner-supplied SP-Daten V75 E89 subset | Reassembled split archive, inventory and matching MID reference | Does not establish the installed ZUSB, nor provide official graphics development headers. |

The reassembled E89 subset inventory contains 243 files and 15 directory
entries, totaling 2,457,444,181 uncompressed file bytes. It includes
151 programming/data record files (47 .0pa, 13 .0da and 91 .0ba),
seven .0pb files, and other diagnostic and metadata files. The private
MID reference `data/CM63F1/9283251A.0pb` is 122,113,099 bytes and
matches the earlier reference SHA-256:

```
3841339655f1f5339715effa6fae8cf8f0dd1d0e3a3865ad853bddd74ce15c3a
```

This is reference provenance. No diagnostic access to the intended car
has occurred.

## Header candidate preflight

The Audi archive passed ZIP CRC checks. The examined `gf.h` is 5,982
bytes, SHA-256:

```
1dddd342ba06e0e58efe1d6f8709cea91ae01865842a855aae1d45bddbd9eea3
```

An unmodified private copy compiled with Debian GCC 14.2.0:

```sh
gcc -m32 -ffreestanding -c -x c -std=c11 /private/gf.h -o /private/gf.o
file /private/gf.o
```

Result: ELF32 little-endian Intel i386 relocatable object; all ten
embedded static structure-size/member-offset assertions passed.
This is a 32-bit host layout test, not a QNX or SH4 build or an ABI
comparison with the MID library. The older QNX compiler's support for
the C11 assertions and target-specific alignment still need checks.

The header declares 14 functions. Four of the twelve selected MID GF
exports in [R02L evidence](../evidence/r02l_reference_abi.json) have
declarations in that header: `gf_dev_attach`, `gf_layer_query`,
`gf_surface_get_info` and `gf_layer_detach`.

Eight selected exports lack declarations in this minimal header:

- `gf_display_query`
- `gf_layer_choose_format`
- `gf_surface_create`
- `gf_draw_blit2`
- `gf_draw_finish`
- `gf_display_wait_vsync`
- `gf_layer_update`
- `gf_layer_query_state`

These are coverage observations, not a final list of required imports.
Signatures, layouts, enum values and semantics remain to be checked.
The existence of corresponding symbol names alone is insufficient.

## Next actions

1. Validate the candidate declarations and structure layouts using the
   licensed SH4 toolchain and independent version-specific ABI evidence.
   Resolve the missing declarations needed for a minimal offline client.
2. Investigate whether the reference MID `libgf.so.1` can serve as the
   private link provider. Check the resulting ELF and import contracts
   before any execution; a successful link is not a runtime guarantee.
3. Prefer properly authorized original GF headers (the `usr/include/gf/`
   directory) and SH4 little-endian GF development library if available.
   The full Advanced Graphics TDK 2.0.0 and Core Patch 331 remain useful
   sources for comparison. Their absence does not prevent the remaining
   offline header/ABI investigation. The reference firmware already
   supplies an FFB runtime with the function missing from the base SDK;
   see [R02N](R02N_PROGRESS.md) and [R02O](R02O_PROGRESS.md).
4. Leave the intended unit's ZUSB, runtime behavior, display ownership,
   camera hand-back, actual frame rate, phone transport and installation
   as unverified gates. Defer vehicle connection during offline work.

No third-party headers, binaries, SDK packages, firmware, diagnostic
datasets or credentials are redistributed in this checkpoint. Existing
code and tests are unchanged.
