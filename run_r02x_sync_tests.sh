#!/bin/sh
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
cc -std=c99 -Wall -Wextra -Werror -pedantic -O2 -Isrc src/mid_gf_sync.c tests/test_mid_gf_sync.c -o "$tmp/sync"
"$tmp/sync"
cc -std=c99 -Wall -Wextra -Werror -pedantic -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie -Isrc src/mid_gf_sync.c tests/test_mid_gf_sync.c -o "$tmp/sync-san"
ASAN_OPTIONS=detect_leaks=0 "$tmp/sync-san"
python3 -B tests/test_probe_gf_sync_contract.py
