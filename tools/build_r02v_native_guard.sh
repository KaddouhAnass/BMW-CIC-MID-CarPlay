#!/bin/sh
# Compile/link only on a licensed QNX 6.3.2A Linux host.
# No GF calls, no target execution, no firmware install.
set -eu
[ "$#" -eq 1 ] || { echo "Usage: sh tools/build_r02v_native_guard.sh /new/private/output" >&2; exit 2; }
case "$1" in /*) ;; *) echo "Absolute path required" >&2; exit 2;; esac
[ ! -e "$1" ] || { echo "Output path must not exist" >&2; exit 2; }
out=$1
cd "$(dirname "$0")/.."
qcc -V >/dev/null 2>&1 || { echo "QNX compiler unavailable" >&2; exit 2; }
mkdir -p "$out"
for opt in 0 2; do
    qcc -V3.3.5,gcc_ntoshle -Wc,-std=gnu99,-m4 -O"$opt" -D_QNX_SOURCE -Wall -Werror -Isrc src/mid_gf_guard.c tests/test_mid_gf_guard.c -o "$out/guard-$opt"
    echo "LINKED (not executed): guard-$opt"
    ntosh-readelf -h -d "$out/guard-$opt"
done
echo "Inspect ELF flags without relabeling. Audit each private output against the exact reference libc; do not deploy."
