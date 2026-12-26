# R02S — graphics wrapper evidence and padded RAM renderer

Date: 2026-12-26. Partial offline milestone. No target QNX execution,
graphics device access, phone connection, iDrive layer acquisition, firmware
write or vehicle communication occurred.

## Narrow graphics contract evidence

The private recovered HIGH libgf.so.1 has the exact
[digest](../evidence/firmware_comparison.json) of the same-revision comparison
sample. The R01 full byte comparison established that the MID reference
and this HIGH library differ only in two ELF physical load-address bytes.
This session used the HIGH copy, not a freshly recovered MID library.
The prior R02R exact-MID surface-information test remains valid for that
reference only, not the installed car.

An original [SH4 wrapper harness](../tools/probe_gf_wrappers.py) verifies
the library fingerprint, function extent, expected relative call and
actual SysV PLT relocation. It executes a selected original wrapper path
in a temporary Linux-user SH4 ELF with synthetic objects and a single
local capture/return shim standing in for the selected callee. No QNX
service or hardware is called. The chosen function bytes are not shipped.
It refuses unknown input hashes. Eight cases passed on QEMU SH4 7.2.22.

| Function or contract | Observed evidence | Still unverified |
|---|---|---|
| gf_draw_blit1 → gf_draw_blit2 | Four argument registers and five stack words matched the expected nine-argument forwarding, with both surfaces passed as null; two return words propagated | Blit2's complete callee behavior, clipping, actual context, draw lock, destination transfer |
| gf_display_wait_vsync | Synthetic handle fields were forwarded to a stub; two distinct return words propagated | Real device synchronization, timeout, availability |
| gf_draw_finish | Two synthetic no-lock cases set the error through a capture shim and returned the expected error word | Valid-lock path, flush, completion timing, recovery |
| gf_surface_create | Two synthetic format-lookup rejection cases: fifth argument correctly forwarded, nonzero stub result rejected, caller output sentinel intact | Success path, full signature and flags, allocation, CPU-accessible mapping, cleanup |
| gf_surface_get_info | R02R exact-MID leaf tests and native narrow declaration previously passed | Full vendor struct size/ABI and actual service-owned surface |
| gf_layer_choose_format | Export present; the candidate signed return differs from the documented unsigned return; other screened headers omit it | Version-specific criteria and layout; do not adopt candidate wholesale |
| gf_layer_query_state / layer update | Export evidence only for the intended ownership operation | Layer state/ownership, camera hand-back and rollback |

The later QNX 6.4 documentation supports the general API shapes and
roles, not the exact older 6.3.2-lineage ABI. Reference pages:
[surface creation](https://www.qnx.com/developers/docs/6.4.0/gf/dev_guide/api/gf_surface_create.html),
[blit2](https://www.qnx.com/developers/docs/6.4.0/gf/dev_guide/api/gf_draw_blit2.html),
[finish](https://www.qnx.com/developers/docs/6.4.0/gf/dev_guide/api/gf_draw_finish.html),
[vsync](https://www.qnx.com/developers/docs/6.4.0/gf/dev_guide/api/gf_display_wait_vsync.html),
[format selection](https://www.qnx.com/developers/docs/6.4.0/gf/dev_guide/api/gf_layer_choose_format.html).
No new full vendor declarations are promoted or used as confirmed runtime
signatures on the basis of these restricted paths.

Reproduce with a separately available authorized private reference:
```sh
python3 tools/probe_gf_wrappers.py /private/libgf.so.1 --qemu qemu-sh4
```

[Eight-case derived results](../evidence/r02s_wrapper_probe.json).
Four harness unit tests (including unknown-fingerprint refusal) also passed.

## Padded mock backend and actual decoder integration

The new [RAM-only backend](../src/mid_mock_gf.c) implements the existing
mid_surface_ops transactional interface. It rejects invalid geometry,
unsupported mock format, undersized/overflowing/overlapping extents and
out-of-order or overlapping band writes. It handles different row pitches
on the two buffers, copies only active bytes, and leaves padding untouched.
Finish, vsync and publication are **simulated checkpoints**; only after
all three pass does it swap the mock front and staging descriptors.
A failed abort latches both the backend and presenter. There is no
recovery shortcut. The local format tag is explicitly not a vendor
GF value. Neither buffer corresponds to a real display mapping.

The existing R02F harness was extended by an opt-in build flag. Its default
tight-pitch behavior and original oracle remain unchanged. The optional
mode allocates two 800x480 ARGB1555 RAM surfaces with 1664 and 1728 byte
pitches (1600 active bytes per row). After every offered image it checks
both padding regions, mock ownership consistency, commit count and latch.
The existing independent oracle compares every decoded YUV byte and
every active visible-front byte, including failed/dropped/blocked frames.
A 5 MiB bounded allocator includes both padded surfaces and scratch.
The scripted commit failure uses the simulated vsync stage; standalone
unit tests separately cover failures at finish, sync and publish.

All 55 decoder source blobs were recovered at the existing public commit
pin and verified exactly; one ISO-8859-1 text byte had been UTF-8-normalized
by the retrieval layer and was restored only after the original git blob
hash matched. The existing R02D seven-site defined-arithmetic correction
was applied unchanged. No upstream sources are republished.

## Measured local host results

GCC 14.2.0 x86_64, fail-fast ASan/UBSan, two synthetic 30-frame 800x480
constrained-baseline H.264 fixtures, normal and fault schedules. Leak
sanitizer was disabled on the shared host; bounded allocation accounting
remained enabled. The unit test passed both reference and LUT converters.
The integrated lifecycle run uses the reference converter.

| Result | Count |
|---|---:|
| Decoded frame executions | 120 (60 distinct) |
| Byte-exact YUV and visible-front comparison | 161,280,000 |
| Successful mock commits | 94 |
| Late decoded-output drops | 4 |
| Cancellations | 6 |
| Injected failed attempts | 8 |
| Blocked subsequent decoded images | 8 |
| Refused epoch resets | 2 |

No padding changes, partial visible frame, allocator fault or live
allocation after cleanup were observed. In each fault execution four
later decoded images and an epoch reset remained blocked after the
failed abort. All four early-retry schedules and completion-lateness
checks retained their original behavior. Scripted timing is not latency
or FPS evidence.

| Fixture | Tight-pitch peak requested | Padded peak requested | Padded reserved extent high-water |
|---|---:|---:|---:|
| Motion | 4,421,000 B | 4,513,160 B | 4,513,200 B |
| Multislice | 4,361,306 B | 4,453,466 B | 4,453,504 B |

Active mock pixel storage is 1,536,000 bytes; allocated padded surface
storage is 1,628,160 bytes (92,160 extra). Scratch is 25,600 bytes.
The tight-pitch default regression independently passed all 120 frame
executions with identical YUV and front SHA-256 digests. The log field
visible_surfaces_bytes counts active pixel bytes, not padded allocations.
The 5 MiB cap excludes actual iDrive/driver/screen/stack/static overhead.

- [Padded host test log](../evidence/r02s_host_mock_pipeline.log)
- [Original host regression log](../evidence/r02s_host_original_regression.log)

```sh
bash run_r02s_mock_pipeline.sh /private/pinned-h264bsd host
bash run_r02s_mock_pipeline.sh /private/pinned-h264bsd sh4
```

At the R02S checkpoint, the first command had been tested locally; the
second was prepared but not yet independently executed. **Update (R02T):**
the corrected public-only CI passed the second command, along with the
host run. See [R02T](R02T_PROGRESS.md) for the exact MID repetition and
native compile-only results. No private SDK, firmware, or license is
used by CI.

## Next gate

Continue with the narrow graphics-call contract, exact-MID wrapper
repetition and reproducible base-SH4/native compile-only testing of the
new adapter. The mock does not use the QNX GF ABI and is not a real
graphics backend. The direct link/runtime-loader/complete graphics API,
physical layer ownership, rollback, camera hand-back and target speed
remain unverified. The authorized QNX graphics TDK and patch are still
useful but not prerequisites to the next offline checks. Capture ZUSB
and identify safe spare bench hardware before any actual target test.

No proprietary libraries, private SDK/keys, image/firmware bytes or
generated test executables are published.
