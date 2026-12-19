#!/bin/sh
set -eu
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM
cc=${CC:-cc}
"$cc" -std=c99 -O2 -Wall -Wextra -Werror src/mid_frame.c src/mid_validate.c src/mid_frame_fast.c tests/test_mid_frame_fast.c -o "$work/test"
"$work/test"
"$cc" -std=c99 -O2 -Wall -Wextra -Werror src/mid_frame.c src/mid_validate.c src/mid_frame_fast.c bench/convert_bench.c -o "$work/convert_bench"
"$work/convert_bench" "${1:-60}"
