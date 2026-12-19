#!/bin/sh
set -eu
cd "$(dirname "$0")"
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT HUP INT TERM
cc=${CC:-cc}
"$cc" -std=c99 -O2 -Wall -Wextra -Werror src/mid_frame.c src/mid_validate.c src/mid_bands.c tests/test_mid_bands.c -o "$w/test"
"$w/test"
"$cc" -std=c99 -O2 -Wall -Wextra -Werror src/mid_frame.c src/mid_validate.c src/mid_bands.c bench/band_bench.c -o "$w/bench"
"$w/bench" "${1:-40}"
python3 tests/test_check_qnx_sh4_elf.py

python3 tests/test_probe_qnx_host.py
