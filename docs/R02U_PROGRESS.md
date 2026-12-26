# R02U — Exact MID GF transactions and FPGA call-path evidence

Date: 2026-12-26. Offline research only; not flashable. This checkpoint does not
attach a GF device, allocate a real graphics buffer, run a QNX target binary,
or modify a head unit. It builds on R02R–R02T, using the supplied MID 9283251A
reference and same-revision HIGH 9283422A comparison.

## Reproducible caller-side matrix

The fingerprint-gated harness checks selected function extents and call targets
against each local reference, relocates external calls to synthetic recording
shims, and executes those selected original SH4 function bodies in temporary
Linux SH4 user-mode ELF fixtures with separate executable and writable
segments. The real internal format predicate also runs in the isolated fixture.
QEMU 7.2.22 was used. No original library or temporary executable is distributed.
The synthetic service returns and object memory are deliberately not proof of
QNX IPC behavior, a supported ABI, or graphics driver behavior.

| Function | Exact MID | Same-revision HIGH |
|---|---:|---:|
| gf_surface_create | 11/11 | 11/11 |
| gf_draw_finish | 6/6 | 6/6 |
| gf_layer_choose_format | 9/9 | 9/9 |
| _gf_get_disp_format | 35/35 | 35/35 |
| gf_layer_set_surfaces | 5/5 | 5/5 |
| gf_layer_update | 4/4 | 4/4 |
| Total | 70/70 | 70/70 |

The case counts include deliberately failing inputs and synthetic service
failures. Passing means that the expected call sequence, outputs, state and
return values matched, not that each request succeeded. Observations match
across both reference libraries.

### Surface creation and format

- Five simulated positive allocation cases publish the output only after the
  format/core lookup, local allocation, service allocation and initialization
  path succeeds. Six negative cases retain the caller's output canary.
  Service allocation failure frees the local object. Initialization failure
  calls the service free and local free before error reporting.
- A strict flag rejects failed core lookup; an optional lookup path clears
  synthetic callback outputs and continues. Stack arguments, flags and
  width/height forwarding were tested. Numeric allocation flag translations
  and normalized format words were observed, not promoted to official ABI
  enum declarations.
- The private format conversion leaf recognized 25 numeric inputs, rejected
  four invalid ones, and was checked with six null-output permutations.
  For example, inputs 0x1510, 0x1610 and 0x1710 produce the same two
  output words (0x10000002 and 1). These are software mappings, not 25
  verified physical framebuffer formats. Actual allocation mapping,
  pixel order, pitch, alignment, cache coherency and buffer extent remain
  unverified on the driver.

### Draw completion and layer transactions

- In the fixture, draw finish dispatches callbacks under a negative synthetic
  lock word. The no-lock path returns 11. The wrapper can return zero even
  when synthetic completion callbacks report -37. A zero result must not be
  treated as proof of a completed frame or DMA fence.
- Layer-format choice uses a synthetic finite query list with the original
  internal predicate. It respects output capacity, returns no selections
  for the tested empty requirements, and accepts an unrecognized requirement
  type (99). The test expectation was corrected from an initially assumed
  rejection; a client must validate requirements independently.
- Layer-surface staging with count zero still stages one element from a
  valid synthetic array; count five clamps to four. The invalid-format case
  preserves staged state. The future backend must explicitly reject zero
  and out-of-range counts; this is not a null-pointer or bounds guarantee.
- Layer update with no pending state returns success without a service call.
  A pending update forwards the synthetic request and clears its pending word
  on both success and failure. Failure therefore requires a recovery-required
  latch and independent state reconciliation, not a blind repeat of commit.
  This is caller-side evidence; actual display ownership and recovery are
  still unresolved.

## Static FPGA review

The original private MID GF, FPGA, FFB and libc references were fingerprinted.
Seven reviewed GF and nine reviewed FPGA call sites were independently
resolved to local symbols or relocation targets. The GF draw path has
context update/error and format handling calls; the GF layer-state query
references the service query. FPGA core blit paths reference source,
destination and alpha-surface setters; reviewed copy, blend and fill functions
call the local command-queue function. The direct FPGA-import audit gives
85 uniquely named providers and three ambiguous compiler helper names:
__fpscr_values, __sdivsi3_i4 and __udivsi3_i4. The reference FFB library
provides ffb_ctx_blend_pixels. See the recorded symbol-level evidence.

This is stronger than finding a driver by filename, but it does not prove
that the GF callback table is connected to these specific implementations
on the installed head unit. No FPGA commands were submitted; no register
access, completion fence, actual frame transfer or target FPS was measured.

## Public reproducibility

The new public tools require Python 3. Existing tools in this repository
provide the ELF parser and fixture primitives.

    python3 -B tests/test_probe_gf_transactions.py
    python3 -B tests/test_probe_gf_wrappers.py

Eleven new public-only envelope tests and four preexisting wrapper regression
tests passed locally. These tests validate the harness, not the private
reference cases. The original reference case matrices require authorized,
locally obtained reference samples and QEMU SH4 user emulation:

    python3 -B tools/probe_gf_transactions.py /private/libgf.so.1 --qemu qemu-sh4
    python3 -B tools/audit_mid_fpga_paths.py /private/libgf.so.1 /private/devg-fpga.so /private/libffb.so.2 /private/ref-libc.so.2

- [Exact MID transaction results](../evidence/r02u_mid_gf_transactions.json)
- [Same-revision HIGH transaction results](../evidence/r02u_high_gf_transactions.json)
- [Static FPGA call-path results](../evidence/r02u_fpga_static_paths.json)

Only original fixture/audit code, derived numeric observations and digests
are published. No original headers, firmware, SDK, credentials, executable
fixtures or third-party binaries are included.

## Next gate — R02V

Extend the guarded API contract using these observations: independently
validate formats, geometry, counts and capacity; separate staging from
publication; latch uncertain update/completion state and require explicit
recovery. Study layer-specific surface creation, context creation, layer
state query and returned-layout ownership before implementing a real backend.
The original Advanced Graphics TDK 2.0.0 and Graphics Core Patch 331 would
still help resolve official declarations and link-time compatibility.
They are not mandatory for the next restricted offline investigations.
Actual device loading, ownership, camera hand-back, format/pitch negotiation,
benchmarking, and iPhone transport remain hard gates. Read-only ZUSB and
bench hardware are deferred until required for target validation.
