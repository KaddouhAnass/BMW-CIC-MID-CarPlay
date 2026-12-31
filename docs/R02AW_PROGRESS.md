# R02AW — Native QNX scheduled pipeline compilation and static contract

2026-12-31. **Compile/link only. NOT flashable, not a CarPlay receiver.**
The R02AV four-profile scheduled-stream / owned-frame / guarded RAM test
now builds using the original licensed QNX Neutrino compiler, rather than
only host and Linux SH4 compilers. This is not native execution.

## Reproducible private environment

The base Debian 3.1 i386 disk/kernel/initrd and QEMU 10.0.13 archive were
restored from their verified private checkpoints. The original authorized
Momentics 6.3.0 SP3 ISO matches the R02AQ SHA-256. Its unmodified installer,
the authorized Java 1.4.2_19 runtime, and the Core OS 6.3.2A upgrade
completed in the network-disconnected i386 TCG guest; qconfig confirms
SP3 plus Core OS 6.3.2. qcc lists 3.3.5,gcc_ntoshle. Online activation
remains unverified; the offline guest could not open an activation browser.
No licensing mechanisms were altered.

Fetched 48 project source blobs at the merged R02AV commit and verified
their Git hashes. Recovered the public pinned decoder artifact from the
original R02Z CI run, verified its archive SHA-256 and all 55 source blobs,
then applied only the existing seven-site UB patch. Generated the exact
two R02AV trusted media inputs; both SHA-256 values match the prior
fixtures. All 97 staged source/fixture/license files verified on the host
and by guest MD5 transfer checks. All eight outputs and the ABI object
matched the guest output manifest on extraction after guest shutdown.

## Observed results

| Native check | Result |
|---|---:|
| QNX / SH4 / little endian / 32-bit ABI compile gate | PASS |
| Unoptimized scheduled links (four cases) | 4/4 |
| Optimized scheduled links (four cases) | 4/4 |
| Independent ELF parser and readelf: ELF32 LE EM_SH, e_flags 0x9 | 8/8 |
| File-backed executable entry | 8/8 |
| Expected QNX dynamic interpreter and only libc.so.2 DT_NEEDED | 8/8 |
| Exact MID reference name/kind/COPY-size import matches | 64/64 occurrences |

All eight share the eight direct requirements
`__get_errno_ptr`, `_init_libc`, `atexit`, `errno`, `exit`,
`memcpy`, `memset` and `write`. The existing section-header-independent
SysV dynamic-contract audit verifies the pinned exact 9283251A reference
libc, supports the observed relocation forms, and refuses version/search
path exceptions. These are eight distinct names repeated across eight
binaries, not 64 distinct symbols. The original linker emitted 0x9 directly;
no header editing or relaxation of the architecture gate occurred.

| Optimization | On-disk executable bytes | PT_LOAD memory sum (bytes) |
|---|---:|---:|
| -O0 | 458,985–459,017 | 5,686,244–5,686,276 |
| -O2 | 400,399–400,495 | 5,627,780–5,627,876 |

The PT_LOAD sum includes embedded compressed fixtures and the static
5 MiB arena reservation. It excludes stack, runtime loader, library,
driver, OS and concurrent stock-service overhead, and is not a measurement
of free MID memory. Neither file size nor synthetic timestamps imply FPS.
The optimized file is approximately 12.8% smaller, which is not evidence
of a corresponding speedup.

See [machine-readable native audit and provenance](../evidence/r02aw_native_audit.json).
No vendor binaries, SDK, keys, guest disk or generated native ELF files
are released. The publicly reproducible CI preflight verifies only the
staged sources and manifests; the full Linux regression is separate.
Native compilation and import inspection were performed privately.

## Reproduce (authorized SDK owner)

On a modern host with Python 3 and FFmpeg/libx264:
```sh
bash tools/stage_r02aw_inputs.sh /path/to/pinned/h264bsd /new/staging
```
Transfer the staged public sources and generated fixtures over verified
offline media to the licensed Linux/i386 SDK host. Source its QNX
configuration and use a fresh absolute output path without spaces:
```sh
cd /path/to/staging
QNX_LICENSE_CONFIRMED=1 sh tools/prepare_r02aw_native.sh /new/private/builds
```
Transfer the untouched results back to the modern host; verify MD5 output
manifest and run:
```sh
python3 tools/audit_r02aw_native.py /new/private/builds /private/ref-libc.so.2
```
The script requires all eight files, correct architecture, interpreter,
entry, single-library contract and matching imports. Never execute the
artifacts on a head unit from this recipe. The binaries are test-only.

## Remaining gates

Static compatibility is not proof of native loading, calling conventions,
instruction behavior on the actual unit, runtime graphics ownership or
physical transport. The exact installed ZUSB, spare bench prerequisite,
actual target execution, real frame, measured CPU/RAM/throughput and
authorized phone negotiation remain open. No ZUSB or additional SDK files
were needed for this milestone; the cable and physical gates are unchanged.
