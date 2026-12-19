#!/bin/sh
# Does not access a vehicle, ECU, QNX device, network, or installer.
set -eu
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM
cc=${CC:-cc}
"$cc" -std=c99 -Wall -Wextra -Werror -O2 src/mid_frame.c src/mid_validate.c tests/test_mid_frame.c -o "$work/test"
"$work/test"
"$cc" -std=c99 -Wall -Wextra -Werror -O2 src/mid_frame.c src/mid_validate.c tests/convert_frames.c -o "$work/convert"
ffmpeg -nostdin -v error -f lavfi -i 'testsrc2=size=800x480:rate=30' -t 3 -an -c:v libx264 -profile:v baseline -pix_fmt yuv420p -f h264 "$work/test.h264"
ffprobe -v error -select_streams v:0 -show_entries stream=profile,width,height,pix_fmt -of default=noprint_wrappers=1 "$work/test.h264"
ffmpeg -nostdin -v error -i "$work/test.h264" -pix_fmt yuv420p -f rawvideo "$work/test.yuv"
"$work/convert" "$work/test.yuv" "$work/out.rgb"
test "$(wc -c < "$work/out.rgb")" -eq 768000
echo "PASS: one 768000-byte ARGB1555 frame saved locally during test"
