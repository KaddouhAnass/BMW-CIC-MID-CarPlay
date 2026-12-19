# How to help

This is experimental research, not an installer. Contributions are especially welcome in:

- QNX 6.3.x SH4 build environments and portable C compatibility.
- CIC MID display / GF API behavior, FPGA blitter capabilities, and safe graphics-layer lifecycle.
- Reproducible CPU/memory benchmarks on spare bench-supported head units.
- Test fixtures, failure handling, and clear documentation.

For a report, include the head-unit family, non-personal firmware ZUSB/build, test environment, exact command, expected versus actual result, and a reproducible log or minimal sample where possible. Separate observations from hypotheses. Do not post VINs, credentials, Apple authentication material, proprietary firmware/SDK files or licensed diagnostic data.

Host tests:
```sh
sh run_host_tests.sh
# Optional candidate decoder benchmark against reference (dependency separately acquired):
sh run_decoder_test.sh /path/to/h264bsd
```

Use synthetic media only for the current adapter. There is no device-writing code or supported vehicle installation method.

The original project code has not yet been assigned a public reuse license; seek the repository owner's agreement before redistributing it. Third-party projects retain their original licenses. Do not submit code you lack permission to share. Please propose changes or discuss test results first while the project determines its contribution and licensing terms.
