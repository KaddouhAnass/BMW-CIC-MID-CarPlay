# R02J — local full-system VM and original SDK installer

Date: 2026-12-19. The previously published public QEMU artifact was supplied
locally. Both outer ZIP and inner tar archive SHA-256 values matched the
CI evidence. The headless QEMU 10.0.13 bundle passed the independent BIOS
floppy test locally (exit 33, TCG, no KVM, no network). No host package
installation or privileges were required.

## Private Debian guest

The exact Debian 3.1 r8 i386 CD was re-verified and the original installer
kernel and initrd extracted offline by
`tools/prepare_legacy_debian_boot.py` (modern Python 3.11+).
Six static ISO-record tests passed. The provided ISOLINUX configuration
identified the original 2.6 installation kernel and initrd.

For a new private VM, never point the disk argument at a real device or
existing data disk. This example uses only a new sparse file and the
verified, read-only installation CD. No network devices are exposed.

```sh
python3 -B tools/prepare_legacy_debian_boot.py /private/debian-31r8-i386-binary-1.iso /private/boot
# Only run this line for a NEW, empty VM disk.
(test ! -e /private/debian31.raw && truncate -s 8G /private/debian31.raw)
# Use the new disk only. /private paths are illustrative.
 /private/public-qemu-i386/bin/qemu-system-i386 \
   -machine pc,accel=tcg -cpu pentium3 -m 512 -nic none \
   -display none -monitor none -serial stdio -no-reboot \
   -drive file=/private/debian31.raw,format=raw,if=ide \
   -drive file=/private/debian-31r8-i386-binary-1.iso,format=raw,media=cdrom,readonly=on,if=ide \
   -kernel /private/boot/debian26-vmlinuz \
   -initrd /private/boot/debian26-initrd.gz \
   -append 'vga=normal ramdisk_size=10240 root=/dev/rd/0 devfs=mount,dall rw console=ttyS0,115200n8 DEBCONF_PRIORITY=high --'
```

Installer partitioned the 8 GiB new guest disk, installed the base system,
and installed GRUB into its MBR. It rebooted to Debian's second-stage
configuration. Random disposable guest root and non-root credentials were
generated locally and kept private; none were reused from user accounts.
The legacy base-config CD-ROM mount-point mapping caused repeated media
prompts during optional package setup. The guest was rebooted into
Debian recovery mode using the installed kernel/initrd read from its
private ext3 image, with the legitimate guest root password. The Debian
and SDK CDs were mounted separately **read-only** in the guest. APT was
changed to a local file source pointing at the mounted Debian CD (backup
of original configuration kept); local package index update succeeded.
Optional interactive second-stage setup is not fully completed. The
recovery shell is sufficient for the licensed installer diagnostic.
No outside connections, host device mapping or vehicle access.

Installed guest results:

- Kernel Linux 2.6.8-4-386, i686.
- `getconf LONG_BIT`: 32.
- `libc6`: 2.3.2.ds1-22sarge6.
- Guest `/bin/sh -c '/bin/true && /bin/echo GUEST_CHILD_EXEC_PASS'`
  succeeded. This establishes subprocess execution in the guest, which
  the R02I user-mode diagnostic could not do.

## Original QNX installer progress

The owner confirmed authorization for Momentics 6.3.0 SP3. Using the
original private CD, mounted at `/mnt/qnx`, started the documented
InstallShield program in console mode as guest root:

```sh
cd /mnt/qnx
./qnxSetupLinux.bin -console
```

Bundled Java initialized, displayed the original QNX installer welcome,
detected i386 Linux, and successfully loaded its own licensing library.
The unmodified installer reported no existing license and requested the
actual installation key. Stop at that prompt: do not bypass license
validation, supply fabricated credentials, extract an unauthorized
installation or publish any license information. If activation is
required, use the vendor's legitimate offline activation process.
A valid installation key and normal license validation are required to
continue. The VM image, SDK ISO, guest credentials and unpublished
installation logs remain local. No QNX compilation or native target
executable has yet been produced.
