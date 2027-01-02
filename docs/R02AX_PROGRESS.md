# R02AX — Exact reference runtime provider static review

2027-01-02. **Read-only offline research. No native execution, no vehicle
connection and no installation.** Complements R02AW's native compile-only
client audit by checking the actual reference provider's logical mapping and
its own dynamic relocation inventory.

## Recovered private reference

Recovered the small previously authorized MID 9283251A private reference
archive from the owner's saved files. SHA-256 of `ref-libc.so.2` exactly
matches the pinned R02L/R02AW hash
`3efad924ac6b537a17eb3437aac494a3275bdd05c226e8a12ee7538aa573170e`.
R02L identifies this same boot libc as the reference interpreter target.
The original R02AW JSON is independently pinned by SHA-256, and its eight
profiles and 64 recorded import requirements are checked. The prior native
executables are not present after workspace maintenance; this revision
did **not** rebuild, inspect or execute their bytes again. The new
observations are made on the actual recovered reference provider alone.

## Observed provider mapping and relocation evidence

| Check | Observed |
| --- | ---: |
| Unique strong default-visible required exports | 8/8 |
| Callable functions entirely within file-backed RX ranges | 7/7 |
| `errno` four-byte aligned object in writable memory | 1/1 |
| Loader entry in file-backed executable range | Pass |
| Dynamic symbol records | 1,736 |
| Named undefined symbols / DT_NEEDED libraries | 0 / 0 |
| R_SH_DIR32 | 59 |
| R_SH_GLOB_DAT | 154 |
| R_SH_JMP_SLOT | 727 |
| R_SH_RELATIVE | 652 |
| Distinct four-byte-aligned writable relocation destinations | 1,592/1,592 |

The original sectionless reference is an ELF32 LE SH4 (0x9) shared
object with two non-overlapping logical LOAD segments, one RX and one RW.
All required export names resolve through the existing SysV hash table.
The relocation inventory contains 940 symbol-bearing entries whose
candidate definition is reachable and unique within this object, and
652 relative entries whose static addend lies in a readable mapped
range. This does **not** establish actual relocation evaluation or
interposition behavior. For symbol-bearing entries, 789 candidate
function locations are file-backed RX (two zero-size symbols checked
only at the entry), 108 object locations are file-backed, 42 are not
entirely file-backed, and one absolute zero-size `_end` marker is exactly
one past the highest logical LOAD end. The marker is accepted only in
the narrow DIR32 case. Sixteen DIR32 entries carry nonzero object
addends within their declared object bounds. GOT/PLT addends are zero.

Independent GNU readelf `-W -D -r` and `-W -D -s` on the same file
agree on all four relocation counts and all eight required export
names/kinds/sizes/global-default bindings. Readelf exits zero while
warning that the processed reference has no .dynamic *section*; the
program-header-based dynamic segment remains parseable. Neither
tool loads, applies a relocation, disassembles code for execution
or modifies the original.

The new restricted-profile checker rejects changed provider and historical
evidence fingerprints, unexpected dynamic tags, overlapping or misaligned
load ranges, non-executable entry/functions, ambiguous hash definitions,
unwritable or duplicate relocation slots, and unreviewed relocation forms
or addend cases. The 31 new synthetic tests and 20 original import tests
pass. Public CI can reproduce those tests only; the private provider is
not published, and synthetic passing is not evidence of the installed
unit or running a native executable.

## Reproduction (private reference only)

```sh
python3 tools/audit_r02ax_provider.py /private/ref-libc.so.2 evidence/r02aw_native_audit.json
python3 -m unittest discover -s tests -p 'test_audit*.py'
```

See [machine-readable static provider evidence](../evidence/r02ax_provider_audit.json).
No proprietary file, SDK, native ELF or vehicle data is included.

## Next gate

The provider-side static review is complete for this exact reference and
the observed format subset. Neither calling conventions nor actual
runtime relocation selection, page mapping, stack/TLS, target ABI and
graphics driver ownership have been verified. Actual read-only ZUSB,
independent bench/recovery review and authorized native runtime remain
mandatory. There is no proof of first-frame readiness or usable CarPlay.
Next offline work: R02AY memory/CPU bottleneck accounting using trusted
synthetic workloads, keeping all emulator metrics distinct from target
timing and available RAM.
