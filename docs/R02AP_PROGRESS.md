# R02AP — Full-system emulator boundary (2026-12-31)

## Objective

Distinguish CPU instruction compatibility (already tested in R02AO) from a full-system machine capable of running an authorized QNX guest. Do not boot reference firmware, modify the stock HMI, attach an automobile, or access real hardware.

## Source review

- [QEMU v10.0.0 R2D machine](https://github.com/qemu/qemu/blob/v10.0.0/hw/sh4/r2d.c): default SH7751R CPU; calls sh7750_init; implements R2D FPGA, SM501 display, IDE, flash and PCI. RAM at 0x0c000000, raw synthetic test loaded at +0x800000; reset entry in P2 alias. The machine uses machine->cpu_type, so alternate CPU selection must be tested, not inferred from the default.
- [QEMU v10.0.0 SH4 CPU implementation](https://github.com/qemu/qemu/blob/v10.0.0/target/sh4/cpu.c): lists SH7785 and SH7751R CPU types. CPU model support is not SoC/board support.
- [QEMU v10.0.0 SH7750 peripheral model](https://github.com/qemu/qemu/blob/v10.0.0/hw/sh4/sh7750.c): peripheral behavior depends on CPU ID. This is not a complete SH7785 device model.
- [Official QNX legacy SH7785 BSP catalog](https://www.qnx.com/download/group.html?programid=14763): Renesas SDK7785 board package. The catalog does not establish support for BMW's Harman Becker board. An authorized BSP/boot image and an accurate corresponding machine would both be prerequisites for meaningful native OS testing. Neither has been established here.

The exact reference R02AO identifies SH7785 (SH4A), HB SH7785 startup and FPGA16 800x480 ARGB1555 display. No evidence that R2D's SM501 or stock FPGA behavior is equivalent.

## Reproducible, original guest

The CI test generates a 24-byte synthetic SH4 guest from project-authored instructions, with no external files. It starts QEMU paused, reads two initially zero words in emulated SDRAM via QMP, runs the guest, then confirms two known values were written. The control is R2D's default CPU; the second experiment selects sh7785 on the same board. No guest writes MMIO, flash, or persistent storage. No network is attached; no vendor SDK, binaries, firmware or credentials are included. An alternative-CPU rejection or failure is diagnostic evidence, not a native result. The mandatory default control must pass.

## Observed results

[GitHub Actions run 52871527614](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/52871527614) (QEMU 10.0.13 Debian package): only R2D-plus and empty machine are listed; SH7750R, SH7751R, and SH7785 are listed CPUs. Both default and explicit SH7785 instantiated the intended QOM CPU and independently executed the original RAM program. Before: 0, 0; after: 0x52303250, 0x52303251. The two QOM board inventories are identical, including R2D FPGA and SM501. This confirms CPU-level full-system execution, not SH7785 SoC or CIC MID board emulation. The sanitized [recorded report](../evidence/r02ap_system.json) preserves results (ephemeral process/thread IDs omitted). The regression now requires both controls and the actual QOM model/board boundary.

## Evidence gates

The CI log records installed emulator version, actual machine/CPU listings, instantiated CPU and peripheral QOM tree, before/after words, and alternative CPU outcome. 

Even a full synthetic RAM pass cannot validate QNX boot, runtime loader, GF/FFB mapping, MID board interrupts, FPGA/display ownership, USB routing or real performance. No first frame, no target compatibility, no car access. Next gate remains an authorized isolated QNX environment or separately reviewed spare bench unit with recovery and exact identification. No need to procure an additional BSP solely on the assumption that it will run on this machine.
