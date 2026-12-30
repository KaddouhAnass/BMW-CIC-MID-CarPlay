# R02AK — exact MID USB host stack and controller-driver evidence

2026-12-30. Private, read-only firmware analysis. No vehicle connection,
device claim, transfer, driver startup, native QNX execution, coding or flash.

## Actual extraction, not an extrapolation

Owner-supplied raw E89 references were recovered separately: MID 9283251A
(122113099 bytes, revision 66473 Build 27), HIGH 9283422A (181659497 bytes,
same revision Build 32). Both full file hashes are pinned in
[evidence](../evidence/r02ak_usb_contract.json); MID matches R02L/R02R.
The raw HIGH image contains an uncompressed imagefs directory. The MID
second filesystem is a Harman Becker HBCIFS container at the pinned image
offset. The documented [dump_hbcifs project](https://github.com/ReverseEngDotDev/dump_hbcifs)
identifies the LZO framing for this exact reference. We used a private
build of the publicly licensed [miniLZO source](https://github.com/Distrotech/lzo/tree/master/minilzo)
only for safe decompression, verifying fetched source blob hashes.
No third-party implementation or binary is redistributed.

Actual decompression succeeded: 33,587,046 compressed bytes produced
66,207,872 imagefs bytes; decoded hash and each directory extent are
recorded. The first two MID/HIGH binary pairs independently match all
previously published raw fingerprints in firmware_comparison.json.
Three additional pairs were extracted and compared for the first time
in this checkpoint. All five comparisons inspect every byte, allowing
differences only in the 32-bit PT_LOAD physical-address fields.

| File | Length | MID/HIGH differing bytes | Scope |
|---|---:|---:|---|
| io-usb | 122923 | 2 | placement only |
| libusbdi.so.2 | 48079 | 6 | placement only |
| devu-ehci.so | 36253 | 6 | placement only |
| devu-ohci.so | 29545 | 6 | placement only |
| devb-umass | 30716 | 3 | placement only |

The first four objects have SH ELF flags 0x9; mass-storage executable
has flags 0x8. These are file properties, not proof that a particular
physical USB controller is present, powered, initialized, operating at
a particular link speed, or dedicated to the glovebox port. No ELF
physical address or firmware file was rewritten.

## Actual dynamic-contract results

The exact MID libusbdi SysV hash table exposes **53 callable usbd_ names**;
these include topology, controller information, device descriptor,
attachment, pipe, bulk/interrupt transfer and removal-related symbols.
GNU readelf independently reported 53 defined global callable usbd_ names.
The grouping in the evidence is an API inventory, **not a call sequence
or permission to invoke it**.

The exact MID boot libc from R02L/R02R was recovered privately and its
hash rechecked. Auditing symbol kind, visibility, binding, applicable
COPY size and relocation form with the existing ELF parser gave:

| MID object | Distinct per-object libc requirements | Matched |
|---|---:|---:|
| io-usb | 155 | 155 |
| libusbdi.so.2 | 98 | 98 |
| devu-ehci.so | 32 | 32 |
| devu-ohci.so | 31 | 31 |
| Total per-object occurrences | 316 | 316 |

These are name/type compatibility results, not measured runtime behavior
or a verified native client link. devb-umass has additional libusbdi and
libcam dependencies; its full dependency contract is deliberately not
claimed. The stock iPod configuration has the same raw hash in MID and
HIGH. The MID mass-storage enumeration config differs from HIGH's
in-car config. Both contain a USB power monitor. This supports the
existence of a stock USB subsystem and also warns us not to assume
identical ownership or service configuration.

## What this settles, and what it does not

The [QNX 6.3.2 USB DDK](https://www.qnx.com/developers/docs/6.3.2/ddk_en/usb/overview.html)
describes the documented host stack and driver attachment model. The
[QNX 6.3.0 SP3 topology reference](https://www.qnx.com/developers/docs/6.3.0SP3/ddk_en/usb/usbd_topology.html)
documents a topology query. The API names now have direct MID binary
evidence; original version-matched `sys/usbdi.h` and native SDK linker
inputs/ABI still need to be validated before compiling any adapter.
Connecting a client to the stack or attaching a device is not presumed
harmless or authorized just because it does not flash firmware.
Do not run native USB probes on the owner's car.

Owner's observed glovebox port: separate from armrest USB, iPhone showed
charging, a Windows installation USB stick blinked briefly, no iDrive
prompt. This is owner-reported evidence of a powered physical port, not
verified enumeration, data transfer, direct topology or Apple protocol
acceptance. No update was needed for the observation; keep the stock
baseline unchanged before identification.

R02AJ's synthetic stream receiver remains separate, not an iAP2 or
CarPlay implementation. A lawful compatible receiver protocol, identity
and authorization are separate prerequisites; no keys, bypasses or
credentials have been sought.

## Reproduction and next gates

Public code only: [audit_usb_contract.py](../tools/audit_usb_contract.py)
takes the two exact private raw references and private MID boot libc.
It verifies their hashes, safely decompresses the MID HBCIFS using an
installed compatible liblzo2 or private miniLZO build, extracts only the
named directory extents in memory, and prints metadata JSON. Temporary
ELF files are private, deleted automatically. Never commit private
inputs, extracted files, SDKs or proprietary libraries.
This audit accepts only the two pinned firmware images, not arbitrary
vehicle dumps. Public CI runs 13 original parser/placement/evidence
consistency regressions without any private input. Actual private
reference audit was executed locally.

Next in order:
1. Read the owner's installed CIC assembly number (ZUSB), variant and
   available hardware/software IDs using the R02AB read-only intake after
   the K+D-CAN interface arrives. It is not a video/USB data transport.
2. Match the exact installed software to reference evidence; acquire a
   separate approved spare or compatible QNX runtime. Verify runtime
   loading, graphics ownership, hand-back and the first generated frame.
3. Confirm direct port topology and stock ownership independently on
   that spare; validate the native USB API ABI, then only with separate
   approval perform bounded device detection. Do not alter the existing
   stock driver, endpoint or media enumeration to conduct the test.
4. Only after appropriate authorized receiver prerequisites are met
   design and validate a real transport adapter. No real phone session,
   CarPlay frame or target throughput is established by R02AK.

The new evidence strengthens feasibility but cannot establish that the
reference matches the owner's installed head unit or that a native
CarPlay receiver will work.
