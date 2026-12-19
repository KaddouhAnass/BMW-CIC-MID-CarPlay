#!/bin/sh
# Local source directory for h264bsd commit 42bcb5d753ad86d84903354bf3c68423c28adb7b.
set -eu
cd "$(dirname "$0")"
case ${1:-} in "" ) echo 'usage: ./run_decoder_test.sh /absolute/path/to/h264bsd' >&2; exit 2;; esac
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM
python3 tools/prepare_h264bsd.py "$1" "$work/verified" --mode "${H264BSD_MODE:-patched}"
decoder="$work/verified/src"
cc=${CC:-cc}
case ${H264BSD_SANITIZE:-0} in
    0) set -- -O2 ;;
    1) set -- -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie ;;
    *) echo "H264BSD_SANITIZE must be 0 or 1" >&2; exit 2 ;;
esac
"$cc" -std=c99 "$@" -I"$decoder" src/mid_frame.c src/mid_validate.c tests/test_h264bsd.c "$decoder"/*.c -o "$work/test_h264"
case ${H264BSD_FIXTURE:-motion} in
    motion) set -- ;;
    multislice) set -- -g 12 -slices 4 -crf 28 ;;
    *) echo "Unknown H264BSD_FIXTURE" >&2; exit 2 ;;
esac
echo "Fixture: ${H264BSD_FIXTURE:-motion}; sanitizer: ${H264BSD_SANITIZE:-0}"
ffmpeg -nostdin -v error -f lavfi -i 'testsrc2=size=800x480:rate=30' -t 3 -an -c:v libx264 -profile:v baseline -pix_fmt yuv420p -colorspace smpte170m -color_range tv -color_primaries smpte170m -color_trc smpte170m "$@" -f h264 "$work/test.h264"
ffmpeg -nostdin -v error -i "$work/test.h264" -pix_fmt yuv420p -f rawvideo "$work/reference.yuv"
"$work/test_h264" "$work/test.h264" "$work/decoded.yuv" "$work/first.rgb"
test "$(wc -c < "$work/decoded.yuv")" -eq 51840000
test "$(wc -c < "$work/first.rgb")" -eq 768000
python3 - "$work/decoded.yuv" "$work/reference.yuv" <<'PY'
import sys, pathlib, hashlib
a,b=(pathlib.Path(p).read_bytes() for p in sys.argv[1:])
assert len(a)==len(b)==51840000
if a != b:
    n=sum(x!=y for x,y in zip(a,b))
    maxdiff=max(abs(x-y) for x,y in zip(a,b))
    print(f"Decoder comparison: {n} different samples; max absolute delta {maxdiff}")
    raise SystemExit("FAIL: not bit-identical to host FFmpeg reference")
print("PASS: all 90 h264bsd frames byte-identical to FFmpeg YUV420P reference")
print("Decoded stream SHA256:",hashlib.sha256(a).hexdigest())
PY
echo "PASS: decoder-to-ARGB1555 offline path. No QNX graphics operations."
