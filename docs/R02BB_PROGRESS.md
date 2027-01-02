# R02BB — Portable bit-reader fast paths and old-toolchain compile gate

## Why

R02BA found that modern GCC LTO reduced measured emulator child CPU time,
but LTO compatibility with the licensed historical QNX Neutrino SDK
(qcc 3.3.5,gcc_ntoshle) is unverified. R02BB tests a narrowly scoped
alternative using plain C99 static inline functions, no new compiler flags
other than an opt-in preprocessor macro, no LTO, intrinsics or assembly.
The original QNX compiler is not available in the current test environment.
Portable source syntax is not proof of that compiler's actual acceptance,
native ABI compatibility or performance.

## Candidate

Run tools/prepare_r02bb.py against the exact pinned public decoder commit.
It verifies all 55 source blobs via the existing preparation code, applies
only the established UB patch, then adds two anchored, auditable changes to
the private candidate tree:

- Stream header: opt-in fast paths for full-word reads and successful cursor
  advances (R02BB_INLINE_BITS). Four/five byte reads use unsigned byte loads,
  no alignment assumption, and explicitly check that all required bytes
  remain. Partial tails and error returns use original external functions.
  Successful advance updates read bits, bit offset and cursor exactly as
  upstream. The original out-of-line symbols remain available.
- Stream implementation: a guard prevents macro substitution of the original
  function definitions. The fast paths are disabled for debug assertion or
  NEON builds, leaving those paths unchanged.

No decoder source lock, upstream checkout, default public build, renderer,
encoder policy, transport or native runtime executable is modified.
This experiment uses bounded synthetic NAL inputs and valid upstream stream
state invariants; it does not establish safety for arbitrary/corrupted
internal state or general untrusted H.264.

## Verification

The boundary unit uses a separate bit-by-bit oracle and compares original
external and candidate functions, including complete stream state after
each operation. Tests cover 38 lengths (0–32, 63–65, 127–128), all eight
starting bit offsets, every position through eight bits past the end,
four buffer address prefixes, two deterministic byte patterns, all
advance lengths 0–40, and subsequent reads. Host ASan uses exact-sized
allocations so a positive-length read past the buffer end can be detected.
Each test execution covers 65,136 starting states and 2,670,576 advances.
The same test is compiled as a freestanding strict ELF32 LE SH4 Linux
executable in CI. No QNX execution is involved.

The full decoder comparison reuses R02AZ's two families and three SPS
reference counts, two sessions per fixture, original allocation replay
and byte-exact FFmpeg ground truth. All trace digests must match within
architecture, and all output digests must match across host/SH4. The
candidate is compiled with the same optimization level as the baseline,
with no modern LTO, and only the verified private stream header and
implementation guard differ. Timings reuse R02BA's five alternate-order
samples after warmups, for both three-reference fixtures. Timing includes
process/harness/output and, in SH4, emulation/translation overhead.
Never treat timing as actual CIC MID FPS.

## Verified local host observations

GCC 14.2.0, FFmpeg 7.1.6:
**1,440/1,440 byte-exact frames** (6 streams x 2 candidates x 2 sessions x
30 frames x optimized/sanitized host builds), identical allocation
traces; four boundary test executions, **260,544 starting states and
10,682,304 cursor advances** verified. See the
[host evidence](../evidence/r02bb_host_inline_bits.json).

| Candidate | .text bytes | Motion median child CPU (ms) | Multislice median child CPU (ms) |
|---|---:|---:|---:|
| Baseline | 98,593 | 60.796 | 55.410 |
| Inline | 101,153 | 59.783 | 55.262 |

Host code size grows by 2,560 B (~2.6%). CPU median differences are
~1.7% and ~0.3% on this sample set; wall medians remain very similar.
These small differences are not robust evidence of an overall speedup.
The strict SH4 CI comparison will report its own observations. This is a
candidate and boundary test improvement, not a production optimization
decision.

## Reproduce

Using the verified public source at 42bcb5d753ad86d84903354bf3c68423c28adb7b:
```sh
python3 tools/benchmark_r02bb.py /path/to/pinned/h264bsd host /tmp/bb-host.json
python3 tools/benchmark_r02bb.py /path/to/pinned/h264bsd sh4 /tmp/bb-sh4.json
```

## Private native compile-only gate (not executed here)

A licensed SDK owner may prepare the private candidate tree on the modern
host, stage it alongside tests/r02bb_bitstream.c and the following shell
script, transfer to the previously authorized offline QNX SDK host
and source the existing QNX environment:

```sh
python3 tools/prepare_r02bb.py /path/to/pinned/h264bsd /new/candidate
# On the authorized offline SDK host, from the staged project root:
QNX_LICENSE_CONFIRMED=1 sh tools/check_r02bb_qnx.sh /staged/candidate /new/private/objects
```

The script only compiles the original stream implementation and two
bit-reader callers, plus the boundary-test object. It produces four
untouched ET_REL objects and a checksum manifest for private inspection.
It does not link or execute, access an ECU, change licensing, or send
files to GitHub. Script syntax alone is checked in public CI; successful
native compilation must still be separately evidenced and inspected
before any compatibility claim. The source uses C99, not a modern LTO
feature. No target ZUSB or new proprietary input is needed for this
offline source experiment. Exact vehicle identity, authorized bench
access, native loader/graphics/audio, phone negotiation and first
actual frame remain open gates.
