#!/bin/bash
# Offline public synthetic content only. Output is a private local source bundle.
set -euo pipefail
out=$(realpath -m "${1:?Usage: prepare_r02g_fixture.sh NEW_OUTPUT_DIR [motion|multislice]}")
name=${2:-motion}
case "$name" in motion) extra=();; multislice) extra=(-g 12 -slices 4 -crf 28);; *) exit 2;; esac
if [[ -e "$out" ]]; then echo "Refusing existing output $out" >&2; exit 2; fi
cd "$(dirname "$0")"
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1
ffmpeg -nostdin -v error -f lavfi -i 'testsrc2=size=800x480:rate=30' -frames:v 30 -an -c:v libx264 -threads 1 -profile:v baseline -pix_fmt yuv420p -colorspace smpte170m -color_range tv -color_primaries smpte170m -color_trc smpte170m "${extra[@]}" -f h264 "$w/fixture.h264"
ffmpeg -nostdin -v error -i "$w/fixture.h264" -pix_fmt yuv420p -f rawvideo "$w/ref.yuv"
"${CC:-cc}" -std=c99 -O2 -Wall -Wextra -Werror tests/sh4/decoder/reference_pack.c -o "$w/reference_pack"
"$w/reference_pack" < "$w/ref.yuv" > "$w/ref.argb"
python3 tools/r02g_fixture.py create "$w/fixture.h264" "$w/ref.yuv" "$w/ref.argb" "$out" "$name"
python3 tools/r02g_fixture.py verify "$out"
