#!/bin/bash
# Pure RAM diagnostics; no hardware or QNX calls.
set -euo pipefail
cd "$(dirname "$0")"
w=$(mktemp -d);trap 'rm -rf "$w"' EXIT
export LC_ALL=C ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1
arch=${1:-host}
sources=(src/mid_gf_recovery.c src/mid_gf_pipeline.c src/mid_gf_memory.c src/mid_gf_sync.c src/mid_frame.c src/mid_frame_fast.c src/mid_validate.c src/mid_bands.c tests/r02y_ram_model.c)
case "$arch" in
sh4)
    cc=${SH4_CC:-sh4-linux-gnu-gcc}
    qemu=${SH4_QEMU:-qemu-sh4}
    flags=(-O2 -m4 -ml -Wa,--isa=sh4 -mdiv=call-div1 -ffreestanding -fno-builtin -fno-pie -fno-stack-protector)
    "$cc" --version | head -1
    "$qemu" --version | head -1
    for mode in reference fast; do
        extra=();[[ $mode != fast ]] || extra=(-DMID_BAND_FAST)
        common=()
        for f in "${sources[@]}" tests/test_mid_gf_recovery.c tests/sh4/decoder/io_sh4.c; do
            name=$(basename "$f" .c)
            "$cc" "${flags[@]}" -std=c99 -Wall -Wextra -Werror -DR02AA_SH4 "${extra[@]}" -c "$f" -o "$w/$name.o"
            readelf -h "$w/$name.o" | grep -Eq 'Flags:.*0x9, sh4[[:space:]]*$'
            common+=("$w/$name.o")
        done
        for f in tests/sh4/start.S tests/sh4/decoder/write.S tests/sh4/recovery_exit.S; do
            name=$(basename "$f" .S)
            "$cc" -m4 -ml -Wa,--isa=sh4 -fno-pie -c "$f" -o "$w/$name.o"
            readelf -h "$w/$name.o" | grep -Eq 'Flags:.*0x9, sh4[[:space:]]*$'
            common+=("$w/$name.o")
        done
        "$cc" -m4 -ml -nostdlib -static -no-pie -Wl,-e,_start "${common[@]}" -lgcc -o "$w/test"
        hdr=$(readelf -h "$w/test")
        grep -q 'Class:.*ELF32' <<< "$hdr"
        grep -q 'Data:.*little endian' <<< "$hdr"
        grep -Eq 'Machine:.*(SuperH|Renesas)' <<< "$hdr"
        grep -Eq 'Flags:.*0x9, sh4[[:space:]]*$' <<< "$hdr"
        phdr=$(readelf -l "$w/test")
        if grep -q INTERP <<< "$phdr";then echo "unexpected interpreter" >&2;exit 1;fi
        echo "R02AA strict SH4 Linux $mode: ELF32 LE 0x9 no interpreter"
        "$qemu" -cpu sh7750r "$w/test"
    done
    echo "PASS: R02AA strict base-SH4 Linux emulation; not QNX or target execution"
    exit 0;;
host) ;;
*) echo "unknown architecture: $arch" >&2;exit 2;;
esac
cc=${CC:-cc}
"$cc" --version | head -1
for mode in reference fast; do
    extra=();[[ $mode != fast ]] || extra=(-DMID_BAND_FAST)
    echo "R02AA optimized $mode"
    "$cc" -std=c99 -O2 -Wall -Wextra -Werror -pedantic "${extra[@]}" "${sources[@]}" tests/test_mid_gf_recovery.c -o "$w/test"
    "$w/test"
    echo "R02AA sanitized $mode"
    "$cc" -std=c99 -O1 -g -Wall -Wextra -Werror -pedantic -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie "${extra[@]}" "${sources[@]}" tests/test_mid_gf_recovery.c -o "$w/test"
    "$w/test"
done
echo "PASS: R02AA read-only recovery diagnostics; no target execution"
