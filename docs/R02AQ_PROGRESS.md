# R02AQ — Native QNX runtime feasibility: specific board-map boundary

2026-12-31. Read-only offline investigation. No QNX target OS or reference firmware boot, no actual hardware access.

## Authorized media and BSP catalog

The previously authorized original Momentics SP3 Linux ISO was retrieved from the owner's private saved files. Its outer ISO lists 32 entries; it includes the original 6.3.2A Core OS upgrade. The 455,388,133-byte installer archive has POSIX checksum 1443687459, matching the disc's checksum manifest, and 18,358 visible ZIP entries. No separately named R2D or SDK7785 BSP was identified in this limited filename catalog. It is not an installed-tree inventory; opaque installer entries mean this cannot prove absence. The ISO checksum and metadata are recorded in [private-media evidence](../evidence/r02aq_sdk_media.json); no installer, proprietary binary or license key is published. No installer was run or license mechanism accessed in this revision.

QNX's [6.3.0 SP3 build documentation](https://qdn.qnx.com/developers/docs/6.3.0SP3/neutrino/building/config.html) and [6.3.2 mkifs reference](https://betas.qnx.com/developers/docs/6.3.2/neutrino/utilities/m/mkifs.html) establish that an appropriate board-specific startup precedes procnto. The [QNX BSP directory](https://community.qnx.com/sf/wiki/do/viewHtml/projects.bsp/wiki/BSPAndDrivers) and official [SDK7785](https://www.qnx.com/download/group.html?programid=14763) and [Big Sur/Amanda](https://qnx.com/download/group.html?programid=12157) catalogs identify different Renesas boards; no verified matching R2D BSP was located. This is a negative search result, not proof one never existed.

## Actual emulator map inspection

R02AP established synthetic CPU/RAM execution. This experiment asks whether the SH7785 processor override adds its native peripherals. [Linux v6.12 SH7785 platform resource definitions](https://github.com/torvalds/linux/blob/v6.12/arch/sh/kernel/cpu/sh4a/setup-sh7785.c) enumerate six SCIF windows, two TMU blocks, and three DMA resource windows. The [QEMU v10.0.0 SH7750 model](https://github.com/qemu/qemu/blob/v10.0.0/hw/sh4/sh7750.c) instead registers legacy SCI/SCIF and TMU blocks, some gated by legacy CPU IDs. This source comparison predicts a concrete difference, not just a board name mismatch.

The public test starts two paused, diskless and networkless R2D machines with SH7751R and SH7785 selected. It requests the flattened physical memory region view via QMP HMP, validates the SDRAM control, and intersects exactly 11 SH7785 P4 resource windows with mapped ranges. It also checks the two legacy serial base addresses as positive controls. No guest is loaded or continued; no MMIO read/write is performed. Mapping coverage is not peripheral semantic, timing, interrupt or actual QNX compatibility evidence. The A7 aliases are not evaluated in this experiment.

## Observed result

[GitHub Actions run 52873599668](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/52873599668) passed on QEMU 10.0.13. Both CPUs were instantiated and remained paused. For each CPU, TMU0 was fully mapped (48 bytes); all six SH7785 SCIF windows, TMU1 and three DMA windows were entirely unmapped. The two legacy serial bases were mapped. The total number of flattened regions was 38 for SH7751R versus 36 for SH7785; the selected 11 resource-window outcomes were identical. See the [machine-readable live map report](../evidence/r02aq_board_map.json).

| SH7785 resources | Windows checked | Fully mapped per CPU |
|---|---:|---:|
| SCIF0–5 | 6 | 0 |
| TMU0–1 | 2 | 1 |
| DMA | 3 | 0 |
| Total | 11 | 1 |

These ten absences establish concrete limitations of this particular emulator configuration. They do not establish which exact devices a given QNX startup needs, or that every possible custom minimal SH4 guest is impossible. Even the mapped TMU0 has not been checked for behavioral equivalence.

## Runtime gate

A minimal native QNX boot would require a compatible authorized startup and kernel, validated console or independent RAM observation, processor interrupt/timer and board memory-map support, and a safe isolated test environment. Booting the stock CIC reference or assuming SDK7785 BSP compatibility on R2D is not justified. Stop the native QNX path at the board-support gate rather than spending on a BSP before validating the matching machine. QNX target execution, exact MID graphics, direct USB and performance are still unverified.

The first physical milestone remains read-only installed ECU identification, then a separately reviewed spare bench unit and recovery proof. No flashing or car experiments.
