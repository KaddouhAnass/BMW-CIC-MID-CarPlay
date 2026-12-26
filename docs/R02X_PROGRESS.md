# R02X — layer ownership, completion and restoration contract

2026-12-26. Offline research checkpoint; **not flashable**. No real CIC
head unit, QNX runtime, graphics device, camera path, or iPhone was used.

## Exact-reference wrapper investigation

The authorized private MID GF reference (9283251A, SHA-256
`6434e3742f3fbe524a7a70c0dff40de8f57b8b8ae268b9ed7d97224e190c7f5b`)
and same-revision HIGH reference
(`d963af0f80995cded6a050275b9df06bd1e0f77c56f26bbe177bf7b37a10294a`)
were independently tested in QEMU 7.2.22 SH4 Linux user emulation.
Input fingerprints, individual function extents and call redirections were
checked. The selected original caller-side wrapper code executes in
temporary isolated ELFs, while the service, allocation, mutex, error and
copy-helper paths are recording shims. No original binary bytes are
distributed. These are **synthetic observations**, not real service outcomes.

| Function | Cases per reference | Findings |
| --- | ---: | --- |
| gf_layer_attach | 10 | Flag bit 1 takes a local-only path with no service-attach call. A local handle is not proof of a service-granted layer. Successful service attach followed by mutex failure calls local free/error, without a compensating service detach at this wrapper level. Unlock failure is ignored. |
| gf_layer_detach | 6 | With synthetic service failure, local cleanup still proceeds if locking succeeds. On lock failure the local list remains linked. Bit 1 can skip service detach. Local list removal is not proof of released service resources. |
| gf_layer_update_multi | 7 | Count 0 still reaches the service (a valid first array entry was supplied). Zero pending masks are forwarded. Matching display IDs are checked; mixed IDs are rejected before update. The pending word is cleared even on a synthetic service failure. Counts above the 16-element local arrays and negative counts are intentionally not executed. |
| iod_layer_query_state | 4 | Sends a 16-byte request with selector 37 and a 124-byte reply buffer. Invokes the recorded copy helper on success only. The helper is not executed, so this probe proves invocation/arguments, not a copied payload or hardware readback. |
| gf_display_wait_vsync | 4 | Sends a 12-byte request with selector 33, no reply buffer. Propagates service status. The wrapper does not return a frame or fence identity. |

Total: **31/31 exact MID, 31/31 HIGH**, identical selected function hashes
and observed cases. Keeper evidence: `evidence/r02x_mid_sync_contract.json`
and `evidence/r02x_high_sync_contract.json`.

The raw state IPC is a candidate for further service-side investigation
because R02V established that the public GF state query merges pending
local fields into the service reply. The raw IPC **does not establish**
whether the service reply represents committed hardware registers,
queued software state, or something else. Attachment alone is not an
ownership lease, and vsync alone is not a buffer-specific completion
fence. The private FPGA driver's symbol inventory includes
`fpga_wait_vsync`, `fpga_layer_update_begin`, `fpga_layer_update_end`,
`fpga_layer_query`, `fpga_queue_send_commands`, and
`fpga_core_wait_idle`. Their names do not verify actual dispatch or
semantics; no FPGA instructions were executed.

## Project-local hand-back policy

New `src/mid_gf_sync.{h,c}` is a standalone single-threaded model. Its
identifiers are project-local, never QNX handles or ABI structures.
It requires an independently reconciled baseline, same layer/owner/lease,
monotonic observation sequence, matching complete-state tag and front
surface, and no pending references. Completion is independently bound to
the candidate surface, frame and mapping generation; neither wrapper
success nor vsync is accepted as completion. After authorization and
successful update report, another independent state observation is required
before treating the candidate as visible.

On a priority request, stop submitting. An independently reconciled
visible candidate under the same ownership can authorize restoration of
the baseline; a successful restore return requires matching independent
original-state confirmation. Loss of ownership, unresolved update/draw,
stale/mismatched evidence or error latches the guard blocked; no retry or
mutation of a foreign layer is authorized. Candidate release permission is
one-shot and generation-specific, only after a fresh independent baseline
observation; separate R02W memory/cache/unbind checks are still required.

This model cannot authenticate observations, implement a lease or fence,
guarantee time-of-check/time-of-use exclusion, restore a real layer or
free a real buffer. The baseline and state tags are opaque local values;
their complete-state semantics must be supplied by a validated adapter.
It models one candidate in a single lease, not a repeated streaming loop.
R02Y should integrate this policy with the existing RAM renderer and memory
guard while testing interleaved exception/priority scenarios and explicitly
handling any gaps between the separate guards.

## Tests and native build

| Check | Result |
| --- | --- |
| Isolated MID and HIGH caller-side probes | 31/31 each |
| Host policy tests | 1,124 assertions passed |
| Host ASan/UBSan | same 1,124 assertions passed |
| Prior R02W/R02V public regression | passed (see log) |
| Licensed QNX 6.3.2A QCC native compile-only | -O0 and -O2 linked successfully |
| Exact reference libc audit | 8/8 per link |

The 1,124 count includes setup, transition, fault-injection and latching
assertions, not 1,124 unique runtime cases. Sanitizer leak checking is
disabled for the existing sandbox configuration. The source archive and
individual source MD5 checks matched on transfer to the offline VM. Native
builds used QCC 3.3.5 gcc_ntoshle and -m4. **Both resulting ELF32 LE
SuperH executables carry 0x8 (SH3E), not strict 0x9 (SH4)**, despite
-m4; this is a native target-compatibility gap, carried forward without
relabeling. The reference libc has flags 0x9. Both link against only
libc.so.2, interpreter /usr/lib/ldqnx.so.2; all eight requirements match
the exact reference library, including the COPY object sizes. Neither
binary was executed. Static import matching is not loader/runtime proof.
Only digest/import evidence is published.

## Reproduction

Public Linux host (no SDK or private files):

    bash run_r02x_sync_tests.sh
    bash run_r02w_memory_tests.sh

Private authorized references and QEMU SH4:

    python3 -B tools/probe_gf_sync_contract.py /private/libgf.so.1 --qemu qemu-sh4

Licensed offline SDK only, compile/link:

    sh tools/build_r02x_native_sync.sh /new/private/output

## Next gate

R02Y: integrate decoder/RAM renderer, memory-lifetime policy and
ownership/completion/hand-back model in one simulated transaction and
fault-injection suite. Real graphics evidence sources and backend,
exact target ZUSB, native loader/runtime compatibility, safe recovery,
physical display/priority semantics and first real frame remain open.
No new QNX files are necessary for the next offline integration; the
original TDK/patch remain useful for authorized ABI cross-checking.
