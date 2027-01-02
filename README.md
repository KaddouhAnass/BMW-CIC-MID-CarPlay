# BMW CIC MID — Native CarPlay feasibility research

An independent, owner-led investigation of software-only phone projection for BMW CIC MID / Business navigation. Not affiliated with BMW, Apple or the upstream CIC HIGH project.

**Current status (2027-01-02) — R02BB evaluates optional portable C99 bit-reader fast paths with 1,440 local exact frames and over 10 million local cursor advances, retaining baseline behavior at boundaries. A private QNX compiler probe is staged as a recipe, not executed; SH4 comparisons are in CI. R02BA compares opt-in decoder compiler candidates (-O3 and LTO) against unchanged -O2 behavior: 2,160 local exact frame comparisons and identical allocation traces, with SH4 comparisons in CI. Native compiler compatibility, target speed and real phone support remain unverified. R02AZ instruments decoder allocation sites and measures valid 1/2/3 reference-frame streams: 720 local host exact-frame comparisons and ~1.10 MiB less modeled reserve with one reference versus three. SH4 validation is defined in CI; no target runtime or phone support is demonstrated. R02AY measures pressure in the prior scheduled arena (95.37% reserved on strict SH4 Linux) and adds an opt-in immutable LUT renderer candidate, not a native runtime build. R02AW linked eight native QNX SH4 test executables (64/64 matching reference requirements); R02AX checked the exact reference libc provider: eight required exports and 1,592 self-relocation destinations satisfy the restricted static mapping contract. Native client bytes were not rechecked in R02AX and runtime bindings remain unverified. R02AF recovered an authentic QNX Graphics patch; R02AG linked native SH4 graphics probes; R02AH and R02AI checked helper/provider and loader placement evidence offline. R02AJ adds a bounded synthetic stream receiver. R02AK independently decompresses the exact MID reference and confirms five USB binary pairs with HIGH differ only in physical load addresses, with 53 callable USB exports and 316 matching libc import requirements across four components. R02AL uses the original licensed USB header and library: four genuine SH4 native compile-only links, 40/40 unique static requirements matched against exact MID references, and 45 shared callable USB names (eight more in MID). R02AM verifies 48 selected static call sites in 11 identical MID/HIGH regions, matching query-write footprints (36 and 512 bytes), and 65 USB import relocations across four stock MID clients including CicMidNavSecond. Connect/disconnect are not read-only operations. R02AN matches all 65 stock USB import names/types to unique reference exports, classifies attachment/reset/transfer dependencies, confirms a 36-byte exported driver-entry object in each controller module and inventories active legacy media configuration. R02AO independently decodes the first MID boot image (204 LZO blocks), confirms its SH7785 (SH4A) startup target, FPGA16/800x480 ARGB1555 display configuration and seven FPGA driver exports. The R02Y Linux emulation suite now requires identical oracle-verified captures on sh7750r and sh7785. R02AP confirms original RAM-only full-system execution on SH7751R and SH7785 CPU models, with the same R2D/SM501 machine inventory (not a CIC MID board). R02AQ measures the specific emulator limitation: ten of eleven selected SH7785 peripheral resource windows are absent with both R2D CPU choices. R02AR integrates the synthetic NAL receiver and guarded decode/RAM pipeline, independently comparing 368,640,000 active candidate pixels across 960 frame executions with direct-input parity. Dynamic version resolution, direct routing, actual stock ownership and authorized receiver requirements remain open. Actual installed ZUSB, native QNX execution, graphics ownership, first real frame, target performance and iPhone connectivity remain unverified. No installable CarPlay or vehicle firmware is released.**

The immediate goal is to establish whether a software video decoder and the MID graphics subsystem can produce usable frames on the existing head unit. The project is not a CarPlay implementation yet. No target FPS, phone connection, or installable firmware has been demonstrated.

- [Project launch and community collaboration](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/issues/1)
- [Development issues](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/issues)
- [Roadmap and acceptance gates](ROADMAP.md)
- [R02A progress and benchmark results](docs/R02_PROGRESS.md)
- [R02B low-memory rendering and toolchain preflight](docs/R02B_PROGRESS.md)
- [R02C staging-surface and SH4 architecture check](docs/R02C_PROGRESS.md)
- [R02D reliability and reproducibility](docs/R02D_PROGRESS.md)
- [R02E integrated decoder/renderer](docs/R02E_PROGRESS.md)
- [R02F frame lifecycle and transactional staging](docs/R02F_PROGRESS.md)
- [R02G native QNX benchmark preparation](docs/R02G_PROGRESS.md)
- [R02H legacy Linux runtime recovery](docs/R02H_PROGRESS.md)
- [R02I legacy i386 emulation](docs/R02I_PROGRESS.md)
- [R02J private full-system Debian VM and installer](docs/R02J_PROGRESS.md)
- [R02K native QNX compile-only milestone](docs/R02K_PROGRESS.md)
- [R02L reference firmware dynamic-contract audit](docs/R02L_PROGRESS.md)
- [R02M bounded playback profiles and graphics evidence](docs/R02M_PROGRESS.md)
- [R02N graphics ABI audit and upgrade preflight](docs/R02N_PROGRESS.md)
- [R02O upgraded SH4 builds and SDK comparison](docs/R02O_PROGRESS.md)
- [R02P graphics header candidates and reference inventory](docs/R02P_PROGRESS.md)
- [R02Q graphics header comparison and SH4 leaf-function probe](docs/R02Q_PROGRESS.md)
- [R02R native GF link-contract tests](docs/R02R_PROGRESS.md)
- [R02S isolated wrapper and padded mock renderer tests](docs/R02S_PROGRESS.md)
- [R02T exact MID wrapper, strict SH4 and native mock build](docs/R02T_PROGRESS.md)
- [R02U exact MID transaction and FPGA path evidence](docs/R02U_PROGRESS.md)
- [R02V layer-specific contract and guarded policy](docs/R02V_PROGRESS.md)
- [R02W context, mapping and buffer lifetime](docs/R02W_PROGRESS.md)
- [R02X synchronization, layer ownership and hand-back](docs/R02X_PROGRESS.md)
- [R02Y integrated guarded decoder/RAM pipeline](docs/R02Y_PROGRESS.md)
- [R02Z native QNX compiler and libc audit](docs/R02Z_PROGRESS.md)
- [R02AA read-only recovery diagnostic policy](docs/R02AA_PROGRESS.md)
- [R02AB read-only identity intake and spare-bench review plan](docs/R02AB_PROGRESS.md)
- [R02AF genuine graphics patch investigation](docs/R02AF_PATCH841_VERIFIED.md)
- [R02AG native graphics link probes](docs/R02AG_PROGRESS.md)
- [R02AH startup helper binding comparison](docs/R02AH_PROGRESS.md)
- [R02AI loader provenance and runtime binding evidence](docs/R02AI_PROGRESS.md)
- [R02AJ USB path and bounded offline stream receiver](docs/R02AJ_PROGRESS.md)
- [R02AK exact MID USB host stack and controller driver audit](docs/R02AK_PROGRESS.md)
- [R02AL genuine USB SDK header and native link contract](docs/R02AL_PROGRESS.md)
- [R02AM static USB caller contract and stock-client inventory](docs/R02AM_PROGRESS.md)
- [R02AN static USB ownership and server-side support](docs/R02AN_PROGRESS.md)
- [R02AO exact boot filesystem and CPU-model validation](docs/R02AO_PROGRESS.md)
- [FPGA / graphics feasibility study](docs/FPGA_ACCELERATION.md)
- [How to help and reproduce findings](CONTRIBUTING.md)
- [Static comparison evidence](evidence/firmware_comparison.json)
- [Host conversion test log](evidence/host_test.log)
- [Host decoder test log](evidence/decoder_test.log)
- Related upstream discussion: https://github.com/wdijahah/bmw-cic-mmi/issues/40


**NOT FLASHABLE. This archive contains no firmware, installer, device-writing code,
Apple authentication material, proprietary BMW binaries, or QNX SDK files.**
It is a development checkpoint for an owner-authorized CIC MID investigation.
Do NOT put it on a vehicle USB port or attempt to install it.

## 1. Findings from the supplied firmware

Both CIC HIGH packages were independently unpacked from the user's ZIP.
The reference MID package was extracted earlier.

| Sample | HMI release | Build | Source revision |
|---|---|---:|---|
| 9283251A.0pb (MID) | B1107-501-1123L | 27 | 66473 |
| 9283422A.0pb (HIGH) | B1107-501-1123L | 32 | 66473 |
| 9283426A.0pb (HIGH) | B1203-490-1143A | 72 | 66393 |

The first two HmiMain images share the exact source revision, but are not
the same executable. MID has 16,624 named dynamic symbols (including imports).
16,614 of those names also occur in the same-revision HIGH build (99.94%).
This is a symbol-name overlap, not a claim of binary or runtime equivalence.

For five libraries, the full byte comparison showed equal file lengths
and differences only in ELF program-header physical load addresses:

| Shared component | Different bytes |
|---|---:|
| libgf.so.1 | 2 |
| dspipc-dra300.so | 4 |
| libdspipc.so | 6 |
| io-usb | 2 |
| libusbdi.so.2 | 6 |

This is much stronger than merely finding similarly named components.
The graphics framework, audio IPC driver and USB host software are the
same code in the samples after accounting for those physical load addresses.
It does NOT prove that the downstream FPGA driver, physical USB wiring,
DRA300 DSP firmware, audio source routing, or driver instance is identical.

MID starts a DRA300 driver targeting the Harman/Becker Xilinx PCI device
10EE:7538; HIGH targets 10EE:7534 and separately starts the DM642 video DSP.
The HIGH root image includes the DM642 driver and video writer; the MID
boot configuration does not start a DM642 and those components are absent
from the extracted MID images. Generic DM642 strings in shared binaries
are not evidence of active hardware. The full physical board of the user's
car has not been inspected.

MID display config: 800x480, 60 Hz, ARGB1555, FPGA16, blitter=1, vlayers=3.
HIGH 800x480 config: ARGB8888, Carmine driver, separate video/capture path.
The MID bitstream's IDCODE targets Xilinx Spartan-3E XC3S1600E.
This is the supplied firmware's target, not verification of the user's board.

## 2. HMI profile progress

The full upstream AA fingerprint set resolved all 47 entries in the MID
image. The CP-only scan resolved 22 of 24 directly; the remaining two
were resolved as static candidates using the larger AA anchor set and
the known relative instruction positions in the same-revision HIGH.
All 24 masked signatures were checked against both images.
The same-revision HIGH profile generator resolves the upstream base addresses
with zero data shift. The MID layer-manager vtable slots 14 and 15 resolve to
the mapped functions, and slot 18 has matching relative placement to slot 0.
Optional skip-key hooks resolved using named vtables and a getter signature.

**Important:** the camera/layer ownership counter is not semantically
verified. The naive data shift points into unrelated animation layout data.
A candidate with the same placement near named RTTI/vtable objects is
recorded only for investigation, not as a confirmed variable. The proxy
member offsets, displayable IDs, safe layer ownership and camera hand-back
remain unresolved. Accordingly, NO profile patch is emitted or enabled.

Machine-readable static research evidence, including SHA-256 hashes and
candidate addresses, is in evidence/firmware_comparison.json.
It is deliberately not an upstream-compatible configuration file.

## 3. Working offline video prototype

The portable C module converts limited-range, 8-bit planar YUV420P to
little-endian ARGB1555 with opaque alpha, using BT.601 or BT.709 coefficients.
It handles separate pitch/size for each plane and destination and rejects
odd sizes, unsupported matrix values and insufficient footprints.
It performs no allocation, device access or hardware writes.
Buffer overlap is not supported. Calling code must own all buffers.

The supplied MID configuration uses ARGB1555; whether the intended display
layer accepts this layout, whether a hardware YUV path is faster, and
whether the display manager permits safe surface ownership need target probes.

Two independent host tests were completed:

- FFmpeg constrained-baseline generated H.264 test stream, 800x480 at
  30 fps, 90 frames. All 90 frames converted; a frame is 768,000 bytes.
- h264bsd portable C decoder at commit
  42bcb5d753ad86d84903354bf3c68423c28adb7b.
  All 90 decoded YUV420P frames were bit-identical to FFmpeg reference.
  The first output frame was converted and saved in the MID pixel format
  during the test.
- Unit tests verified color bars, neutral gray, alpha, little-endian packing,
  independent pitches, and rejection of invalid arguments.
- ASan/UBSan passed the unit tests with leak detection disabled because
  the sandbox runs under ptrace. This does not establish decoder safety.

The tested decoder is a candidate for Constrained Baseline/CAVLC streams.
Actual iPhone codec negotiation, Main/High profiles, full-range input,
cropped dimensions, buffer pressure, SPS/PPS changes, network packet
reassembly, frame dropping and malformed-stream handling are NOT validated.
The offline test adapter accepts only the trusted generated 800x480
Baseline test stream. It is not an untrusted-input decoder service.

Observed host decoder mean 1.303 ms/frame; conversion mean 1.237 ms/frame.
Host CPU: AMD EPYC 9V74 (x86-64). These timings do NOT predict SH4 FPS.
A target benchmark must measure CPU load, decode latency, conversion,
memory transfer, display flip and responsiveness under iDrive load.

At 800x480, tightly packed YUV420P contributes 576,000 bytes/frame;
ARGB1555 contributes 768,000 bytes/frame (23.04 MB/s at 30 fps for
output alone). These are theoretical byte counts, not measured bus speed.

## 4. Run tests on a Linux PC

Requirements: POSIX shell, C compiler, FFmpeg with libx264, ffprobe, Python 3
(for the independent decoder test), Git (if fetching dependency).
No BMW/QNX firmware or Apple credentials are necessary for host tests.

    ./run_host_tests.sh

For the standalone candidate decoder test:
Obtain https://github.com/oneam/h264bsd from its source repository
and check out commit 42bcb5d753ad86d84903354bf3c68423c28adb7b.
Then supply the absolute directory path:

    ./run_decoder_test.sh /absolute/path/to/h264bsd

The external project is Apache-2.0 (AOSP-derived decoder) and MIT
(additional wrapper code). The dependency's full source is not redistributed here; the upstream notices
and Apache-2.0 text are retained in [third_party/h264bsd](third_party/h264bsd/README.md).
R02D verifies all 55 source blobs at build time. Tests default to the local
seven-site signed-shift correction. Use H264BSD_MODE=upstream for the
unmodified reference. Full offline regression:

    ./run_r02d_host_tests.sh /absolute/path/to/h264bsd
The original h264bsd library is a candidate, not a security-audited
production decoder.

## 5. QNX cross-compilation status

The supplied QNX Momentics 6.3.0 SP3 Linux ISO contained the 6.3.2A
Core OS and GNU SH toolchain. The main JAR checksum matched the ISO's
checksum manifest. Payloads were unpacked for analysis and individually
matched their index MD5 values. These checks validate consistency, not
publisher authenticity or the user's license. Only use SDK resources
under a valid license. The SDK is not bundled or redistributed.

The licensed 32-bit Linux compiler ran in an isolated Debian VM. After the
Core OS upgrade, all ten benchmarks rebuilt with the same import contracts.
The reference GF library exports candidate surface and layer functions.
A privately supplied reconstructed GF header passed ten layout assertions
on a 32-bit i386 host in R02P. It is incomplete and has not been built
with the SH4 toolchain or validated against the MID ABI. An original,
authorized GF header set and matching link library would help; the
existing MID reference runtime is also a candidate private link provider.
The SDK FFB helper still lacks one function used by the reference FPGA
driver, which the reference FFB runtime already exports.
In R02Q, four SH4 user-emulation tests resolved the surface-information
return and output offsets. Two new candidate headers have incompatible
aspects and need individual declaration review. See
[R02O](docs/R02O_PROGRESS.md), [R02P](docs/R02P_PROGRESS.md) and
[R02Q](docs/R02Q_PROGRESS.md).

In R02R the licensed QNX environment was recovered, and the narrow graphics
contract passed native SH compilation. A 64-bit member causes 72-byte tail
padding on the compiler; the corrected test storage uses two 32-bit words.
Direct linking to the processed MID runtime was rejected because its useful
link-time sections were absent. A build-only stand-in enabled a native client
with the expected GF relocation; all five requirements matched the exact
MID libraries at both optimization levels. The stand-in is never a runtime
provider. Advanced Graphics TDK and Graphics Core Patch 331 are not blockers
for the next offline checks, but authorized original graphics development
files remain valuable. See [R02R](docs/R02R_PROGRESS.md).

R02S extends the reference evidence with restricted SH4 wrapper-path probes
and integrates a pitch-aware RAM-only mock with the pinned decoder. Two
different padded pitches are modeled; finish, sync and publish are simulated
checkpoints with failure handling, not actual GF hardware operations. All
120 host frame executions and original-regression outputs passed. See
[R02S](docs/R02S_PROGRESS.md). R02T repeats the eight restricted cases on
the exact MID reference (all passed); a corrected public CI run verifies
120 further frame executions on strict base-SH4 Linux emulation. The
licensed QNX 6.3.2A compile-only mock matrix links four SH4 clients with
only libc, and all 32 static exact-reference import checks passed. None
of the QNX binaries ran. See [R02T](docs/R02T_PROGRESS.md).

R02U exercises 70 isolated caller-side cases per reference, including
simulated positive surface creation, format mappings, completion callbacks,
layer selection and update failure. The observed wrapper behavior requires
strict independent validation and a recovery-required latch: a successful
finish return is not proof of completed transfer, and failed update clears
pending state. Sixteen reviewed static GF/FPGA call sites were resolved;
no real driver dispatch, allocation, physical pitch or layer ownership was
verified. See [R02U](docs/R02U_PROGRESS.md).

R02V adds 25 isolated layer-specific allocation and state-query cases per
reference and a project-local guarded policy, with 78 host scenarios.
The wrapper can forward zero/negative counts and mixed-display requests;
the state query overlays pending local fields on service data. Independent
ownership, completion and readback evidence is therefore required. The guard
rejects unsupported local requests and latches recovery on uncertain updates.
It is not a native GF adapter. Two QNX compile-only links carry 0x8 SH3E,
not strict 0x9 SH4, and match their six reference-libc imports each. See
[R02V](docs/R02V_PROGRESS.md).

R02W isolates eleven context, surface and mapping routines in 77 cases per
reference, and verifies 19 reviewed static mapping sites. Selected wrapper
paths can report problematic geometry, pitch, adjusted address and cleanup
status. Original project-local memory policy validates full padded extents,
checks generation and disjoint RAM, and requires confirmed unbinding/release.
All 384,000 pixels in a generated 800x480 RAM frame matched independent
checks; front, padding and canaries stayed intact. Native compile-only
QNX tests link as strict 0x9 SH4. No device mapping, real frame display or
native execution is demonstrated. See [R02W](docs/R02W_PROGRESS.md).

R02X isolates layer attachment/detachment, multi-layer update, raw state
IPC and vsync wrappers in 31 cases per reference. Selected paths can
attach locally without a service call or clean up locally after a service
failure. Vsync success does not identify a candidate frame, and raw state
IPC is not proven to reflect committed hardware state. The standalone
hand-back policy requires matching layer/lease/frame/generation and fresh
independent observations; it blocks on unresolved updates, lost ownership
or mismatches. Both native compile-only links carry 0x8, not strict 0x9.
See [R02X](docs/R02X_PROGRESS.md).

R02Y combines the three validated offline components via a one-shot
RAM transaction coordinator. It distinguishes authorization, service
result, independent confirmation, restoration, unbinding and release;
uncertain updates (including an error after simulated publication) block
rather than assuming the front is unchanged. Each fixture frame uses a
new modeled lease only after complete retirement. Tests compare 240
host frame executions against FFmpeg/scalar oracles and check both padded
surfaces and the bounded arena. CI repeats the host results and passes 120
strict 0x9 SH4 Linux emulated frame executions with matching digests. This
is not a continuous scanout backend or a native QNX runtime test.
See [R02Y](docs/R02Y_PROGRESS.md).

R02Z rebuilds the complete guarded RAM integration in the authorized
offline QNX 6.3.2A SDK. All four unit-model and eight decoder/integration
executables link and independently report ELF32 little-endian SuperH
0x9 (SH4), with the QNX interpreter and only libc.so.2 as a direct
dependency. All 100 exact-reference import requirement occurrences
match the private MID libc (including COPY sizes); the host regression
passes again. No native executable was run on a QNX SH runtime or head
unit. See [R02Z](docs/R02Z_PROGRESS.md).

R02AA adds a separate read-only diagnostic classifier for blocked RAM
transactions, not a recovery backend. It distinguishes sampled baseline
bound/unbound/released and candidate-visible states using two coherent,
post-barrier observations and eight independently required proof domains.
Unresolved or inconsistent evidence is rejected; no result authorizes
retry, release, restore, or restart. All 30 blocked incident scenarios,
4,620 assessment calls (4,596 unresolved), and 32,085 assertions pass per
configuration across four CI host and two strict 0x9 SH4 Linux runs.
The independent hardware observer remains unimplemented. See
[R02AA](docs/R02AA_PROGRESS.md).

R02AB completes the offline planning deliverable, with 38 successful
local and GitHub Actions tests. A private review-bundle checker rejects
missing/stale/mismatched evidence, differing installed reference hashes,
in-car runtime claims and incomplete prerequisites. It provides only
bookkeeping statuses; even a complete bundle never authorizes hardware,
execution or flashing. The actual blank intake blocks at identity.
See [R02AB](docs/R02AB_PROGRESS.md) and the blank
[intake template](bench/r02ab_intake_template.json).

R02AP verifies a synthetic RAM-only full-system QEMU 10.0.13 test on both the default SH7751R and explicitly selected SH7785 CPU; both wrote the expected two words from initially zero RAM. The R2D board is not the CIC MID board: upstream models SH7751R-era SoC/peripherals and SM501 display, whereas the exact MID reference identifies SH7785 and FPGA16. A CPU override cannot establish board compatibility. See [R02AP](docs/R02AP_PROGRESS.md).

R02AQ checks the original SDK installer archive checksum and verifies 11 SH7785 P4 resource windows against the paused QEMU 10.0.13 R2D memory map on both CPUs. Only TMU0 is mapped; six SCIF, TMU1 and three DMA windows are absent on both. A matching QNX startup and machine model remain unverified. See [R02AQ](docs/R02AQ_PROGRESS.md).

R02AR connects a bounded synthetic one-NAL-record adapter to the guarded R02Y decode/RAM presenter; 32 host/strict SH4 Linux cases execute 960 frames and independently compare 368,640,000 active pixels, with exact corresponding direct-input digest/outcome parity. Bytewise and 64 KiB feed profiles pass, all 960 modeled leases retire and arena failures/faults are zero. No real display or live transport. The original direct fixture path remains intact. See [R02AR](docs/R02AR_PROGRESS.md).

R02AS adds explicit successful completion versus abort, confirmed decoder teardown and monotonic session identities. All 32 synthetic two-session cases passed across optimized/sanitized host and both strict SH4 Linux CPU models: 1,304 frame executions, 500,736,000 independent candidate pixel comparisons, 64 decoder retirement pairs, 128 stale operation rejections and zero arena failures/faults/live bytes after cleanup. No live transport or hardware recovery. See [R02AS](docs/R02AS_PROGRESS.md).

R02AT validates four rounds per configuration in one process/controller/5 MiB arena: 272 confirmed decoder opening/closure pairs, 8,096 frame executions and 3,108,864,000 independently compared active candidate pixels across host and strict SH4 Linux. No arena growth after warm-up, allocation failures, faults or live bytes at cleanup; both SH4 CPU captures match SHA-256 and full summaries. This is not real-time or native target playback. See [R02AT](docs/R02AT_PROGRESS.md).

R02AU implements a metadata-only bounded input-credit and latest-waiting decoded-frame policy with fail-closed priority/age/retirement gates. Optimized and sanitized host traces independently verified 13,659 events and 109,295 C assertions per configuration. Six directed cases and eight workloads returned all 748 decode credits and retired all 221 started candidates; severe simulated overload deliberately rejected most stale candidates. No real transport, decoder integration or actual FPS. See [R02AU](docs/R02AU_PROGRESS.md).

R02AV connects that scheduler to actual trusted synthetic H.264 decoding and the guarded RAM renderer using one explicitly owned 576,000-byte waiting/active YUV slot. The dedicated CI compares all decoded outputs and selected copied candidates to independent references and validates stale-frame, priority, expiry and restart behavior within the same 5 MiB test arena. Presentation and decoding are serialized; no target FPS or native display is established. See [R02AV](docs/R02AV_PROGRESS.md).

R02AW compiles the entire scheduled synthetic decoder / stream session / owned-frame / guarded RAM path with licensed Momentics SP3 plus Core OS 6.3.2A at -O0 and -O2. Eight genuine native ELF32 little-endian 0x9 SH4 links passed independent readelf and exact reference libc checks (64/64 requirements), all with only libc.so.2 and the expected QNX interpreter. Compile-only, no native execution or physical display. See [R02AW](docs/R02AW_PROGRESS.md).

R02AX independently rechecks the exact reference libc/loader provider against the pinned R02AW evidence. Seven required functions are wholly file-backed RX, errno is an aligned writable four-byte object, and all 1,592 relocation destinations are unique, aligned and writable. No native client execution, binding or actual target confirmation. See [R02AX](docs/R02AX_PROGRESS.md).

R02AY records the prior scheduled fixture allocation pressure and compares the opt-in immutable 9 KiB LUT renderer with the existing stack LUT and scalar reference. Exhaustive color parity and independent synthetic scheduler tests protect the candidate; CPU timings are host/emulator only, not actual target FPS. See [R02AY](docs/R02AY_PROGRESS.md).

R02AZ independently replays decoder allocation traces and compares every generated frame with FFmpeg. The 5 MiB arena models six persistent reservations, not total target memory. See [R02AZ](docs/R02AZ_PROGRESS.md).

R02BA compares decoder-only compiler candidates with exact-byte and trace parity, plus informational code-size and CPU measurements. No default or native build change. See [R02BA](docs/R02BA_PROGRESS.md).

R02BB tests plain C99 bit-reader inlining without modern LTO, independently checks boundary behavior, and includes the original private compile-only QNX SDK recipe. Defaults remain unchanged. See [R02BB](docs/R02BB_PROGRESS.md).

R02BC restores the licensed original QNX SDK and compiles four baseline and four R02BB candidate objects with GCC 3.3.5. All eight are ELF32 LE EM_SH ET_REL (actual flags 0x3, not strict SH4 links), with matching symbol sets; the three affected decoder objects grow 42.65%. Keep the candidate opt-in; no native link, execution or timing. See [R02BC](docs/R02BC_PROGRESS.md).

R02BD isolates the R02BB show/flush mappings under the restored original GCC and adds a four-way public regression benchmark. Sixteen compile-only QNX objects pass; the flush-only subset is 21.65% smaller than full inline, yet +11.76% over baseline. No link/runtime or default change. See [R02BD](docs/R02BD_PROGRESS.md).

## 6. Next development gates

1. Obtain the owner's read-only identification (exact displayed head
   unit ZUSB/assembly number and ECU name/variant; hardware/software IDs
   where available). Do not infer installed ZUSB from the analyzed
   package or attempt programming. See [R02AB](docs/R02AB_PROGRESS.md).
2. Separately identify and review a spare bench unit, confirm its actual
   reference file fingerprints via approved non-mutating acquisition,
   review baseline/recovery prerequisites and native loader/test artifact
   requirements. No in-car experiments. Native loader behavior, direct
   GF development linkage, complete ABI, real mapping and independent
   hardware observation remain unverified.
3. Reproduce the exact HMI sample and verify target ABI, endian order,
   decoder memory/CPU usage, private HMI members, counter semantics,
   layer ownership, displayable IDs and camera hand-back on spare bench hardware.
4. Implement and test a MID-only GF display backend with normal layer
   API calls, no Carmine PCI register access, explicit ownership checks,
   and guaranteed hand-back. Abort on any incompatible device/format.
5. Integrate phone negotiation, wired transport, input and audio only
   after the display/decoder gates pass. Confirm lawful MFi implementation
   and real iPhone compatibility. Verify all failure paths, including a
   disconnected phone and restoration of factory functions.
6. Establish recovery and rollback on a spare unit and independently
   validate it before any in-car use.

Sources:
- Upstream project: https://github.com/wdijahah/bmw-cic-mmi
- Candidate portable decoder: https://github.com/oneam/h264bsd
- QNX legacy graphics driver documentation:
  https://www.qnx.com/developers/docs/6.3.0SP3/ddk_en/graphics/writing.html
- Xilinx UG332 (Spartan-3 generation FPGA identification)
- Supplied firmware and SDK archives (not included).
