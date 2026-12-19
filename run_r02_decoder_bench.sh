#!/bin/sh
# Requires the separately obtained, pinned h264bsd src tree. No network calls.
set -eu
cd "$(dirname "$0")"
case ${1:-} in "") echo 'usage: ./run_r02_decoder_bench.sh /absolute/path/to/h264bsd' >&2;exit 2;; esac
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM
python3 tools/prepare_h264bsd.py "$1" "$work/verified" --mode "${H264BSD_MODE:-patched}"
decoder="$work/verified/src"
cc=${CC:-cc}
"$cc" -std=c99 -O2 -I"$decoder" src/mid_frame.c src/mid_validate.c src/mid_frame_fast.c src/mid_bands.c bench/decode_bench.c "$decoder"/*.c -o "$work/decoder"
"$cc" -std=c99 -O2 -Wall -Wextra -Werror bench/fnv_file.c -o "$work/fnv_file"
ffmpeg -nostdin -v error -f lavfi -i 'testsrc2=size=800x480:rate=30' -t 3 -an -c:v libx264 -profile:v baseline -pix_fmt yuv420p -colorspace smpte170m -color_range tv -color_primaries smpte170m -color_trc smpte170m -f h264 "$work/test.h264"
ffmpeg -nostdin -v error -i "$work/test.h264" -pix_fmt yuv420p -f rawvideo "$work/ref.yuv"
test "$(wc -c < "$work/ref.yuv")" -eq 51840000
expected=$("$work/fnv_file" "$work/ref.yuv")
"$work/decoder" "$work/test.h264" reference > "$work/a.log"
"$work/decoder" "$work/test.h264" candidate > "$work/b.log"
"$work/decoder" "$work/test.h264" band16 > "$work/c.log"
cat "$work/a.log" "$work/b.log" "$work/c.log"
a=$(grep '^yuv_fnv1a32=' "$work/a.log")
b=$(grep '^yuv_fnv1a32=' "$work/b.log")
c=$(grep '^yuv_fnv1a32=' "$work/c.log")
test "$a" = "$b"
test "$a" = "$c"
test "${a%% *}" = "yuv_fnv1a32=$expected"
echo "PASS: all three packed-output hashes match; decoded YUV hash matches FFmpeg ($expected)"
