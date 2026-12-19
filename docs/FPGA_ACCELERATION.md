# FPGA / graphics acceleration: feasibility study (R02A)

This is based on the R01 **reference** firmware configuration, not a verified
physical board in the user's vehicle. No FPGA programming, PCI register
access, graphics attach, controller override or HMI patch is performed.

## Known versus unknown

| Item | Evidence / interpretation |
|---|---|
| Reference MID graphics | 800x480 ARGB1555, FPGA16, blitter=1, three configured video layers (R01) |
| Bitstream target | XC3S1600E (R01 IDCODE decoding) |
| Nominal FPGA resources | 36 dedicated 18x18 multipliers and 663,552 bits of block RAM (about 81 KiB), according to DS312 |
| Hardware copy | Plausible, but config flag alone does not prove active accelerated operation |
| YUV-to-RGB conversion | Unknown; must verify real driver formats and conversion path |
| H.264 decoding on FPGA | Unproven and not supplied by the existing blitter; no RTL, usable memory bandwidth or resource utilization known |

One packed 800x480 ARGB1555 frame is 768,000 bytes, much larger than the
device's nominal total internal block RAM. This does not exclude streaming
or use of external memory; neither is validated. Targeting the FPGA directly
would require verified board schematics, bitstream design and recovery, and is
not the approach for this stage.

The QNX 6.3 Graphics DDK documents ARGB1555 and a 2D blit interface. It also
documents software rendering fallbacks. An exposed graphics API or configured
blitter therefore does not prove that conversion or copying is performed by
hardware. The later Graphics Framework API's blit function describes
same-size surface copying; its documented ABI is not proof of legacy MID ABI.

## Theoretical traffic (decimal MB/s)

800x480 tightly packed input YUV420P = 576,000 bytes/frame; ARGB1555 output
= 768,000 bytes/frame. A software conversion must at least read the input
and write the output. A separate full-frame blit would then read/write
another 1,536,000 bytes. Padding, cache effects, decoder reference frames,
DMA overhead and other consumers are not included.

| FPS | Conversion read + write | Additional full-frame blit | Combined lower bound |
|---:|---:|---:|---:|
| 15 | 20.16 | 23.04 | 43.20 |
| 20 | 26.88 | 30.72 | 57.60 |
| 24 | 32.26 | 36.86 | 69.12 |
| 30 | 40.32 | 46.08 | 86.40 |

A 60 Hz scanout of one full 16-bit layer represents another 46.08 MB/s
of nominal pixel traffic, if it traverses the same memory path. These are
minimum byte-accounting calculations, **not measured bandwidth or achievable
frame rates**. Real stride, hardware layout, display arbitration and bus
topology could change the result.

## Candidate routes ranked by scope

1. CPU conversion directly into a verified owned compatible surface, if the
   exact ABI permits it; avoid extra full-frame copies.
2. CPU conversion plus verified existing blitter copy, if required by ownership
   and surface layout; benchmark rather than assume acceleration.
3. Direct YUV surface or existing driver color conversion only if exact format
   capability, color range and lifecycle are verified. This is not implied by
   "blitter=1".
4. Custom FPGA H.264 or new bitstream: **deferred indefinitely**, not currently
   justified by evidence.

R02B adds a low-memory, synchronous CPU band renderer as an offline sink abstraction.
See [R02B results](R02B_PROGRESS.md). It does not establish new acceleration,
real surface ownership, measured throughput or reduced total decoder memory.

Only after exact target identifiers, supported GF headers/ABI and safe layer
ownership/hand-back are established should a spare-unit probe be considered.
No display layer takeover or hardware write is part of R02A.

## References
- Xilinx DS312 v4.1, Spartan-3E Family: https://www.part-elec.com/datasheet/xilinx/XC3S1600E-5FG320C.pdf
- QNX 6.3.0 SP3 Graphics DDK (pixel formats, software fallbacks): https://www.qnx.com/developers/docs/6.3.0SP3/ddk_en/graphics/writing.html
- QNX 6.3.2 core draw functions: https://www.qnx.com/developers/docs/6.3.2/ddk_en/graphics/disp_draw_corefuncs_t.html
- QNX 6.4.1 GF blit API (later reference, not legacy ABI): https://www.qnx.com/developers/docs/6.4.1/gf/dev_guide/api/gf_draw_blit2.html
