# R02AD — native GF display/layer query storage and return semantics

2026-12-30. **Static analysis of the exact owner-supplied MID reference, never executed.** Follows [R02AC](R02AC_NATIVE_GRAPHICS_GAPS.md). No QNX compiler, driver, service, emulator, spare head unit, phone or vehicle was accessed. No native client or observer was implemented. No SDK files or historical evidence were modified.

## Results

The local MID GF image matched the existing R02R/R02AC pin
`6434e3742f3fbe524a7a70c0dff40de8f57b8b8ae268b9ed7d97224e190c7f5b`.
All six selected function extents are unique defined callable symbols in file-backed executable PT_LOAD, with exact function digests. The audit validates 11 selected relative-call sites against dynamic PLT relocations, checks relevant size operands, and tracks output-pointer aliases in the identified success-field serialization blocks. A separate private instruction-field inspection independently reproduced the contiguous byte-store sets. These are static facts about the reference implementation, not measured service behavior.

| Observed contract | Result |
| --- | --- |
| Public gf_display_query return after helper returns normally | 0, regardless of helper error status |
| _gf_display_query initialization extent after index selection | 44 bytes |
| gf_display_attach optional output copy on success path | 44 bytes |
| Display success-field serialization | 20 unique byte stores, offsets 0–19 |
| iod_display_query requested reply length | 28 bytes |
| Layer success-field serialization | 84 unique byte stores, offsets 0–83 |
| iod_layer_query requested reply length | 128 bytes |

### Display information

The public query wrapper forwards to the internal display query and overwrites its return register with zero before normal return. The helper checks the index and can return early; therefore a caller cannot treat that zero return alone as valid display data. The helper clears the output over a 44-byte extent after index validation, before requesting service data. On its selected successful serialization path, the first 20 bytes receive field data. This is 44 observed initialized bytes, not merely the 20 explicit field bytes.

The display-attach wrapper independently contains a 44-byte optional information-copy path, with the internal query populating storage within a 60-byte local object allocation. This corroborates the storage requirement along two separate call paths. It does not establish a vendor C struct definition, alignment for all ABI variants or whether a real installed service returns usable data. Do not substitute a 20-byte reconstructed output buffer.

The newer archived [QNX 6.4.1 gf_display_query documentation](https://qnx.com/developers/docs/6.4.1/gf/dev_guide/api/gf_display_query.html) describes distinct success and error statuses. The [display attach documentation](https://qnx.com/developers/docs/6.4.1/gf/dev_guide/api/gf_display_attach.html) lists the minimum named fields rather than proving the old vendor's complete structure size. These are comparison sources only; the observed exact reference wrapper differs in return semantics.

### Layer capability information

The public layer-query wrapper forwards to its internal helper and has an error-reporting path. The internal helper tests the service return before the selected serialization block. The static output-alias trace identifies 84 byte stores, covering each byte 0–83 exactly once, including a forward branch over a literal pool. Some fields are rearranged from the reply prior to storing. The observed 128-byte service reply request **is not the size of the client output**, and neither length establishes actual bytes returned by a real service. The [archived 6.4.1 layer-query documentation](https://qnx.com/developers/docs/6.4.1/gf/dev_guide/api/gf_layer_query.html) is a capability-query description, not exact MID structure provenance.

The 84-byte capability serialization is different from the previously investigated 124-byte layer state-query reply in R02V/X; do not conflate those two interfaces. Neither provides independent ownership, mutation ordering, queue quiescence or completed physical scanout evidence.

## Reproduction and limits

The original [read-only audit](../tools/audit_r02ad_queries.py) implements the bounded reference check using the existing ELF parser. Run only with the separately authorized local reference:

```sh
python3 -B tools/audit_r02ad_queries.py /private/libgf.so.1
```

Observed on the reference: exit 0, six exact function fingerprints verified, all static counts above reproduced. An optimized Python `-OB` run produced identical JSON. A temporary local copy with a single byte changed at the end was rejected with exit 2 and no stdout summary, including with optimization enabled. The temporary copy was removed; the original reference was unchanged. These checks execute Python analysis code only. No SDK or private binaries are sent to public CI. The tool never invokes a native function, generates an ELF, communicates with a device, or emits binary bytes.

The alias analysis is restricted to the two selected serialization blocks, not a complete instruction decoder or data-flow proof of the complete functions. A returned zero does not prove an error was produced in a real service, because no service was run. All full ABI, runtime, observer, and hardware-authorization result flags remain false.

## What this changes

- **Do not write a native graphics client using guessed query structures.** A matched original header/development link library is still the preferred next input. The new storage extents and status distinction are tangible comparison criteria for that header.
- Future independently reviewed read-only observation must not infer successful query or scanout simply from a zero return. Capability and current-state observations are different, and the R02AA eight proof domains remain open.
- Native development linking is still unresolved independently of these findings. No new QNX native links or runtime tests were conducted.
- The owner need not acquire more files for the read-only identification step. The intended unit's ZUSB/ECU variant, exact spare reference, baseline and qualified recovery gates remain as defined in [R02AB](R02AB_PROGRESS.md). No vehicle-side experimentation or firmware change is authorized.

Only original static-checking code, derived numeric metadata, and this report are published. No proprietary implementation, original headers, device binaries, serials or credentials are redistributed.
