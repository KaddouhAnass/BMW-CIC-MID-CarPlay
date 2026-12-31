#!/bin/bash
# Synthetic clock traces only. No QNX or vehicle operations.
set -euo pipefail
cd "$(dirname "$0")"
w=$(mktemp -d);trap 'rm -rf "$w"' EXIT
export LC_ALL=C ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1
arch=${1:-host}
sources=(src/mid_scheduler.c tests/test_mid_scheduler.c)
case "$arch" in
host)
    cc=${CC:-cc}
    for variant in optimized sanitized; do
        flags=(-O2)
        [[ $variant != sanitized ]] || flags=(-O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie)
        "$cc" "${flags[@]}" -std=c99 -Wall -Wextra -Werror -pedantic "${sources[@]}" tests/sh4/decoder/io_host.c -o "$w/test"
        echo "R02AU $variant"
        "$w/test" > "$w/$variant.trace"
        python3 tests/check_r02au_scheduler.py "$w/$variant.trace" "$w/$variant.json"
    done
    cmp "$w/optimized.trace" "$w/sanitized.trace"
    cmp "$w/optimized.json" "$w/sanitized.json"
    ;;
sh4)
    cc=${SH4_CC:-sh4-linux-gnu-gcc};qemu=${SH4_QEMU:-qemu-sh4}
    flags=(-O2 -m4 -ml -Wa,--isa=sh4 -mdiv=call-div1 -ffreestanding -fno-builtin -fno-pie -fno-stack-protector)
    objects=()
    for f in "${sources[@]}" tests/sh4/decoder/io_sh4.c; do
        name=$(basename "$f" .c)
        "$cc" "${flags[@]}" -std=c99 -Wall -Wextra -Werror -DR02AU_SH4 -c "$f" -o "$w/$name.o"
        readelf -h "$w/$name.o" | grep -Eq 'Flags:.*0x9, sh4[[:space:]]*$'
        objects+=("$w/$name.o")
    done
    for f in tests/sh4/start.S tests/sh4/decoder/write.S; do
        name=$(basename "$f" .S)
        "$cc" -m4 -ml -Wa,--isa=sh4 -fno-pie -c "$f" -o "$w/$name.o"
        readelf -h "$w/$name.o" | grep -Eq 'Flags:.*0x9, sh4[[:space:]]*$'
        objects+=("$w/$name.o")
    done
    "$cc" -m4 -ml -nostdlib -static -no-pie -Wl,-e,_start "${objects[@]}" -lgcc -o "$w/test"
    hdr=$(readelf -h "$w/test")
    grep -q 'Class:.*ELF32' <<< "$hdr"
    grep -q 'Data:.*little endian' <<< "$hdr"
    grep -Eq 'Flags:.*0x9, sh4[[:space:]]*$' <<< "$hdr"
    phdr=$(readelf -l "$w/test")
    if grep -q INTERP <<< "$phdr";then echo "unexpected interpreter" >&2;exit 1;fi
    for cpu in sh7750r sh7785; do
        echo "R02AU strict SH4 Linux $cpu"
        timeout 60 "$qemu" -cpu "$cpu" "$w/test" > "$w/$cpu.trace"
        python3 tests/check_r02au_scheduler.py "$w/$cpu.trace" "$w/$cpu.json"
    done
    cmp "$w/sh7750r.trace" "$w/sh7785.trace"
    cmp "$w/sh7750r.json" "$w/sh7785.json"
    ;;
*) echo "unknown architecture: $arch" >&2;exit 2;;
esac
echo "PASS: R02AU $arch matched complete metadata traces; no target execution"
