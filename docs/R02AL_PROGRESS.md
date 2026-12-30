# R02AL — Original QNX USB header and native compile-only contract

Date: 2026-12-30. **Offline evidence only. Not a USB client, installable image or CarPlay implementation.**

## Result

Using the owner's licensed QNX Momentics installation in an isolated, network-disabled Debian i386 virtual machine, we recovered the original SDK `usr/include/sys/usbdi.h` and SH little-endian shared library `shle/lib/libusbdi.so.2`. We installed SP3 and then the original 6.3.2A Core OS upgrade using their normal installers. Online activation was not performed or verified. No QNX executable was run on a head unit or emulator; only the Linux build tools ran. The private SDK, firmware and generated ELFs are not published.

| SDK | Optimization | ELF | USB calls with JMP_SLOT | Unique static import/COPY matches |
|---|---|---|---:|---:|
| 6.3.0 SP3 | -O0 | SH4 0x9 | 6 | 10/10 |
| 6.3.0 SP3 | -O2 | SH4 0x9 | 6 | 10/10 |
| 6.3.2A | -O0 | SH4 0x9 | 6 | 10/10 |
| 6.3.2A | -O2 | SH4 0x9 | 6 | 10/10 |

The actual SDK shared library was used for each link, not an invented stand-in. Each binary has exactly two DT_NEEDED entries (libusbdi.so.2 and libc.so.2) and a QNX interpreter. All 40 static requirement occurrences (24 USB and 16 libc) resolve uniquely against the exact MID reference providers fingerprinted previously. Each has a 4-byte errno COPY requirement. The compiler emitted strict SH4 e_flags 0x9; GNU readelf independently confirms the dynamic dependencies and SH_JMP_SLOT relocations. Link success does not prove loader acceptance or runtime behavior.

The genuine SP3/6.3.2A USB header and library are byte-identical across the two installations (10,761 and 50,750 bytes respectively). Their hashes and per-binary data are in [the evidence JSON](../evidence/r02al_usb_native.json). The SDK library itself has ELF flags 0x8, whereas the reference MID library has 0x9 and is a different build. All 45 SDK callable usbd_* names occur in the reference MID library, which exports eight additional callable names (53 total). The extra entries concern isochronous, scatter/gather, and event-priority operations; their header declarations and runtime behavior are not established by this SDK. No use of those eight functions is proposed.

The original header establishes separate two-argument legacy `usbd_hcd_info` and indexed `usbd_hcd_ext_info`, as well as legacy and bus-indexed topology functions. The public probe references all six selected functions in uncalled wrappers, and main returns immediately. The arithmetic translation unit is only a pure calculation to obtain a compiler-emitted SH4 object, not a USB benchmark.

The compiler-derived structure sizes agree across all four builds:

| SDK type | Bytes |
|---|---:|
| pointer | 4 |
| connection parameters | 48 |
| bus topology | 512 |
| port attachment | 8 |
| controller information | 36 |

All 17 selected size/offset values agree. These describe the installed licensed SDK's SH4 compilation, not verified runtime layout in the different MID library.

## Reproduce privately

With the appropriately licensed original SDK installed in a supported isolated host, set QNX_HOST, QNX_TARGET, QNX_CONFIGURATION and PATH using the registered installation. From the repository root (no vehicle connected):

```sh
mkdir -p /tmp/r02al
for opt in 0 2; do
  qcc -V3.3.5,gcc_ntoshle -Wc,-std=gnu99,-m4 -O$opt -Wall -W -Werror \
    -c bench/usb_link_probe.c -o /tmp/r02al/client.o || exit 1
  qcc -V3.3.5,gcc_ntoshle -Wc,-std=gnu99,-m4 -O$opt -Wall -W -Werror \
    -c bench/usb_rate_arithmetic.c -o /tmp/r02al/rate.o || exit 1
  qcc -V3.3.5,gcc_ntoshle -Wc,-m4 /tmp/r02al/client.o /tmp/r02al/rate.o \
    -lusbdi -o /tmp/r02al/usb-O$opt || exit 1
  python3 -B tools/audit_usb_link.py /tmp/r02al/usb-O$opt \
    /private/exact-mid-libusbdi.so.2 /private/exact-mid-libc.so.2 || exit 1
done
```

Do not execute the resulting ELFs, and do not copy them to head-unit storage. Public CI uses only synthetic audit fixtures and stored digest/metadata consistency assertions; it does not independently rebuild with proprietary QNX SDK files or read the private reference binaries. Run `python3 -B tests/test_usb_link.py`.

## Remaining gates

- Compare the six chosen calls' argument/structure use in the exact reference library, including the stock USB service IPC contract, allocator/callback lifetime and error paths, before designing any runtime enumeration.
- Verify installed CIC ZUSB/UIF via read-only diagnostics when the ordered cable arrives.
- Determine whether the glovebox USB actually routes to CIC and which stock service owns it; charging alone does not prove data enumeration.
- Separate spare bench, verified recovery and explicit authorization remain required before running any native code. First frame, throughput, phone connectivity and lawful receiver protocol/authorization remain unverified.
- No change to vehicle ECU, coding, firmware, or stock USB ownership was performed.
