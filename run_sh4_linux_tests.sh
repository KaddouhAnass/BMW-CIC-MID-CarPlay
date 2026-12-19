#!/bin/sh
# Linux SH4 architecture check only, NOT a QNX build or CIC MID benchmark.
set -eu
cd "$(dirname "$0")"
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT HUP INT TERM
cc=${SH4_CC:-sh4-linux-gnu-gcc}
qemu=${SH4_QEMU:-qemu-sh4}
prefix=${SH4_SYSROOT:-/usr/sh4-linux-gnu}
export LC_ALL=C
command -v "$cc" >/dev/null
command -v "$qemu" >/dev/null
command -v readelf >/dev/null
"$cc" --version
"$qemu" --version
test -d "$prefix"
check_elf(){
    headers=$(readelf -h "$1")
    printf '%s\n' "$headers" | grep 'Class:.*ELF32'
    printf '%s\n' "$headers" | grep 'Data:.*little endian'
    printf '%s\n' "$headers" | grep -E 'Machine:.*(SuperH|Renesas)'
    printf '%s\n' "$headers" | grep 'Flags:.*sh4'
}
run(){
    name=$1
    shift
    "$cc" -m4 -ml -std=c99 -O2 -Wall -Wextra -Werror "$@" -o "$w/$name"
    printf '\n--- %s ---\n' "$name"
    check_elf "$w/$name"
    "$qemu" -L "$prefix" "$w/$name"
}
run reference src/mid_frame.c tests/test_mid_frame.c
run fast src/mid_frame.c src/mid_frame_fast.c tests/test_mid_frame_fast.c
run bands src/mid_frame.c src/mid_bands.c tests/test_mid_bands.c
run presenter src/mid_frame.c src/mid_bands.c src/mid_presenter.c tests/test_mid_presenter.c
echo 'PASS: Linux SH4 binaries executed via QEMU; NOT QNX ABI, target FPS or vehicle testing.'
