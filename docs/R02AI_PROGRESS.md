# R02AI — loader provenance and runtime binding evidence contract

2026-12-30. Offline-only reference investigation. No actual runtime trace
has been obtained. No target executable, vehicle access, QNX SDK reinstall,
loader modification, graphics operation or firmware deployment occurred.

## Independent reference placement comparison

The R02L original dumpifs evidence for 9283251A identifies
`/usr/lib/ldqnx.so.2` as a symlink to `/proc/boot/libc.so.2`.
A second previously supplied private archive, labeled with the
9283422A IFS1 image (same-revision CIC **HIGH**, not a second MID),
lists the same link and matching file lengths.
Its two extracted libraries were independently fingerprinted; their raw
hashes are different from the pinned 9283251A versions.

The new checker compared both entire file pairs and parsed the program
headers. Each differs in exactly **two bytes**, both inside the p_paddr
fields of the two PT_LOAD headers. The virtual addresses, file offsets,
file and memory sizes, protections, code, dynamic metadata and all remaining
bytes are identical. See [observed evidence](../evidence/r02ai_loader_placement.json).
Neither file was rewritten. The archive label and extraction manifest
are supplied evidence, not independently verified vehicle ZUSB readouts.

| Comparison | Result |
| --- | --- |
| libc / runtime interpreter image | 421,888 bytes; 2 placement bytes differ |
| GF library | 103,677 bytes; 2 placement bytes differ |
| Code and logical load mapping | Identical across both pairs |
| Exact whole-file fingerprints | Distinct; never interchangeable by hash |
| Actual loaded object selection | Unobserved |

This strengthens reference reproducibility but does not make the two
firmware variants equivalent, establish installed identity, or tell us
which physical mappings the actual runtime uses.

## What the eventual runtime trace must distinguish

QNX 6.3.2's [dlsym reference](https://www.qnx.com/developers/docs/6.3.2/neutrino/lib_ref/d/dlsym.html)
describes RTLD_DEFAULT lookup over the applicable loaded object scope.
Its [dladdr reference](https://www.qnx.com/developers/docs/6.3.2/neutrino/lib_ref/d/dladdr.html)
describes address-to-object/symbol attribution. These operations alone
cannot prove the startup relocation target or the two DSOs' data bindings.

The R02AG startup reference to `__set_fpscr` and the R02AH two GOT
relocations for `__fpscr_values` are distinct observations. Required
evidence on an independently approved, isolated, fingerprint-matched spare:

1. Reviewed artifact identity; exact loaded GF/libc fingerprints and actual
   load biases. Supply the independent acquisition and review evidence.
2. Actual startup binding of the client helper relocation; separately
   observe the global helper lookup address, not an inference from order.
3. Actual runtime values of both R02AH GOT slots, with their observed
   addresses; separately observe the global data lookup address.
4. Independently verify acquisition provenance, runtime behavior, bounded
   termination, factory baseline and recovery under R02AB.

A consistent record requires the helper lookups to agree and the three
data pointers to select the same exact known definition. If they do not,
the tool fails closed. This is a conservative diagnostic criterion, not a
claim that different bindings are necessarily broken.

The new **offline-only** record checker requires the following fields, not
a real capture or authorization form (all addresses are observed 32-bit
hex strings, not values predicted from a filename):

- schema: cic-mid-fpscr-binding-v1
- source: isolated_spare_observation
- reviewed_artifact_sha256
- providers: gf and libc, each with file_sha256 and load_bias
- observed: global_helper, global_data, client_startup_helper,
  gf_got_address, gf_got_target, libc_got_address, libc_got_target

The checker merely compares internal consistency against exact pinned
reference layouts. A synthetic or fabricated record can satisfy that
arithmetic; the tool deliberately never marks authenticity, behavioral
compatibility, strict GF acceptance or deployment as verified. The variant
hashes are not accepted for runtime records. No live observer or runtime
acquisition method is implemented or authorized by this revision.

## Reproduction and gate

```sh
python3 tools/audit_loader_binding.py placement \
  /private/ref/libgf.so.1 /private/variant/libgf.so.1 \
  /private/ref/libc.so.2 /private/variant/libc.so.2
python3 tools/audit_loader_binding.py record /private/approved-spare-observation.json
```

The second command is an offline parser, not a vehicle/target command.
GitHub Actions runs the synthetic arithmetic, mismatch and fail-closed tests
with no private inputs. R02AG's unique-provider gate stays unchanged.

**Next physical gate:** R02AB read-only identification of the owner's car
and independent spare-bench setup/recovery review. The K+D-CAN cable is
only for identification; it does not supply a QNX runtime trace. Without
an authorized isolated SH4 QNX execution/observation environment we cannot
complete live binding validation or claim first-frame readiness. No extra
graphics archive search would establish that runtime evidence.
