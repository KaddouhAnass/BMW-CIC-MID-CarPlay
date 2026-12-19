# h264bsd dependency

The source is **not vendored**. Obtain the public upstream repository at the
exact commit in [source-lock.json](source-lock.json). The 55 C/header blobs are
locked against the upstream Git tree. The build helper rejects missing, extra,
symlinked or changed sources and copies verified bytes into a new temporary tree.

The default R02D test/benchmark mode applies a local mechanical correction to
seven expressions in `h264bsd_deblocking.c`: signed differences of 8-bit
pixels are multiplied by four instead of left-shifted by two. The original
source and its license headers are unchanged. The generated source adds a
modification notice; this small source correction is supplied under
Apache-2.0. The upstream notices and Apache terms are retained here and copied
to the temporary build tree. Other project files are not licensed by this notice.

- [Upstream license notice](UPSTREAM-LICENSE.md)
- [Apache License 2.0](Apache-2.0.txt)
- `H264BSD_MODE=upstream` reproduces the unmodified reference; default is
  `patched`. Do not use the unmodified reference as a production decoder.
- Both modes are **offline, synthetic-fixture research only**, not a
  security-reviewed decoder for phone/vehicle input.
