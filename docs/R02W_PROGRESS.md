# R02W — Rendering context, graphics-memory mapping and buffer lifetime

Date: 2026-12-26. Offline feasibility research only. The reference MID
9283251A sample is not yet confirmed to match the installed unit. No GF
device, hardware graphics memory, real QNX graphics service, or phone
was accessed. No firmware or installable component is produced.

## 1. Exact reference evidence

The two fingerprinted private SH4 libraries were tested in temporary Linux
SH4 user-mode fixtures under QEMU 7.2.22. The public harness verifies original
function extents and reviewed call sites before using them. It extends the
RX/RW fixture envelope to accommodate two release routines. For three
global-list paths only, the checked GOT-base literal is relocated to a
synthetic table. All external functions are replaced by recording shims.
No real allocation, IPC, mutex, mapping, unmapping, or free operation is
performed by the reference code. Some callees are not executed; for example,
initialization is synthetic and only selected mapping reply types are exercised.

| Function | MID | Same-revision HIGH |
|---|---:|---:|
| gf_context_create | 5/5 | 5/5 |
| gf_context_free | 6/6 | 6/6 |
| gf_context_set_surface | 12/12 | 12/12 |
| gf_context_unset_surface | 3/3 | 3/3 |
| gf_surface_attach | 12/12 | 12/12 |
| gf_surface_reattach | 6/6 | 6/6 |
| gf_surface_get_info | 9/9 | 9/9 |
| gf_surface_free | 3/3 | 3/3 |
| _gf_surface_free | 3/3 | 3/3 |
| iod_surface_get_by_sid | 13/13 | 13/13 |
| iod_surface_free | 5/5 | 5/5 |
| **Total** | **77/77** | **77/77** |

Both matrices are identical, as are 19 additional reviewed static mapping
call sites. Passing includes deliberately failed or invalid synthetic
requests. It means assertions matched, not that operations succeeded on
hardware. Numeric fields are reference observations, not full vendor
struct declarations or device capabilities.

### Context creation, binding and release

- Creation requests 300 bytes from a synthetic allocator, sets up an
  observed embedded pointer and list linkage, then publishes the context.
  Failure to allocate leaves output unchanged. Synthetic lock/unlock
  failures are not propagated by this wrapper. Real context initialization
  and mutex implementation remain untested.
- Setting a surface rejects a locked context and a missing core pointer.
  A same-surface request can take a no-revalidation fast path. A change
  may request scratch reallocation based on a field-derived multiplier
  times width; this is **not** the mapped pixel capacity. Reallocation
  failure preserves the prior binding. Synthetic success copies cached
  pointers and sets clip extents. Zero geometry or undersized pitch can
  pass the tested wrapper because those fields are not validated there.
- Explicit unsetting of a bound surface clears the reviewed cached context
  fields. Freeing a locked context instead invokes an error callback and
  does not free it. Context-free unlinks a registered item, may free its
  scratch allocation, and can continue when its synthetic lock fails.
- Public surface-free checks the synthetic device lock; failure skips
  release, whereas success unlinks the surface and calls the private free
  helper. The helper may continue freeing local objects even if the
  synthetic service release fails. It clears the primary binding in
  matching contexts, but other cached fields (including a second surface
  field) are left intact. **Explicit unbind and independently confirmed
  lifetime are required before release.** Do not infer successful release
  from a void wrapper or reuse a stale context after reattachment/free.

### Mapping, pitch and returned layout

- Surface attach stores supplied stride/address and geometry. With
  synthetic successful initialization, undersized or negative pitch,
  zero geometry and a null address are stored/published. Certain format
  bits and lookup errors are rejected. This is not proof that the actual
  initializer or driver permits invalid inputs.
- Reattach with no palette can replace these fields without an allocation
  check. The tested palette mismatch/null data path rejects the request.
  A successful palette copy was simulated, not executed. Mapping
  generation must be invalidated on reattach/remap.
- Surface-info returns stored fields and writes 44 output bytes
  (unaligned output also tested); it does not establish the mapped extent
  or validate pitch/geometry/address. The observed flags bit 0x20 is
  cleared when the core pointer is absent. The palette pointer refers
  into the synthetic surface object for a tested indexed format.

The static direct allocator path resolves calls to format lookup, service
messaging, shm_open, lseek, mmap, close, mem_offset64, munmap and malloc.
The attach-by-ID path resolves calls to local allocation, lookup, core
selection, initialization and failure cleanup. These **19 reviewed static
sites** match on both references; neither full function was executed.

The selected shared-mapping type-2 branch of iod_surface_get_by_sid was
exercised with a synthetic service reply and recording shims. No OS
mapping operation was invoked. It requests the length returned by the
synthetic seek, closes the descriptor, and queries a synthetic physical
offset. It can adjust the exposed pixel pointer for alignment while
retaining the original base and mapping length. Aligned and unaligned
physical-offset words were tested, verifying original map length, adjusted
address, returned pitch and geometry. A synthetic one-byte mapping can
still publish an alignment-adjusted pointer beyond that extent; undersized
pitch and zero geometry also pass the selected path. A negative seek
length is forwarded to the synthetic mmap call, which was made to fail.
This does not prove actual mapping success for such inputs.

Failed open/mmap/physical-offset query returns an error; offset query
failure invokes synthetic unmap, but the attempted base remains in the
object. The simulated close return can be ignored. Type 1 reports a flag
without mapping; an unrecognized type can return zero with no mapping
outputs. Type 0, actual shared objects, physical memory, cache coherency
and driver map ownership were not tested. Selected iod_surface_free
forwards original base/length to unmap, frees optional auxiliary memory
and may report a service error after those steps. A simulated unmap error
need not propagate. A successful status is therefore not proof that a
valid mapping or cleanup exists.

## 2. Original RAM-only memory policy

The portable C module mid_gf_memory is separate from the R02V ownership/
update policy. It uses project-local keys and owner-supplied RAM
descriptors. It has no native graphics adapter. The "verified extent"
and "independent" inputs in tests are synthetic evidence; their true
hardware source remains to be established.

Conservative local contract:

- Validate even nonzero geometry up to the reference 800x480 and the
  local ARGB1555 LE tag. Require 2-byte alignment, row pitch at least
  width*2 and even pitch. Reject arithmetic overflow, null pointer,
  invalid source/generation, offset outside mapping and insufficient
  interval after the alignment offset.
- Track active extent (height - 1) * pitch + width * 2 separately from
  full padded extent pitch * height. Require the **full padded extent**
  to fit within mapped bytes after the pixel offset. This is a
  conservative policy, not a vendor allocation rule.
- Require different surface keys for front/staging, matching format,
  geometry and device/display keys, and disjoint entire mapping
  intervals. Staging must be writable. Never write front or padding.
- Copy sequential complete active rows from disjoint owner-controlled
  RAM, rejecting insufficient source extent, overlap, overflow,
  invalid order and row count before copying. Generation mismatch blocks.
- Require verified context binding, private ownership, complete rows
  and independently confirmed completion before sealing. Require
  explicit independently confirmed unbinding of all cached fields, then
  independently confirmed absence from display/pending updates before
  authorizing release. Confirmation retires the guard and clears its
  local descriptor; **no actual unmap/free is implemented here**.
  Out-of-sequence reports, unconfirmed release, stale generation or
  invalidation latch blocked; no reset is provided.

These checks protect the specified local RAM model. They cannot authenticate
caller evidence, prove a C pointer names mapped physical memory, establish
GPU visibility/completion, or restore an HMI/camera layer. The trusted
caller must provide actual separate memory objects and valid extents.
The module is single-threaded, not a security boundary against arbitrary
caller modification. R02V and R02W policies have not been wired to a
native QNX GF implementation.

## 3. Full-size generated RAM test and regression

An opaque deterministic ARGB1555 pattern was generated in 60 bands of
eight rows, copied into an owned 800x480 RAM staging buffer, and compared
against an independent coordinate expression for all 384,000 pixels
(768,000 active bytes). Staging pitch is 1664 bytes and the separate
front pitch is 1728 bytes. Sixteen-byte prefix/suffix guards, all staging
padding and the entire front buffer were checked unchanged. This is a
complete synthetic RAM frame, **not the first frame on a real MID screen.**

| Check | Result |
|---|---|
| Optimized host memory/lifetime policy | 67/67 scenarios |
| ASan + fail-fast UBSan memory/lifetime policy | 67/67 scenarios |
| Independent RAM pixel comparison | 384,000/384,000 in both builds |
| New public envelope tests | 8/8 |
| Previous R02V policy regression | 78/78 optimized and 78/78 sanitized |
| Previous public Python regressions | 21/21 |
| Native QNX compile-only -O0 and -O2 | 2/2 |
| Exact reference libc imports | 9/9 per executable |

Leak detection is disabled for the sandbox sanitizer run; no ASan/UBSan
errors were reported. On the authorized, offline QNX 6.3.2A SDK VM,
source archive and per-file transfer digests matched. Both QCC 3.3.5
compile-only links using gcc_ntoshle and -m4 are ELF32 LE SuperH with
strict base-SH4 subtype 0x9, interpreter /usr/lib/ldqnx.so.2 and sole
DT_NEEDED libc.so.2. Each link's nine requirements matched exact reference
libc via the existing symbol/relocation audit. Neither native program
was executed. This is not proof of target loader/GF integration compatibility.

### Reproduction

Public Linux host, no SDK or private binary required:

    bash run_r02w_memory_tests.sh

Private authorized reference and QEMU SH4 user emulator:

    python3 -B tools/probe_gf_memory_contract.py /private/libgf.so.1 --qemu qemu-sh4

Licensed QNX 6.3.2A Linux host, configured compiler environment:

    sh tools/build_r02w_native_memory.sh /new/private/output

Audit both outputs with tools/audit_qnx_imports.py and the exact local
reference libc; do not execute them on a vehicle.

Evidence:
- [Exact MID memory contract](../evidence/r02w_mid_memory_contract.json)
- [Same-revision HIGH memory contract](../evidence/r02w_high_memory_contract.json)
- [Host and regression tests](../evidence/r02w_public_regression.log)
- [Native -O0 import audit](../evidence/r02w_native_memory_o0.json)
- [Native -O2 import audit](../evidence/r02w_native_memory_o2.json)

No proprietary firmware, SDK, original headers, private library bytes,
native binaries, credentials or device-write code are included.

## 4. Next gate — R02X

Investigate layer ownership and synchronization: candidate independent
state readback, buffer lifetime across display updates, completion/fence
and vsync behavior, failure/hand-back semantics and conditions for an
independently confirmed front surface. Actual native integration remains
gated on installed identity, verified runtime/ABI, real ownership,
recovery and spare bench hardware. Do not treat synthetic results as
device authorization. No new user files or OBD cable are needed for the
next offline gate.
