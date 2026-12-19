#!/bin/sh
# Freestanding Linux SH4 architecture check only. No QNX ABI or vehicle I/O.
# Hosted SH4 Linux binaries from Debian cross glibc were tagged SH4A and
# crashed in the first CI run. Test the base SH4 objects without libc.
set -eu
cd "$(dirname "$0")"
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT HUP INT TERM
ulimit -c 0
cc=${SH4_CC:-sh4-linux-gnu-gcc}
qemu=${SH4_QEMU:-qemu-sh4}
export LC_ALL=C
opt=${SH4_OPT:--O0}
case "$opt" in -O0|-O2) ;; *) echo "SH4_OPT must be -O0 or -O2" >&2; exit 2;; esac
echo "SH4 optimization: $opt"
command -v "$cc" >/dev/null
command -v "$qemu" >/dev/null
command -v readelf >/dev/null
"$cc" --version
"$qemu" --version
"$qemu" -cpu help || : # QEMU 7.2 lists models with exit status 1
check_elf(){
    headers=$(readelf -h "$1")
    printf "%s\n" "$headers"
    printf '%s\n' "$headers" | grep 'Class:.*ELF32'
    printf '%s\n' "$headers" | grep 'Data:.*little endian'
    printf '%s\n' "$headers" | grep -E 'Machine:.*(SuperH|Renesas)'
    printf '%s\n' "$headers" | grep -E 'Flags:.*0x9, sh4[[:space:]]*$'
}
for f in src/mid_frame.c src/mid_frame_fast.c src/mid_bands.c src/mid_presenter.c tests/sh4/freestanding_smoke.c; do
    name=$(basename "$f" .c)
    "$cc" -m4 -ml -Wa,--isa=sh4 -mdiv=call-div1 -std=c99 "$opt" -ffreestanding -fno-builtin -fno-pie -fno-stack-protector -Wall -Wextra -Werror -c "$f" -o "$w/$name.o"
    printf '\n--- %s base SH4 object ---\n' "$name"
    check_elf "$w/$name.o"
done
"$cc" -m4 -ml -Wa,--isa=sh4 -fno-pie -c tests/sh4/start.S -o "$w/start.o"
readelf -h "$w/start.o" # only the final linked file must be base SH4
"$cc" -m4 -ml -nostdlib -static -no-pie -Wl,-e,_start "$w/"*.o -lgcc -o "$w/smoke"
printf '\n--- freestanding base SH4 executable ---\n'
check_elf "$w/smoke"
if readelf -l "$w/smoke" | grep -q 'INTERP'; then
    echo 'FAIL: unexpected dynamic loader'; exit 1
fi
if "$qemu" -cpu sh7750r "$w/smoke"; then
    :
else
    code=$?
    echo "SH4 smoke returned $code (consult diagnostic exit codes in tests/sh4/freestanding_smoke.c)"
    readelf -l "$w/smoke"
    sh4-linux-gnu-objdump -dr "$w/mid_frame.o" || :
    exit "$code"
fi
echo 'PASS: freestanding Linux base SH4 smoke executed via QEMU (24,576 pixels; parity and staging failure). NOT QNX or target performance.'
