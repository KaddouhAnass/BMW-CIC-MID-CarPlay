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
checks and both generated synthetic fixture inventories passed. The first CI attempt rejected a possible uninitialized statistics field;
the corrected harness explicitly initializes its snapshots without turning
off warnings. The corrected [GitHub Actions run 52960695770](https://github.com/KaddouhAnass/BMW-CIC-MID-CarPlay/actions/runs/52960695770) passed.

## Observed results

| Metric | Host optimized + sanitized | SH7750R + SH7785 Linux | Total |
|---|---:|---:|---:|
| Two-session cases | 16 | 16 | 32 |
| Old-session frames | 172 | 172 | 344 |
| New-session frames | 480 | 480 | 960 |
| Independent active pixel comparisons | 250,368,000 | 250,368,000 | 500,736,000 |
| Modeled logical retirements | 652 | 652 | 1,304 |
| Decoder opening/confirmed closure pairs | 32 | 32 | 64 |
| Stale operation rejections | 64 | 64 | 128 |

Both host unit builds passed 3,775 assertions each. Eight SH4 CPU
pairs matched the entire capture byte-for-byte. All 32 cases reported
zero live arena allocations at final cleanup, zero arena allocation
failures and zero faults. Between sessions all 32 cases returned to
exactly the 1,785,024-byte five-block persistent buffer baseline. Peak
host requested/reserved: 4,484,476/4,484,512 bytes; strict SH4:
4,424,204/4,424,256 bytes, within the 5 MiB private arena. No host leak
sanitizer claim: ASan/UBSan runs have leak detection disabled, with
explicit private allocator accounting instead. All 28 interrupted or
rejected old sessions avoided flush; all 36 explicitly finished sessions
flushed. See [recorded case evidence](../evidence/r02as_session_restart.json).

## Reproduce

With the pinned public h264bsd source used by R02AR, FFmpeg, C compilers and QEMU:
```sh
bash run_r02y_pipeline_tests.sh /tmp/h264bsd host session
bash run_r02y_pipeline_tests.sh /tmp/h264bsd sh4 session
```


## Limits
Synthetic data, modeled RAM leases, no vehicle connection, no ZUSB,
no native QNX execution, no real display, no proprietary protocol or
firmware, and no assertion of physical recoverability. The existing
direct fixture and R02AR stream tests remain separate regression gates.
