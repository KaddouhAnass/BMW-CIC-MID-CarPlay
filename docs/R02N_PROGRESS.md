# R02N — direct graphics ABI checks and isolated upgrade preflight

Date: 2026-12-20. Offline, owner-supplied reference firmware and licensed
development media; no device connection, target execution, patch, or flash.
This milestone is **partial**: the OS upgrade is blocked, but static
graphics compatibility auditing is substantially stronger.

## Isolated SDK upgrade attempt

The original offline Debian/i386 guest containing QNX Momentics 6.3.0
SP3 was copied to a separate private disk. Both disk hashes matched
before boot; the original disk's hash still matched after the attempt.
The VM ran with networking disabled and the original SDK ISO mounted
read-only. The original vendor 6.3.2A Core OS installer was copied from
that ISO and executed without modifications. Both the standard console
launcher and the explicitly directed bundled Sun JVM attempt failed to
locate a suitable JVM. The bundled runtime reports Sun Java 1.5.0-b64.
The vendor installation notes specifically exclude 1.5 and require the
Sun runtime. The newer Core OS was not installed; qconfig still reports
SP3 and the upgrade installation directory is absent. The isolated VM
powered down normally.

Next input: original Sun J2RE 1.4.2 for 32-bit Linux x86, preferably
`j2re-1_4_2_19-linux-i586.bin` (13.72 MB), from Oracle's archive:
https://www.oracle.com/java/technologies/java-archive-javase-v14-downloads.html
The Oracle archive may require sign-in/license acceptance. It has not
been downloaded or executed. Do not use an untrusted repackage, bypass
the launcher, or install the obsolete runtime on the modern host.
Use only the disconnected guest with valid authorization.

QNX official notes:
https://www.qnx.com/developers/articles/inst_2022_1.html

## Static graphics ABI checks

The licensed base SDK actually contains an SH4 FFB driver-support
library, `libffb.so.2`. That file was extracted from the preserved
guest disk using the existing read-only ext3 reader. The reference FFB
file was read directly from the previously inventoried uncompressed
boot image, like the earlier libc and GF files. The standard target tree
still contains no `gf.h` or `libgf.so*` matching the checked names.

The new [direct dependency audit](../tools/audit_qnx_shared.py) reuses
the section-independent SysV hash/ELF parser. It requires the exact
direct DT_NEEDED provider set, explicit unversioned SH4 objects, valid
relocation targets and known relocation forms. It reports missing,
wrong-kind/COPY-size, and ambiguous (multiple hash-reachable definitions)
requirements separately. Shared objects can use R_SH_DIR32, but COPY
relocations in a shared object are rejected. The older strict executable
contract has not been broadened.

| Reference consumer | Providers | Unique matches | Ambiguous | Missing |
|---|---|---:|---:|---:|
| GF client library | reference libc | 45 | 0 | 0 |
| GF client library | SDK libc | 45 | 0 | 0 |
| FFB helper | either libc | 4 | 0 | 0 |
| io-display | either libc | 108 | 0 | 0 |
| FPGA driver | reference FFB + either libc | 85 | 3 | 0 |
| FPGA driver | SDK FFB + either libc | 85 | 2 | 1 |

The io-display check includes four COPY requirements in addition to
104 undefined names. The three reference ambiguity cases are
`__sdivsi3_i4`, `__udivsi3_i4`, and `__fpscr_values`; two remain
ambiguous with SDK FFB. The reference FPGA driver requires
`ffb_ctx_blend_pixels`, which is present in reference FFB and absent
from the base SDK FFB. GNU readelf independently confirms the missing
function and each library's undefined-symbol inventory. The FPGA
driver is not a drop-in match for the base SDK graphics libraries.

Export parity provides a reusable comparison baseline:

| Provider | Reference exports | SDK exports | Name/kind/object-size matches | Reference-only | SDK-only | Kind mismatch |
|---|---:|---:|---:|---:|---:|---:|
| libc | 1717 | 1704 | 1685 | 31 | 18 | 1 |
| FFB | 145 | 128 | 128 | 17 | 0 | 0 |

This is hash-reachable exported-name inventory, not signature
equivalence. Function body sizes are deliberately not compared.
The generalized audit does not implement QNX lookup scope,
symbol interposition, runtime ABI or a graphics backend. It does not
prove which definitions the real dynamic loader chooses. FFB and the
FPGA driver are internal graphics components, not CarPlay plumbing;
do not replace either with the SDK version. Whether Apple
transport, GF layer access, or acceleration work is still unknown.

To repeat privately (original files must be lawfully available):

```sh
python3 -B tools/audit_qnx_shared.py direct /private/reference-libgf.so.1 /private/reference-libc.so.2
python3 -B tools/audit_qnx_shared.py direct /private/reference-devg-fpga.so /private/reference-libffb.so.2 /private/reference-libc.so.2
python3 -B tools/audit_qnx_shared.py exports /private/reference-libffb.so.2 /private/sdk-libffb.so.2
```

The second command intentionally exits 1 for ambiguity; this is not a
claim of missing symbols or a runtime failure. Invalid ELF/contracts
return 2. All 79 local Python tests passed (13 new synthetic tests).
The preceding R02M GitHub Actions run set completed with four workflows
successful, including native benchmark host portability, and the
portable-sh4 workflow failed at its Linux host/SH4 emulation validation
step. The connector did not return the detailed job log, so the cause
is not established and CI is not claimed universally green.

See [derived evidence](../evidence/r02n_graphics_contracts.json). No
proprietary files, SDK packages, guest disks, license keys, executables,
or firmware bytes are distributed.

## Next gates

1. Obtain the older original Sun JVM and resume the authorized 6.3.2A
   installation on the isolated guest only. Review any separate license.
2. Re-run the direct and export comparisons with the upgraded libraries,
   test compile/link again, and locate the correct GF client headers
   and link libraries from the separately authorized graphics TDK if
   required. The OS upgrade is not assumed to resolve the missing FFB
   function or provide GF.
3. Keep target ZUSB and safe isolated runtime testing pending until the
   actual target is available. No car firmware modification is ready.
