# Roadmap

Status: 2027-01-02. Completion is by evidence, not percentage or predicted dates.

| Gate | Status | Acceptance criterion |
|---|---|---|
| R01 — Offline prototype | Completed | Static sample comparison, portable converter, host tests and 90 test-frame decoder reference comparison |
| R02 — Native SH4 benchmark | In progress (R02Z 12 native compile-only links passed; R02AA recovery diagnostic tests passed; R02AB planning complete; R02AF–AI graphics and loader evidence; R02AJ offline stream receiver; R02AK exact USB stack and controller evidence; R02AL four native USB compile-only links; R02AM 48 reviewed USB callsites and four stock-client dependencies; R02AN 65 name/type matches and stock ownership/server support evidence; R02AO exact first boot filesystem, SH7785 reference CPU and dual-model Linux validation; R02AW eight scheduled native links and R02AX exact provider static review passed; read-only identification and actual native runtime pending) | Confirm installed ZUSB; reproduce a licensed QNX toolchain; compile standalone SH4 executable; benchmark on a spare bench unit |
| R03 — Graphics backend | Planned; blocked by physical prerequisites | Verify layer ownership, pixel layout, camera hand-back and normal GF API operation; display a generated frame on a bench unit |
| R04 — Wired phone transport | Offline preparation (R02AJ–AN); exact USB stack audited, six selected USB imports linked and four stock client dependencies identified; direct USB route and authorized protocol unverified | Lawful protocol implementation and successful connection to a real iPhone; handle disconnects |
| R05 — Input and audio | Planned | Verify controller input, microphone and correctly routed audio; restore original functions |
| R06 — Bench evaluation | Planned | Report measured frame rate, latency, CPU/memory, stability, malformed-stream handling and fail-safe behavior |
| R07 — Installation and recovery | Planned | Demonstrate recovery and rollback on a spare unit before considering on-car testing |

## Current blockers

- Actual installed head-unit ZUSB and build are not yet known. Reference images are **not** confirmed matches.
- Legacy QNX compiler now runs inside the private Debian i386 VM. The current modern host still rejects direct static i386 ELF execution. Online SDK activation status is not verified.
- Four isolated SH4 emulation cases passed on the exact MID GF library. Native QNX clients link through a build-only stand-in and match all five imports against the exact reference. Direct link to the processed reference library failed; complete graphics ABI, runtime loading, layer ownership and camera hand-back remain unverified.
- The R02S/R02T wrapper harness verified eight restricted cases on both the fingerprinted same-revision HIGH equivalent and the exact MID reference; full successful hardware/driver call paths remain unverified. The padded RAM-only renderer passed all 120 host and 120 strict SH4 Linux frame executions. Four native QNX compile-only SH4 mock executables linked and matched all 32 reference libc checks; none ran on QNX. The mock does not attach a real GF surface or prove atomic publication on the car.
- R02U caller-side probes and static call-site review strengthen the candidate GF contract, but real buffer allocation/pitch, hardware completion, layer ownership and recovery are still unverified. A failed layer update clears pending state; independent state reconciliation is required.
- R02V confirms that the layer query combines service state with staged local fields, and layer-specific creation can forward invalid counts and mixed-display identifiers to the synthetic allocation service. A new abstract guard refuses unsafe local requests and requires independent evidence; real evidence sources, mapping, lifetime, ownership and recovery are unresolved.
- R02W selected wrapper paths show that returned pitch/address and cleanup status do not establish mapping bounds or lifetime. RAM-only memory policy and full-size test pattern have passed, but native mapping/ownership/cache completion and actual hand-back remain unverified.
- R02X shows local attachment and cleanup are not proof of service ownership or release; a raw state IPC and vsync status do not prove committed scanout or frame-specific completion. An offline hand-back policy now rejects unresolved or mismatched evidence, but no trusted hardware observation/lease adapter exists. Both new QNX links are 0x8 SH3E, not strict 0x9 SH4.
- R02Y joins the decoder, RAM renderer and two guards in a one-shot transaction; update errors after simulated mutation block without further actions, and retirement requires independent modeled original-state, cache and release evidence. Its serialized evidence/lease model cannot authenticate or guarantee real device ownership; continuous scanout and actual recovery are not implemented.
- Software H.264 decoding may be too slow on the SH4 CPU. No target FPS can be stated yet.
- Real iPhone transport, codec negotiation and authorization are unimplemented.

## R02 definition of done

- [x] Prepare standalone benchmark source and validate both kernels on host; see [R02A results](docs/R02_PROGRESS.md).
- [x] Prepare SH4 build recipe and test static ELF validation with synthetic fixtures.
- [x] Validate scratch-band renderer and decode fixture parity on host; see [R02B results](docs/R02B_PROGRESS.md).
- [x] Confirm independent i386 execution blocker and add host preflight plus target ABI smoke source.
- [x] Host-test abstract staging transaction, cancellation and recovery-required latch.
- [x] Cross-compile and link portable source as base SH4 Linux ELF (not QNX ABI).
- [x] Pass unoptimized emulated base SH4 correctness smoke (24,576 pixels and staging failure).
- [x] Pin the decoder source blobs and correct observed signed-shift undefined behavior; retain upstream attribution.
- [x] Pass default optimized (-O2) Linux SH4 smoke on an alternate toolchain (GCC 14).
- [x] Isolate the legacy failure to the build-toolchain side by running both exact ELFs under both emulator versions.
- [x] Run the decoder-to-render test on emulated SH4, not only renderer smoke; all three paths passed. See [R02E results](docs/R02E_PROGRESS.md).
- [x] Verify the integrated decoder with a 4 MiB bounded test heap and low-memory band mode with a 3 MiB bounded test heap.
- [x] Integrate decoded-frame lifecycle with transactional staging mock, including drops, cancellation, timing-epoch reset and timing instrumentation (R02F). See [R02F results](docs/R02F_PROGRESS.md).
- [x] Boot private legacy Debian i386 VM, validate subprocess execution and launch the original SDK installer; see [R02J](docs/R02J_PROGRESS.md).
- [x] Verify direct i386 emulator and legacy dynamic loader with independent probes; see [R02I](docs/R02I_PROGRESS.md).
- [x] Recover legacy Debian i386 runtime locally and verify direct dependencies for two sampled SDK host tools; see [R02H](docs/R02H_PROGRESS.md).
- [x] Prepare native QNX benchmark integration of validated scheduler/presenter with real clock and compile-only recipe; see [R02G](docs/R02G_PROGRESS.md).
- [x] Install the authorized SDK on the isolated i386 VM and verify native compiler; see [R02K](docs/R02K_PROGRESS.md).
- [x] Verify original QNX compiler execution and document SH3E vs SH4 ELF subtype evidence; note that target execution remains untested.
- [ ] Capture read-only identification and UIF for the intended unit; redact VIN and other identifiers in public logs.
- [x] Establish isolated toolchain and toolchain provenance (R02J/R02K).
- [x] Compile and link standalone benchmark at -O0 and -O2; independently verify ELF and dynamic dependencies; publish digest evidence only.
- [x] Verify reference libc dynamic symbol kinds, hash lookups and COPY object sizes across all eight binaries; see [R02L](docs/R02L_PROGRESS.md).
- [x] Test reduced full-surface and digest-only memory profiles against two synthetic oracles, link ten optimized QNX SH4 variants and recheck reference imports (R02M).
- [x] Audit direct GF/FFB/FPGA dependencies and compare SDK exports; identify the missing base-SDK FFB function (R02N).
- [x] Install Core OS 6.3.2A in isolation, rebuild ten profiles and recheck libc and graphics imports (R02O).
- [x] Inventory additional reference inputs and screen a reconstructed GF header with 32-bit host layout checks (R02P).
- [x] Cross-check new header candidates against the reference and run an isolated GF leaf-function probe on SH4 user emulation (R02Q).
- [x] Compile narrow GF surface-information declarations with native QNX 6.3.2A; correct compiler alignment; match all five imports using a build-only link stand-in at -O0 and -O2; rerun the four isolated leaf cases on the exact MID library (R02R).
- [x] Verify restricted SH4 blit forwarding, sync return, finish error and create rejection paths on the fingerprinted HIGH equivalent; integrate padded two-surface RAM mock with pinned decoder; pass all 120 padded and 120 original host frame executions (R02S).
- [x] Repeat all eight restricted wrapper cases on the exact MID library (R02T).
- [x] Independently exercise the new mock integration on strict base-SH4 Linux and native compile-only QNX, auditing four native binaries against exact reference libc (R02T). See [R02T](docs/R02T_PROGRESS.md).
- [x] Exercise 70 isolated caller-side cases per exact MID and same-revision HIGH reference, including simulated positive surface creation, format mapping, completion and layer staging/update, and resolve sixteen reviewed GF/FPGA static call sites (R02U). See [R02U](docs/R02U_PROGRESS.md).
- [x] Exercise layer-specific surface creation and state-query wrappers (25 cases per exact MID and same-revision HIGH), implement a local guarded graphics policy and pass 78 host and 78 sanitized policy scenarios; build two native QNX compile-only links with 12 matching static libc requirements (R02V). See [R02V](docs/R02V_PROGRESS.md).
- [x] Isolate 77 context, surface, mapping and release cases per exact MID and same-revision HIGH; resolve 19 reviewed static mapping sites, pass 67 optimized/67 sanitized RAM policy scenarios including 384,000 independently checked pixels, and link two strict 0x9 SH4 native compile-only variants with 18 matching libc requirements (R02W). See [R02W](docs/R02W_PROGRESS.md).
- [x] Study isolated caller-side attachment/detachment, multi-layer update, raw state query and vsync (31 cases per reference); implement a project-local synchronization/hand-back policy and pass 1,124 host and sanitized assertions; link two 0x8 native QNX variants with 16 matching libc requirements (R02X). See [R02X](docs/R02X_PROGRESS.md).
- [x] Integrate decoder/RAM renderer, memory-lifetime and synchronization/hand-back policies; pass 51 fault scenarios/37,033 assertions in each of four host runs, and compare all 240 full fixture frame executions (92,160,000 candidate pixels) against independent oracles; additionally verify four strict 0x9 SH4 Linux static emulated executables running 120 frames (46,080,000 candidate pixels), with exact corresponding host digest/outcome parity and successful CI (R02Y). See [R02Y](docs/R02Y_PROGRESS.md).
- [x] Build the integrated pipeline with licensed QNX 6.3.2A: 12/12 native compile-only ELF32 LE SH4 0x9 links, 100/100 matching exact MID reference libc requirement occurrences, host regression repeated. Native execution remains untested (R02Z). See [R02Z](docs/R02Z_PROGRESS.md).
- [x] Review modeled failure/recovery paths and implement a non-mutating diagnostic classifier with specified independent observer proof domains. 30 blocked incident executions, 4,620 assessments (4,596 unresolved), and 32,085 assertions passed per configuration across four CI host and two strict 0x9 SH4 Linux configurations (R02AA). No mutating recovery or hardware observer implemented. See [R02AA](docs/R02AA_PROGRESS.md).
- [x] Prepare read-only identification intake, separate spare-bench review and abort/recovery requirements, runtime/first-frame evidence gates and non-authorizing offline review checker; 38 local and CI tests passed (R02AB). See [R02AB](docs/R02AB_PROGRESS.md). Actual unit identification and every physical validation gate remain open.
- [x] Add project-local synthetic stream reassembly tests and document direct CIC USB route and authorized receiver gates (R02AJ); no actual phone transport. See [R02AJ](docs/R02AJ_PROGRESS.md).
- [x] Independently extract the exact MID compressed reference, verify five USB binaries against HIGH, inventory 53 callable USB exports and match 316 libc requirements across four components (R02AK); direct USB route and runtime remain unresolved. See [R02AK](docs/R02AK_PROGRESS.md).
- [x] Recover original USB SDK header and shared library, link four strict 0x9 SH4 QNX executables at -O0/-O2 across SP3 and Core OS 6.3.2A, match 40/40 static requirements against exact MID providers, and compare the 45 SDK versus 53 MID callable USB exports (R02AL). See [R02AL](docs/R02AL_PROGRESS.md). Actual calling convention compatibility and USB runtime/ownership remain unverified.
- [x] Verify 48 reviewed USB caller-side callsites across 11 equal MID/HIGH regions, compare 36/512-byte query result footprints to SDK layouts and inventory 65 distinct per-object USB JMP_SLOT requirements in four parseable stock MID clients (R02AM). See [R02AM](docs/R02AM_PROGRESS.md). Neither runtime ownership nor physical glovebox routing is established; connect/disconnect can mutate shared state. Keep existing stock services untouched.
- [x] Independently match all 65 stock USB import names/types to unique reference exports, classify attachment/configuration/transfer dependencies, verify both controller entry objects and inspect active enumeration configuration (R02AN). Version resolution, server dispatch, physical routing and real ownership remain unverified. See [R02AN](docs/R02AN_PROGRESS.md).
- [x] Independently decompress first boot image, verify pinned libc/GF and SH7785 startup identifiers, confirm FPGA display reference and expand static USB inventory to both imagefs images (R02AO); require matching full pipeline captures on both QEMU CPU models. See [R02AO](docs/R02AO_PROGRESS.md). A real QNX runtime remains blocked.
- [x] Verify original synthetic RAM-only full-system execution on default SH7751R and explicit SH7785 QEMU 10.0.13 CPU models, confirming unchanged R2D/SM501 board inventory (R02AP). No CIC MID native execution is implied. See [R02AP](docs/R02AP_PROGRESS.md).
- [x] Verify the SH7785 versus R2D serial/timer/DMA map boundary with the paused emulator and inspect authorized SDK media catalog (R02AQ); ten of eleven selected SH7785 resource windows absent on both CPUs, installer archive checksum matches original media manifest. See [R02AQ](docs/R02AQ_PROGRESS.md).
- [x] Verify R02AR synthetic complete-NAL receiver-to-decoder/guarded RAM integration: 32 host/strict SH4 Linux runs, 960 frames, 368,640,000 candidate pixels, all matching independent oracles and direct-input digests/outcomes; 960 logical retirements and zero arena failures/faults. No live transport. See [R02AR](docs/R02AR_PROGRESS.md).
- [x] Verify R02AS interrupted synthetic stream sessions, confirmed cleanup, stale epoch rejection, and clean new-session output across host and strict SH4 Linux: 32 cases, 1,304 frames, 500,736,000 independently checked candidate pixels, 64 confirmed decoder opening/closure pairs, 128 stale rejections and zero arena failures/faults. See [R02AS](docs/R02AS_PROGRESS.md).
- [x] Verify longer deterministic synthetic session sequences (R02AT): 272 session pairs, 8,096 frames, 3,108,864,000 candidate pixels, fixed warmed-up arena and zero retained private allocations across all four configurations. See [R02AT](docs/R02AT_PROGRESS.md).
- [x] Implement bounded metadata scheduling/input credit, priority/age and confirmed-closure policy; locally verify 13,659 events and 109,295 assertions per configuration across six directed and eight synthetic workload traces (R02AU). Dedicated CI verifies both strict SH4 Linux CPU modes and trace parity. Severe overload remains an explicit negative result; no real transport, target throughput or payload storage. See [R02AU](docs/R02AU_PROGRESS.md).
- [x] Implement explicitly owned single-slot waiting-frame storage and scheduling integration with trusted synthetic decoder and guarded RAM presenter (R02AV); dedicated CI verifies actual private test arena accounting, independent candidate output/closure and no retained borrowed pointers. See [R02AV](docs/R02AV_PROGRESS.md) and PR verification evidence. Runtime remains serialized and RAM-only.
- [x] Native compile-only integration of R02AV on licensed QNX SP3 plus Core OS 6.3.2A (R02AW): all eight profiles at -O0/-O2 linked, strict 0x9 SH4, 64/64 exact reference libc requirement occurrences and 8/8 entry/loader checks. See [R02AW](docs/R02AW_PROGRESS.md). No native runtime or GF/USB device access.
- [x] Independently recheck the exact reference libc/loader mapping and its own relocation inventory (R02AX): 8/8 required exports, 1,592 unique aligned writable destinations and 51 synthetic/import regression tests; no native client bytes rechecked or runtime bindings observed. See [R02AX](docs/R02AX_PROGRESS.md).
- [ ] Establish an authorized QNX SH7785 guest environment with a verified matching machine model, or separately validate a spare bench unit; R2D is not a verified CIC MID model.
- [ ] Obtain the owner's read-only ZUSB/ECU identification, then separately identify a suitable spare bench unit; independently review reference fingerprints, baseline, recovery and native artifact prerequisites before any separately approved native runtime attempt.
- [ ] Establish complete signatures, physical mapping/link-time compatibility, real ownership, frame completion, independent readback, reference loader operation and safe hand-back. Original TDK and patch remain useful for the unresolved native GF ABI/link path; they are not required for read-only identification.
- [ ] Verify actual target ABI, endianness, memory footprint and reproducible output on trusted synthetic media.
- [ ] Measure actual target decode and conversion throughput on a spare bench head unit.
- [ ] Publish benchmark conditions, failure cases and conclusions, including any negative results.

The ZUSB is deferred for offline work, but remains a hard target-validation gate. R02 does not modify HmiMain or flash firmware. If feasibility is disproven, record that result instead of promising CarPlay.
