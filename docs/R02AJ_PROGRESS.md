# R02AJ — USB path feasibility and bounded offline stream receiver

2026-12-30. No target execution, USB attachment, firmware modification,
coding, Apple authentication, or vehicle access. This is preparatory work
for R04 while the R02/R03 physical gates remain blocked.

## Existing firmware evidence (not a new binary comparison)

The already published [firmware comparison](../evidence/firmware_comparison.json)
pins the MID 9283251A (Build 27, revision 66473) and same-revision HIGH
9283422A (Build 32). R02AI's second archive corresponds to HIGH, not another
MID. The original static comparison found:

| File | Size (bytes) | Differing bytes | Location |
|---|---:|---:|---|
| root/sbin/io-usb | 122923 | 2 | ELF p_paddr only |
| root/lib/libusbdi.so.2 | 48079 | 6 | ELF p_paddr only |

This is strong evidence of common USB software, not proof of an installed or
running driver, matching physical wiring, endpoint access or compatibility
with any phone. The [QNX 6.3.2 USB DDK](https://www.qnx.com/developers/docs/6.3.2/ddk_en/usb/overview.html)
documents enumeration and host transfers through usbdi, but a real
read/write session is outside this revision's scope.

The owner's private build-sheet evidence indicates option S6VC (Combox)
and S6FL (USB/audio interface). This is factory specification, not a
physical wiring inspection. The [upstream HIGH FAQ](https://github.com/wdijahah/bmw-cic-mmi/blob/main/FAQ.md#which-usb-port-do-i-use)
identifies the glovebox port as its direct CIC connection and says the
armrest port on Combox-equipped cars terminates at the Combox. Thus the
owner's known armrest port cannot be assumed to support a native receiver.
A separate direct port or wiring path must be confirmed, without changing
anything in the car. The OBD interface is for diagnostic identification;
it is not a video or phone transport. Do not run the HIGH installer on MID.

The [upstream CarPlay build documentation](https://github.com/wdijahah/bmw-cic-mmi/tree/main/cpl)
requires an external MFi identity. Apple's [accessory security description](https://support.apple.com/guide/security/verifying-accessories-for-apple-devices-and-services-sec70a4f377d/web)
and [MFi program](https://mfi.apple.com/en/how-it-works.html) make clear that
the accessory protocol and authentication are separately governed.
The presence of USB APIs does not establish authorization, a protocol
implementation or acceptance by an iPhone. No credentials, keys, protected
SDK files, device impersonation or authentication work are included.

## Implemented

`src/mid_stream.{h,c}` is a portable C99 receiver for a **project-local
synthetic byte stream**, with no platform I/O or allocator. Four bytes of
big-endian payload length precede each opaque record. This is not Apple's
wire format, not an access-unit parser, and not a USB packet parser.
A caller-provided capacity cannot exceed 256 KiB; calls are limited to
64 KiB per feed. The values are local test defaults, not measurements
of target RAM, maximum access unit size or USB throughput.

- Handles partial length/payload, arbitrary chunk boundaries and multiple
  records per call. Delivers complete records synchronously, once.
- Rejects empty/oversized lengths and excessive feed sizes before copying.
- Latches errors until explicit session end and strictly newer epoch;
  stale data or disconnect cannot affect a later session. Partial EOF is
  reported, not silently accepted. No heuristic resynchronization.
- No queue, retained payload, dynamic allocation, decoder or hardware.
  Caller must serialize operations, use nonoverlapping buffers, refrain
  from callback reentry and reset downstream state separately; reinitialize
  only after quiescence if the monotonically increasing epoch is exhausted.
  Previously delivered records cannot be rolled back after a later error.

Tests exercise all two-cut partitions of a three-record sample (253
partitions), bytewise fragmentation, truncation, stale epochs,
non-reentrant consumer failure, poisoning, the maximum payload, and
scratch canaries. Local optimized C99 run: 266715 assertions including
per-byte checks, not 266715 unique cases. GitHub Actions generates a
trusted synthetic 800x480 H.264 fixture and checks that arbitrarily
fragmented, framed blocks are reassembled byte-for-byte against an
independent file reader in optimized and sanitizer builds. These are
not decoded frames or proof of real phone transport.

## Remaining evidence gates

1. Read the actual CIC identity using the ordered diagnostic interface,
   following R02AB's read-only plan. Independently confirm whether a
   direct CIC-connected USB port exists (visual inspection first).
2. Complete the native execution and exact runtime binding gates on a
   separately approved isolated spare; do not use the daily-driver car
   for new executable or installation experiments.
3. Establish native graphics, ownership/hand-back, a first generated
   frame and measured real decode performance. Existing host/SH4 Linux
   tests cannot establish these.
4. Establish direct USB routing, actual availability/ownership and an
   authorized receiver protocol/identity. Only then design a real
   transport adapter and a bounded decoder input contract for that
   protocol. R02AJ gives a reusable offline stream test pattern, not
   permission to attach a driver or to treat phone data as trusted.

No change to the car, supported firmware list, hardware recommendation
or installation status. The public project contains original test code
and previously published hashes, not personal build-sheet contents.
