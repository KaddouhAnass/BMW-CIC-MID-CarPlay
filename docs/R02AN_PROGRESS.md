# R02AN — Stock USB ownership and server-side support evidence

2026-12-31. **Static reference only; runtime ownership remains blocked.**

The original decoded 9283251A MID second imagefs and selected file hashes
match R02AK/R02AM. We independently analyzed the four previously identified
clients, the server, two controller modules and two configuration files.
The original imagefs, binaries and configuration values are private.
No native program, USB service, endpoint, phone or vehicle was accessed.

## What the stock clients can reference

All 65 distinct per-object USB import names have real JMP_SLOT relocations
and exactly one visible callable export of the same name in the pinned
MID libusbdi SysV hash lookup. This checks name/type, not full dependency
closure or runtime resolution, and does not count calls or executions.

| Stock client | USB names | Attach/detach | Reset/config/feature | Pipe/transfer |
|---|---:|---:|---:|---:|
| devb-umass | 26 | 2 | 2 | 9 |
| CicMidNavSecond | 7 | 1 | 0 | 0 |
| usbPowerMonitor | 9 | 2 | 1 | 0 |
| vdev-medialaunch | 23 | 2 | 2 | 7 |

Thus all four import attachment, three import detach and three import
configuration/reset/feature operations. Two import pipe and I/O APIs.
The navigation executable itself imports attachment and descriptor
queries. Import presence establishes neither live use nor exclusive
ownership. There is no basis to assume a new session is harmless.

The navigation and media launcher executables carry dynamic symbol
version metadata. All 30 of their investigated USB import names have
raw version-table index zero (checked directly via DT_VERSYM); the other
two clients have no version metadata in the strict parser. We do not
interpret zero as proof of binding or claim the QNX loader's version
semantics are verified. All 65 matches are strictly name/type evidence.

## Server and controller support

The exact io-usb imports independently identified resource-manager
registration/dispatch, message receipt/reply, dynamic module loading
and thread/mapping lifecycle symbols. It contains the driver entry-name
literal. Both EHCI and OHCI modules export a uniquely looked-up global
**36-byte OBJECT** named io_usb_dll_entry, not a callable function.
This supports a dynamic controller module architecture. It does not
establish server dispatch semantics, module activation, controller
register layout, hardware presence, speed, or physical port routing.
The earlier 316 libc name/type matches from R02AK remain separate
evidence; they are not newly counted here.

The enumeration file has nine uncommented vendor rows (four Ethernet,
two mass storage, one portable filesystem, one SDCard and one audio).
Eight vendor row examples are commented. One active row repeats a
driver field, so a naive key-value dictionary would discard data.
This is a lexical inventory, not a validated configuration interpreter.
The iPod config has four uncommented sections; the features section
contains no enabled assignments, and two example sections are
commented. These files demonstrate configured legacy media support,
not CarPlay, authentication or any port-specific assignment.

## Coverage and stop conditions

The R02AM inventory covered the decoded second imagefs only, with
14 ELF candidates rejected by the strict dynamic parser. This checkpoint
does not waive those rejections, infer absence of other stock clients,
or claim a complete system inventory.

Before any native USB test on a separate spare bench, require:
- Installed head-unit identity (read-only ZUSB) and matching reference.
- Separate bench, documented recovery and explicit approval.
- Authorized native loader and independent observation capabilities.
- Physical port route and current stock service/device ownership.
- Verified noninterference and restoration/hand-back criteria.
- Lawful receiver/protocol authorization before a real phone session.

The public evidence report deliberately leaves all runtime gates unresolved.
No boolean in a claimed report or static import list can establish real
ownership or grant permission. No new runtime client, raw IPC request,
endpoint claim, driver stop or configuration modification is supplied.
Where state cannot be observed independently, stop rather than guess.

## Reproduce

Use the exact private R02AK decoded imagefs:
```sh
python3 -B tools/audit_usb_ownership.py /private/mid-ifs2.raw
python3 -B tests/test_usb_ownership.py
```

The private audit was actually run against the original image.
Public GitHub Actions uses 19 synthetic and metadata-consistency tests,
not the original firmware. See [the metadata report](../evidence/r02an_usb_ownership.json).
The next material gate remains the reference/installed identity match
and isolated native execution feasibility; no actual first frame,
measured FPS, device routing or CarPlay session has been obtained.
