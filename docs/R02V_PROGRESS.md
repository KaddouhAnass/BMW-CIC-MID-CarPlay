# R02V — Layer-specific allocation, query state and guarded policy

Date: 2026-12-26. Offline research only. This checkpoint produces no flashable
image, no device connection and no live GF calls. The reference MID sample is
9283251A, not yet confirmed to match the installed head unit.

## 1. Isolated reference results

R02V reuses the fingerprint-gated SH4 Linux fixture envelope from R02U, allowing
an explicitly validated function extent without changing previous probe
semantics. The two original selected function bodies run in temporary RX/RW
separated fixtures. Every external call is a synthetic recording shim. The
allocation shim captures bounded synthetic display/layer arrays and nine stack
words; the query shim supplies a controlled 124-byte reply. No actual QNX
allocation, driver, service or hardware was executed. QEMU SH4 7.2.22 was used.

| Selected function | Exact MID | Same-revision HIGH |
|---|---:|---:|
| gf_surface_create_layer | 15/15 | 15/15 |
| gf_layer_query_state | 10/10 | 10/10 |
| Total | 25/25 | 25/25 |

All assertions matched, including deliberately failed operations. Both
reference result matrices are identical. The existing R02U 70-case exact MID
matrix was rerun after the fixture refactor and is byte-identical to R02U.

### Layer-specific creation

- The wrapper derives device context from the first layer, then forwards two
  local arrays containing display and layer identifiers. It forwards size,
  format, hint, palette and numeric flag inputs along the observed path.
- Positive synthetic counts of 1, 4 and 16 were forwarded. A count of 17 was
  clamped to 16. Zero and negative counts were forwarded to the synthetic
  allocator rather than rejected; the test always supplies a valid first
  layer, **not** an empty or null array. Two distinct display identifiers
  from the same synthetic device were also forwarded without rejection.
  These are wrapper properties, not proof the actual allocation service
  accepts any invalid request.
- Local allocation precedes service allocation, which precedes core lookup
  and initialization. This differs from the generic creation path in R02U.
  Successful synthetic completion publishes the output; four failure tests
  preserve output canaries. Failed local allocation reports an error. Failed
  service allocation frees the local object. Required core lookup and
  initialization failures release the service and local objects. An optional
  core lookup failure can continue to initialization and publish.
- Numeric flags and format normalization match the selected synthetic
  expectations. No official enum, format support, real pitch, mapped address,
  cache coherence or ownership is established.

### Query state is not an independent readback

With a synthetic successful service reply, the wrapper replaces selected
reply fields from the local layer object when corresponding pending mask
bits are set. Five masks (0x1, 0x8, 0x10, 0x20, 0x40) were individually
verified, then tested together. Other tested bits 0x2, 0x4, 0x80 do not
alter the copied fields. A successful result can therefore include locally
staged values that the service has not confirmed.

The output modifies 68 bytes across half-open byte ranges [0,4), [16,64),
[80,96); the intervening bytes and surrounding canaries are untouched.
The unaligned fixture output also matched, consistent with byte-wise
stores. A simulated service failure returns its error and leaves the
whole output canary unchanged. This observation is not a full public
vendor struct declaration. It must not be used to infer actual ownership
or successful publication simply from the return code.

Combined with R02U's observation that update failure clears pending state,
this is a decisive reason to require independent state reconciliation, not
only a wrapper-level query. The independent real-device readback source is
still unknown and is a hard gate.

## 2. Original guarded graphics policy

The new portable C module **mid_gf_guard** is an offline policy and
validation layer, not a native GF adapter. It accepts abstract project-local
keys, not QNX aliases or pointers. The adapter is not implemented; all
observations used in tests are synthetic. Caller-supplied ownership,
completion and independent evidence must eventually come from a separately
validated source. A boolean or sequence counter is not authorization
or hardware proof.

The policy is intentionally conservative:

- Reject creation counts outside 1–16 and staging counts outside 1–4
  before reading array elements; reject duplicate layer/surface keys and
  mixed devices or displays.
- Accept only the local ARGB1555 LE tag, even nonzero dimensions no greater
  than 800x480, and no unreviewed caller flags. Require exact staged
  surface geometry. The values are local design limits, not vendor ABI
  constants or verified device format capabilities.
- The first-frame transaction tracks exactly one candidate. It requires
  independently sourced, fresh, matching ownership/front observations
  before preparation and update authorization. Combined wrapper queries
  and stale/contradictory observations are refused. The confirmed front
  is not advanced by update return alone.
- Sequence: IDLE -> PREPARED -> FINISHED -> UPDATE_AUTHORIZED ->
  AWAITING_CONFIRMATION -> IDLE, or permanent BLOCKED on uncertainty.
  Completion requires wrapper success AND independent completion evidence;
  update success requires a further matching independent observation.
- Update failure, unconfirmed completion, contradictory/old evidence,
  out-of-sequence reports of an external operation, or cancellation after
  update authorization latch recovery-required. Before authorization,
  cancellation is allowed only when a fresh independent observation
  confirms the original front and reconciled state. No retry or reset
  of a blocked guard is exposed. The actual restoration mechanism has
  not been implemented.

The guard is a single-threaded caller contract. It cannot validate actual
hardware identities, prevent a malicious caller from writing public C fields,
prove timing freshness (a monotonic sequence only screens stale evidence),
or replace real ownership/camera arbitration. The existing abstract
presenter has not been wired to any native GF operation.

## 3. Validation

| Check | Result |
|---|---|
| Optimized host policy | 78/78 scenarios |
| ASan + fail-fast UBSan host policy | 78/78 scenarios |
| New public Python envelope tests | 6/6 |
| R02U public Python regression | 11/11 |
| R02S public Python regression | 4/4 |
| R02U exact MID private matrix after refactor | 70/70, unchanged evidence |
| Native QNX 6.3.2A compile/link -O0 and -O2 | 2/2 |
| Exact reference libc static import checks | 6/6 per executable |

Leak detection is disabled for the sandbox sanitizer run; logs are
otherwise clean. On the already authorized, offline legacy Debian SDK VM,
the source transfer was checked against its host digest. QCC 3.3.5 used
the gcc_ntoshle target and -m4. Both linked as ELF32 little-endian SuperH
with interpreter /usr/lib/ldqnx.so.2, sole DT_NEEDED libc.so.2. The
integer-only builds report ELF subtype 0x8 (SH3E), not 0x9 (SH4).
No subtype was relabeled and the strict 0x9 rule remains unchanged.
These are compile/link-only results, not proof of a loadable target
executable. The exact reference libc hash/symbol/relocation audit found
all six requirements per link (including __assert and errno). Neither
native binary was executed or redistributed.

### Reproduction

Public-only on Linux:

    bash run_r02v_guard_tests.sh

Private authorized reference samples and a QEMU SH4 executable:

    python3 -B tools/probe_gf_layer_contract.py /private/libgf.so.1 --qemu qemu-sh4

On a licensed QNX 6.3.2A Linux host with compiler environment configured:

    sh tools/build_r02v_native_guard.sh /new/private/output

Use the existing audit_qnx_imports.py with the two private links and exact
reference libc. Do not run the QNX executables on a vehicle.

Evidence:
- [MID layer contract](../evidence/r02v_mid_layer_contract.json)
- [HIGH layer contract](../evidence/r02v_high_layer_contract.json)
- [Public tests](../evidence/r02v_public_regression.log)
- [Native -O0 symbol audit](../evidence/r02v_native_guard_o0.json)
- [Native -O2 symbol audit](../evidence/r02v_native_guard_o2.json)

No proprietary firmware, SDK, original library bodies, original headers,
native binaries, license data or device-write code are published.

## 4. Next gate (R02W)

Study context creation/set-surface and destruction, mapping and surface-info
paths, geometry and pitch/capacity calculations, and safe buffer lifetime
through isolated fixtures before attempting a real GF adapter. A later
checkpoint must establish the actual independent ownership/completion and
readback contract, verify native loading, perform recovery testing and
identify the installed head-unit build with read-only diagnostics.
The original TDK and patch remain useful but are not mandatory for the
next offline investigation. No new user-supplied files or OBD cable
are needed for R02W.
