#!/bin/sh
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
cc -std=c99 -Wall -Wextra -Werror -pedantic -O2 -Isrc src/mid_gf_memory.c tests/test_mid_gf_memory.c -o "$tmp/memory"
"$tmp/memory"
cc -std=c99 -Wall -Wextra -Werror -pedantic -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie -Isrc src/mid_gf_memory.c tests/test_mid_gf_memory.c -o "$tmp/memory-san"
ASAN_OPTIONS=detect_leaks=0 "$tmp/memory-san"
python3 -B tests/test_probe_gf_memory_contract.py
bash run_r02v_guard_tests.sh
