# R02R — native graphics link-contract milestone

Date: 2026-12-26. Offline analysis only. The reference MID library is
not yet established as the user's installed head-unit firmware.

## Recovered environment and reference

The licensed QNX Momentics 6.3.0 SP3 was reinstalled using the original
installer in a network-disconnected Debian 3.1 i386 virtual machine.
The original Core OS 6.3.2A installer then completed normally.
qconfig lists Core OS version 6.3.2; online activation is not verified.
The original licensed SDK, Java runtime, and reference firmware remain
private. No licensing mechanism was modified.

The owner-provided V75 E89 archive contains the exact previously studied
9283251A.0pb reference (SHA-256
3841339655f1f5339715effa6fae8cf8f0dd1d0e3a3865ad853bddd74ce15c3a).
The licensed dumpifs utility decompressed its boot IFS. The listed
file extents for libgf.so.1 and libc.so.2 were extracted independently
and their SHA-256 values exactly match the R02L reference evidence.

R02Q's isolated SH4 leaf-function test was rerun directly against the
recovered **MID** library, rather than the known-equivalent HIGH code.
All four cases passed: pointer return, fields, and bytes 44–63 canaries.
See [MID leaf evidence](../evidence/r02r_mid_leaf_probe.json).
This is isolated function behavior with synthetic memory, not QNX runtime.

## Compile-time structure evidence

The native GCC 3.3.5 SH little-endian compiler with -m4 confirmed all
observed offsets, but rejected the 68-byte assertion for a candidate
structure containing a uint64_t member. A 72-byte assertion passed.
That is compiler tail padding, not evidence of the vendor structure
size. The earlier i386 host accepted the 68-byte layout.

The original, narrowly scoped [contract](../bench/gf_contract.h)
uses two explicit 32-bit words for the physical address at offset 24,
retains the observed first 44 bytes and 24 additional bytes of
conservative storage, and passes twelve compile-time assertions on
both host i386 and native QNX SH compilation. The 68 bytes refer to our
test storage only. No claim is made about the complete GF vendor ABI.

## Build and import results

The exact processed MID runtime library has PT_DYNAMIC and the SysV
dynamic symbol/hash/string tables but only three section headers (NULL,
QNX_info, and .shstrtab). GNU readelf reports no .dynamic section in the
dynamic segment. Direct linking with that exact library failed with an
undefined reference to gf_surface_get_info at both optimization levels.
A runtime ELF need not retain the metadata used by the development linker.

An original minimal **link-only** stand-in exports only the test function
and uses the expected SONAME. Its function aborts if called: it is not a
graphics implementation or an SDK replacement. The client itself never
calls it from main. The stand-in is not intended for execution or deployment.

The build-only SH clients contain an actual R_SH_JMP_SLOT relocation for
gf_surface_get_info, plus four libc requirements including the 4-byte
errno COPY relocation. The section-independent audit follows the real
reference libraries' SysV hash tables and checks unique providers,
symbol types, COPY sizes, and the dynamic relocation.

| Build | Direct link to original MID | Stand-in link | Exact MID import audit |
|---|---|---|---|
| SP3 -O2 | rejected | passed | 5/5 |
| SP3 + Core OS 6.3.2A -O0 | rejected | passed | 5/5 |
| SP3 + Core OS 6.3.2A -O2 | rejected | passed | 5/5 |

All three clients have QNX interpreter /usr/lib/ldqnx.so.2 and
DT_NEEDED libgf.so.1 and libc.so.2. They are ELF32 little-endian SuperH,
built with -m4, but the linked ELF subtype is 0x8 (SH3E), consistent with
the previous R02K/O caveat. The reference providers have subtype 0x9
(SH4). Actual loading on the target has not been tested.

- [SP3 audit](../evidence/r02r_sp3_link_audit.json)
- [6.3.2A -O0 audit](../evidence/r02r_632_O0.json)
- [6.3.2A -O2 audit](../evidence/r02r_632_O2.json)
- [Original audit tool](../tools/audit_gf_link.py)
- [Seven synthetic positive/negative tests](../tests/test_audit_gf_link.py)

All seven new unit tests passed. Independent GNU readelf verified the
client's two library dependencies and relocation types. These audits
prove static import-name/kind/size compatibility only, not runtime ABI,
real GF attachment, physical graphics operation, throughput, or CarPlay.

## Reproduce privately

With the licensed QNX development environment configured, run:

```sh
sh bench/build_gf_link_probe.sh /private/libgf.so.1 /private/ref-libc.so.2 /new/private/output
python3 tools/audit_gf_link.py /new/private/output/client-O2-link-only /private/libgf.so.1 /private/ref-libc.so.2
```

Run Python on a modern host if the isolated legacy guest lacks Python 3.
The recipe was executed successfully in the 6.3.2A environment at both
optimization levels. Never place the generated client, stand-in or
proprietary libraries on a vehicle or publish the private build output.

## Next gate

The narrow GF compile-and-static-import step can proceed without the two
previously sought packages (Advanced Graphics TDK 2.0.0 Linux and Graphics
Core Patch 331). Their authorized original headers/linker library and
version/provenance information remain useful, especially for verifying
additional GF calls. A build-only stand-in is not a substitute for testing
the complete library ABI.

Next: identify and verify the remaining graphics declarations individually,
starting with surface creation/query, drawing completion and format/stride.
Prepare a separate mock-only renderer adapter with explicit ownership and
failure handling. No target drawing or layer acquisition until real target
identity, safe graphics ownership, camera hand-back, actual library loader
behavior and bench recovery are verified. ZUSB is still deferred during
offline development; it is required before any target experiments.

No firmware, SDK, license key, third-party headers or generated binary is
redistributed in this update. No vehicle connection or flashing occurred.
