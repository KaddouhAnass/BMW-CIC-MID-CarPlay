# R02H — legacy Linux runtime recovery and static compatibility

Date: 2026-12-19. The supplied two ZIP segments were concatenated locally;
the archive integrity test passed. The bootable 32-bit Debian 3.1 r8
CD 1 ISO (663,771,136 bytes) has SHA-256
`a3dcb6f186c4b8cacd2f73e97a37f17f017c4b302808ff34b2e397ee0af6dd16`.
This matches the checksum reported for the Debian archive jigdo reconstruction
in the [Debian user list](https://www.mail-archive.com/debian-user%40lists.debian.org/msg822060.html).
QNX's [legacy compatibility documentation](https://www.qnx.com/developers/articles/rel_2797_1.html)
lists Debian 3.1 among the Linux host systems for Momentics 6.3.0 SP3.

Read the ISO offline and extract the `libc6_2.3.2.ds1-22sarge6_i386.deb`
package to a private directory, not into the modern host system, using
`dpkg-deb -x`. No package install scripts, SDK binaries or guest code were
executed. Debian 3.1 is out of security support: do not connect a guest
running it to the internet or a vehicle.

## Static results

`tools/check_legacy_linux_runtime.py` uses GNU readelf and the existing
i386 ELF parser on a modern Linux analysis host (Python 3.9+).
It checks the expected loader, direct library names and ELF architecture,
and exact strong versioned undefined symbol/provider pairs. It does not
check transitive loader resolution, copy relocations, unversioned weak
undefined symbols, runtime ABI behavior or the whole SDK. It is not an
installer or license check.

```sh
python3 -B tools/check_legacy_linux_runtime.py /absolute/private/runtime-root \
    /absolute/private/sdk/host/linux/x86/usr/bin/qcc \
    /absolute/private/sdk/host/linux/x86/usr/bin/sh-unknown-nto-qnx6.3.0-gcc
python3 -B tests/test_legacy_linux_runtime.py
```

The two sampled SDK executables depend on the recovered i386 loader,
libc.so.6 and (qcc only) libpthread.so.0. All 143 and 54 respectively strong
versioned imports matched their stated providers. Three weak undefined
symbols were outside this check. Six parser/containment tests passed.
[Sanitized local evidence](../evidence/r02h_linux_runtime.json).
No ISO, SDK package, ELF or extracted runtime is published.

## Remaining execution blocker

The workspace has no qemu-system-i386, qemu-system-x86_64, qemu-i386 or
KVM device; the independent static Linux i386 probe still reports ENOEXEC.
The ordinary package installation attempt was denied by the package
manager (unavailable dpkg lock/root access). The ISO could not be booted.

A possible next *diagnostic* is a trusted official amd64 QEMU user-mode
static binary, extracted locally from the public Debian qemu-user-static
package and used directly with the legacy private library prefix.
Do not install old libraries into the host, register global binary formats
or change permissions. First test only the independent synthetic i386
stub and a trusted, independent dynamic i386 loader probe. User-mode
emulation alone is not a VM and may not handle SDK subprocess execution;
a full isolated 32-bit Linux VM remains the reliable fallback. Verify
the SDK license and its complete installed layout before executing any SDK
tool. A native SH4 binary is still not built. No cable or ZUSB is needed
for this stage.
