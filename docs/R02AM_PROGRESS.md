# R02AM — USB caller contract and stock client inventory

2026-12-30. **Read-only reference analysis and synthetic audit tests.**
No QNX library or executable was executed; no USB port was accessed, no
vehicle was connected, and no receiver protocol or installation was built.

## Exact inputs and method

Scratch maintenance removed the earlier working copies. The owner's
original MID/HIGH archives and private reference libc were restored
from private storage. SHA-256 checks confirmed the same 9283251A MID
and 9283422A HIGH firmware inputs as R02AK. The MID HBCIFS was independently
decompressed again to 66,207,872 bytes, matching its pinned imagefs hash.
All five previous MID/HIGH USB stack pairs again match except for the
previously recorded physical load address bytes.

For local examination we compiled the unmodified GNU SH disassembler
source and opcode table from the publicly licensed
[binutils mirror](https://github.com/RTEMS/sourceware-mirror-binutils-gdb/tree/master/opcodes)
against a small private byte-reader harness. Source blob fingerprints
were `62856584a5510ee42d7b7b33ebc909909f99dc15` (sh-dis.c) and
`a45a380f99ddb438b98e05d86f4e04c7377417a7` (sh-opc.h).
The reviewed ranges include literal pools: those data words were not
interpreted as executable paths. No vendor code, disassembly or third-party
implementation is distributed in this repository.

A separate original, metadata-only auditor verifies both exact library
fingerprints, the 11 selected region byte hashes and equality, 48 reviewed
call sites in each reference, and selected instruction/layout anchors.
It resolves PC-relative call literals through the observed SH PIC thunk
and actual DT_JMPREL GOT symbol rather than assigning names by proximity.
Two bounded internal helper regions have analyst labels, not vendor symbols.
This is not an exhaustive control-flow or indirect-call analysis.

## Client contract results

| Selected API | Confirmed static evidence |
|---|---|
| usbd_connect | The original SDK's path, two version fields and flags offsets agree with the sampled caller-side accesses. Allocation, open, service messaging, shared-memory initialization, optional thread creation, and cleanup paths are present. A success path writes a connection pointer. |
| usbd_disconnect | Null argument takes a nonzero-status path that can involve global cleanup. Non-null paths include repeated detach, shared-resource cleanup, cancel/join, close and free calls. |
| usbd_hcd_info | Two-argument legacy wrapper forwards index zero to indexed variant. |
| usbd_hcd_ext_info | Calls service helper; zero-status path writes nine consecutive 4-byte words to caller output (36 bytes). |
| usbd_topology | Two-argument legacy wrapper forwards index zero to bus-indexed variant. |
| usbd_topology_ext | Bus index is zero-extended from one byte; zero-status path copies 512 bytes to caller output. |

The 36-byte controller and 512-byte topology write footprints agree with
R02AL's compiler-derived SDK structure sizes. The selected connection
parameter offsets (0, 4, 6, 8) also agree with that SDK evidence.
This does **not** establish complete structure semantics, correct callback
lifetime, peer-side validation or a safe runtime ABI. The common message
helper calls the QNX `MsgSendv_r` symbol and negates the returned status.
Server dispatch/response layout and hardware communication were not
validated. No raw message replay, device attachment or endpoint mutation
is supplied or proposed.

The connection and disconnect paths are **not read-only operations**,
even if the eventual caller only asks for a topology query. The stock
service may already maintain live users or device ownership. Do not run
any client probe on the owner's installed head unit.

## New stock client evidence

We scanned every regular file in the exact decoded second MID imagefs
(290 files). The strict ELF parser accepted 121 of 135 ELF32 LE candidates;
14 were rejected for unsupported/malformed dynamic segment envelopes.
Their filenames and rejection reasons are recorded. Other files,
the first boot image, dynamic loading, and running processes are outside
this scan. We make no exclusive ownership claim.

Four accepted stock objects have a direct DT_NEEDED libusbdi.so.2 and
real R_SH_JMP_SLOT relocations to the USB API:

| Stock object | Distinct USB imports with JMP_SLOT | R02AL selected API matches |
|---|---:|---:|
| devb-umass | 26 | 3 |
| CicMidNavSecond | 7 | 4 |
| usbPowerMonitor | 9 | 3 |
| vdev-medialaunch | 23 | 3 |
| Total per-object occurrences | 65 | 13 |

In particular, the stock navigation executable imports both indexed
queries, connect/disconnect, and other USB functions. This is evidence
of direct USB dependencies in the reference navigation stack, not proof
of their execution or of glovebox routing. The physical port on the
user's vehicle remains unassigned, and the original USB/audio functions
must be preserved. Legacy iPod configuration/reference dependencies
do not establish CarPlay compatibility or authorization.

## Reproduce privately

Use the exact R02AK decoded MID imagefs (output of its private
`unpack_mid` helper) and matching extracted HIGH libusbdi.so.2. From the
repository root:

```sh
python3 -B tools/audit_usb_callers.py /private/mid-ifs2.raw /private/high-libusbdi.so.2
python3 -B tests/test_usb_callers.py
```

The actual private audit was run locally against both references.
Public CI runs 18 synthetic/metadata consistency tests, not the proprietary
inputs. It checks literal and branch decoding, PLT relocation resolution,
directory bounds, malformed cases and recorded evidence. The repository
contains no BMW binaries, firmware payloads, QNX SDKs, credentials or
native executable artifacts.

## GitHub protection and next gates

The owner's active default-branch ruleset requires pull requests and the
`regression`, `stream` and `public-evidence` checks.
The previously duplicated job display names (`offline`, `public-tests`,
`synthetic`) are now unique, while those three required names remain
unchanged. The mandatory regression must run on every PR, including
documentation-only changes; its push filters are unchanged. The other
path-filtered workflows should not be made mandatory without ensuring
they run on every PR. We continue to inspect all triggered checks before
merging.

Next: a strictly offline stock-ownership/evidence gate and an independent
server-side feasibility review. The installed ZUSB, target loader,
spare-bench recovery, first frame and actual phone connection all remain
unverified. The ordered K+D-CAN cable is for read-only identification;
it is not a video or USB transport. A lawful authorized receiver remains
a separate prerequisite. No native runtime or on-car modification is
authorized by this checkpoint.
