#!/bin/bash
# Trusted synthetic fixtures only. No proprietary code, car, or QNX access.
set -euo pipefail
dep=${1:?Usage: ./run_r02f_lifecycle.sh /absolute/path/to/h264bsd [host|sh4]}
arch=${2:-sh4}
capacity=$((5*1024*1024))
modes=(0 1)
# Optional R02S padded RAM surface backend; default R02F is unchanged.
mock_sources=(); mock_flags=()
case "${R02S_MOCK_GF:-0}" in
  0) ;;
  1) mock_sources=(src/mid_mock_gf.c); mock_flags=(-DR02S_MOCK_GF);;
  *) echo "R02S_MOCK_GF must be 0 or 1" >&2; exit 2;;
esac
dep=$(realpath "$dep")
cd "$(dirname "$0")"
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
ulimit -c 0
hostcc=${CC:-cc}
python3 tests/sh4/playback/test_check_lifecycle.py
"$hostcc" -std=c99 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all -no-pie src/mid_frame.c src/mid_validate.c src/mid_bands.c src/mid_presenter.c src/mid_playback.c tests/test_mid_playback.c -o "$w/playback_test"
"$w/playback_test"

python3 tools/prepare_h264bsd.py "$dep" "$w/verified" --mode patched
decoder="$w/verified/src"
"$hostcc" -std=c99 -O2 -Wall -Wextra -Werror tests/sh4/decoder/reference_pack.c -o "$w/reference_pack"
"$hostcc" -std=c99 -O1 -g -Wall -Wextra -Werror -DR02E_ARENA_SIZE=256 -fsanitize=address,undefined -fno-sanitize-recover=all -no-pie tests/sh4/decoder/arena.c tests/sh4/decoder/test_arena.c -o "$w/arena_test"
"$w/arena_test"
case "$arch" in
  host)
    cc=$hostcc
    # Identical pipeline under fail-fast sanitizers with host I/O.
    flags=(-O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -fno-pie)
    linkflags=(-fsanitize=address,undefined -no-pie)
    runner=()
    ptrsize=$(python3 -c 'import struct; print(struct.calcsize("P"))')
    io=tests/sh4/decoder/io_host.c
    fixtflags=(-DR02E_HOST)
    ;;
  sh4)
    cc=${SH4_CC:-sh4-linux-gnu-gcc}
    qemu=${SH4_QEMU:-qemu-sh4}
    flags=(-O2 -m4 -ml -Wa,--isa=sh4 -mdiv=call-div1 -ffreestanding -fno-builtin -fno-pie -fno-stack-protector)
    linkflags=(-m4 -ml -nostdlib -static -no-pie -Wl,-e,_start)
    runner=("$qemu" -cpu sh7750r)
    ptrsize=4
    io=tests/sh4/decoder/io_sh4.c
    fixtflags=()
    "$qemu" --version
    ;;
  *) echo "Unknown architecture: $arch" >&2; exit 2;;
esac
"$cc" --version
echo "R02F architecture=$arch heap_bytes=$capacity mode_count=${#modes[@]} R02S_MOCK_GF=${R02S_MOCK_GF:-0}"
if [[ ${R02S_MOCK_GF:-0} == 1 ]]; then echo "R02S mock_surface_storage_bytes=1628160 pitches=1664,1728 (active_bytes=1536000)"; fi
common=()
check_elf() {
    local h
    h=$(readelf -h "$1")
    grep -q 'Class:.*ELF32' <<< "$h"
    grep -q 'Data:.*little endian' <<< "$h"
    grep -Eq 'Machine:.*(SuperH|Renesas)' <<< "$h"
    grep -Eq 'Flags:.*0x9, sh4[[:space:]]*$' <<< "$h"
}
for f in "$decoder"/*.c; do
    name=$(basename "$f" .c)
    "$cc" "${flags[@]}" -std=c99 -Dmalloc=r02e_alloc -Dfree=r02e_free -I"$decoder" -c "$f" -o "$w/$name.o"
    if [[ "$arch" == sh4 ]]; then check_elf "$w/$name.o"; fi
    common+=("$w/$name.o")
done
for f in src/mid_frame.c src/mid_validate.c src/mid_frame_fast.c src/mid_bands.c src/mid_presenter.c src/mid_playback.c "${mock_sources[@]}" tests/sh4/decoder/arena.c "$io"; do
    name=$(basename "$f" .c)
    "$cc" "${flags[@]}" -std=c99 -Wall -Wextra -Werror -DR02E_ARENA_SIZE="$capacity" -I"$decoder" -c "$f" -o "$w/$name.o"
    if [[ "$arch" == sh4 ]]; then check_elf "$w/$name.o"; fi
    common+=("$w/$name.o")
done
if [[ "$arch" == sh4 ]]; then
    "$cc" -m4 -ml -Wa,--isa=sh4 -fno-pie -c tests/sh4/start.S -o "$w/start.o"
    "$cc" -m4 -ml -Wa,--isa=sh4 -fno-pie -c tests/sh4/decoder/write.S -o "$w/write.o"
    common+=("$w/start.o" "$w/write.o")
fi
for fixture in motion multislice; do
    extra=()
    if [[ "$fixture" == multislice ]]; then extra=(-g 12 -slices 4 -crf 28); fi
    ffmpeg -nostdin -v error -f lavfi -i 'testsrc2=size=800x480:rate=30' -frames:v 30 -an -c:v libx264 -threads 1 -profile:v baseline -pix_fmt yuv420p -colorspace smpte170m -color_range tv -color_primaries smpte170m -color_trc smpte170m "${extra[@]}" -f h264 "$w/$fixture.h264"
    ffmpeg -nostdin -v error -i "$w/$fixture.h264" -pix_fmt yuv420p -f rawvideo "$w/ref.yuv"
    "$w/reference_pack" < "$w/ref.yuv" > "$w/ref.argb"
    python3 tests/sh4/decoder/embed_fixture.py "$w/$fixture.h264" "$w/fixture.c"
    "$cc" "${flags[@]}" -std=c99 -c "$w/fixture.c" -o "$w/fixture.o"
    echo "FIXTURE: $fixture $(wc -c < "$w/$fixture.h264") compressed bytes"
    for mode in "${modes[@]}"; do
        "$cc" "${flags[@]}" "${fixtflags[@]}" "${mock_flags[@]}" -std=c99 -Wall -Wextra -Werror -I"$decoder" -DR02F_FAULTS="$mode" -Itests/sh4/decoder -c tests/sh4/playback/lifecycle.c -o "$w/pipeline.o"
        "$cc" "${linkflags[@]}" "${common[@]}" "$w/fixture.o" "$w/pipeline.o" -lgcc -o "$w/pipeline"
        if [[ "$arch" == sh4 ]]; then
            check_elf "$w/pipeline"
            phdr=$(readelf -l "$w/pipeline")
            if grep -q INTERP <<< "$phdr"; then echo "Unexpected dynamic loader"; exit 1; fi
            echo "PASS: strict base-SH4 ELF32 LE flag 0x9, static/no interpreter"
        fi
        if "${runner[@]}" "$w/pipeline" > "$w/actual.raw"; then :
        else code=$?; echo "FAIL: $fixture mode=$mode exited $code; bytes=$(wc -c < "$w/actual.raw")"; exit "$code"; fi
        python3 tests/sh4/playback/check_lifecycle.py "$w/actual.raw" "$w/ref.yuv" "$w/ref.argb" "$w/$fixture.h264" "$mode" "$ptrsize"
        rm "$w/actual.raw"
    done
    rm "$w/ref.yuv" "$w/ref.argb"
done
echo "PASS: R02F $arch complete: 2 fixtures x ${#modes[@]} modes x 30 frames; no display or QNX operations"
