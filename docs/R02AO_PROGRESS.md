# R02AO — Exact MID startup, first-boot filesystem and CPU-model validation

2026-12-31. **Offline research only; not a QNX runtime or a first real frame.**

## Independently decoded first boot image

The owner-supplied exact 9283251A.0pb was fingerprinted again. A pinned
startup header at the first boot image describes a little-endian SuperH
image, header version 1, 256-byte header, 53,512-byte startup extent,
5,894,240 stored bytes and 13,252,176 decoded imagefs bytes.
Using the previous locally built miniLZO safe decoder, the first filesystem
was independently recovered from 204 length-prefixed compressed blocks.
The exact decoded SHA-256 is recorded; the startup, stored compressed
extent (including its trailer), and decoded imagefs each have zero
32-bit little-endian additive checksum. These checks are consistency
checks, not signatures or authenticity guarantees. The extracted libc
and GF hashes exactly match the previously pinned R02L/R02R providers.
No asset or firmware byte is published.

The startup contains the explicit identifiers **SH7785 (SH4A)**,
**HB SH7785**, and **startup-sh7785**. The first filesystem includes
the matching named PCI driver and QNX procnto-instr. This is the target
of the exact reference software, not an installed ECU hardware readout.
The previous SH7750R Linux emulation was a conservative base-SH4 test,
not the identified MID CPU model.

## Display reference findings

The pinned first filesystem contains devg-fpga.so, io-display, libffb.so.2,
libgf.so.1 and layermanager. Seven defined callable driver exports were
independently resolved through the SysV hash; the FPGA driver directly
needs libffb.so.2 and libc.so.2, and layermanager directly needs libgf.so.1.
The layer configuration identifies FPGA16. Both display profiles declare
800x480, ARGB1555, driver fpga, 60 Hz configured refresh. This is config
metadata, not evidence of an actual active profile, available memory,
driver activation, ownership, or 60 decoded frames per second.

The first imagefs has 101 regular files; 64 ELF32 LE candidates, 54 passed
the strict dynamic parser and ten were rejected. None of the accepted
first-image objects has a direct USB library dependency or USB callable
imports under the R02AM inventory criterion. Combined with the second image
this covers 391 regular files, 199 candidate ELFs, 175 accepted and 24
rejected, with the same four previously identified directly linked USB
clients. Dynamic loading and unparsed candidates remain outside that claim.

## CPU model and runtime limitations

The saved user-mode QEMU 7.2.22 package was restored privately and its
CPU list explicitly includes sh7785. It also offers sh7750r and sh7751r.
This is Linux user-mode CPU emulation; it does not supply QNX syscalls,
QNX loader behavior, board startup, Harman Becker FPGA, native graphic
services or the physical display. QEMU's upstream SH4 system board
implementation describes a [Renesas R2D platform](https://qemu.googlesource.com/qemu/+/refs/heads/master/hw/sh4/r2d.c),
not a demonstrated BMW/Harman Becker SH7785 board.
QNX's [SH4 BSP catalog](https://www.qnx.com/download/group.html?programid=9358)
includes an SDK 7785 BSP; CPU family alone does not guarantee a supported
emulated board or rights to use a separately licensed BSP.
No QNX program or original startup firmware was booted. A genuine SH4
QNX guest would need a lawfully obtained boot image and a verified
matching system/board model or separate approved hardware.

For the **public CPU-model experiment**, extend the existing R02Y suite
rather than introduce a different decoder or recompile a second binary:
each strict base-SH4 Linux executable is run with both sh7750r and
sh7785 in QEMU. Both runs must independently pass the 30-frame
FFmpeg/scalar ARGB1555 oracle, transaction and arena checks, and their
complete raw captures must compare byte for byte. There are four pairs
(two generated fixtures x two priority modes), each bounded by a process
timeout. This adds an exact-reference CPU-model correctness test; it
does not use SH4A-only instructions, measure playback performance or
establish QNX ABI/loader compatibility. Actual CI outcomes are in the
R02Y workflow job for this PR.

## Reproduction

From repository root, using your exact private original:
```sh
python3 -B tools/audit_mid_boot.py /private/9283251A.0pb --lzo-library /private/libminilzo.so
python3 -B tests/test_mid_boot.py
bash run_r02y_pipeline_tests.sh /path/to/pinned/public/h264bsd sh4
```

The exact private boot audit and 18 synthetic/metadata tests passed
locally; public CI uses only the metadata and generated media.
See [boot metadata](../evidence/r02ao_boot.json). Never upload the
private original or extracted files to public CI.

**Hard next gates:** read-only installed ZUSB, independently reviewed
spare bench, approved native runtime/loader test (RAM-only first),
verified graphics ownership and safe restoration. Generic SH4 user
emulation or successful pixel comparisons do not remove these gates.
