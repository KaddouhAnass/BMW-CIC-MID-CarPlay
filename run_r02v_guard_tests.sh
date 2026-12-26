#!/bin/sh
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
cc -std=c99 -Wall -Wextra -Werror -pedantic -O2 -Isrc src/mid_gf_guard.c tests/test_mid_gf_guard.c -o "$tmp/guard"
"$tmp/guard"
cc -std=c99 -Wall -Wextra -Werror -pedantic -g -O1 -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie -Isrc src/mid_gf_guard.c tests/test_mid_gf_guard.c -o "$tmp/guard-san"
ASAN_OPTIONS=detect_leaks=0 "$tmp/guard-san"
python3 -B tests/test_probe_gf_layer_contract.py
python3 -B tests/test_probe_gf_transactions.py
python3 -B tests/test_probe_gf_wrappers.py
