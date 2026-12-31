# R02AS — interrupted stream and session restart (offline)

This revision adds a serialized, project-local lifecycle wrapper around the
R02AR synthetic length-prefixed NAL receiver and guarded R02Y RAM presenter.
It is not a phone transport or native display backend.

## Policy
- A caller must explicitly declare a trusted successful end before flushing.
  A clean record boundary alone is not proof of successful completion.
- Abort, incomplete input and rejected records discard the current decoder
  without flushing. After a failed consume, only abort is allowed.
- Reopening requires a strictly newer epoch and confirmed teardown of the
  previous decoder; stale feed/finish/abort/open calls have no effect.
- Failed open or uncertain close permanently blocks that session controller.
  Successful close clears both bounded receive/work buffers.
- No retry or release of unresolved hardware ownership is authorized.

## Test matrix
Eight separate synthetic two-session cases: boundary abort, partial header
abort, truncated payload at explicit completion, zero length, forbidden-bit
NAL, injected consumer refusal, abort inside a multislice picture, and
successful old-stream completion. The first seven must capture exactly the
eight completed old frames (no flush) and all 30 fresh frames; the last must
capture both complete 30-frame sessions. Four configurations: optimized
host, host ASan/UBSan, strict SH4 Linux on sh7750r and sh7785. A separate
unit suite covers stale operations, invalid data, teardown/open failures,
buffer aliasing, and epoch exhaustion. New frame identities are segregated
by epoch. Independent FFmpeg/scalar checks validate every captured active
pixel, padding, arena retirement and matching SH4 captures.

Local preflight: 3,775 lifecycle assertions passed, shell/Python syntax
checks and both generated synthetic fixture inventories passed. Full
integrated matrix is evaluated by the R02AS GitHub Actions workflow;
no integrated success is inferred from the unit test.

## Limits
Synthetic data, modeled RAM leases, no vehicle connection, no ZUSB,
no native QNX execution, no real display, no proprietary protocol or
firmware, and no assertion of physical recoverability. The existing
direct fixture and R02AR stream tests remain separate regression gates.
