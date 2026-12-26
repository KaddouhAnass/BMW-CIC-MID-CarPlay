#!/bin/bash
# Modern Linux host only. Prepare public sources and trusted synthetic fixtures
# for the isolated native compile-only test. No SDK or firmware is copied.
set -euo pipefail
[[ $# == 2 ]] || { echo "usage: $0 /path/to/pinned-h264bsd /new/private/staging-dir" >&2; exit 2; }
dep=$(realpath "$1")
out=$(realpath -m "$2")
[[ ! -e "$out" ]] || { echo "staging directory must not exist" >&2; exit 2; }
cd "$(dirname "$0")/.."
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
python3 tools/prepare_h264bsd.py "$dep" "$w/verified" --mode patched
mkdir -p "$out"/{src,decoder,tests/sh4/decoder,tests/sh4/playback,fixtures}
cp src/*.[ch] "$out/src/"
cp "$w/verified/src/"*.[ch] "$out/decoder/"
cp tests/sh4/decoder/{arena.c,arena.h,io.h,io_host.c} "$out/tests/sh4/decoder/"
cp tests/sh4/playback/lifecycle.c "$out/tests/sh4/playback/"
cp tools/build_r02t_qnx_mock.sh "$out/build.sh"
for fixture in motion multislice; do
    extra=()
    if [[ "$fixture" == multislice ]]; then extra=(-g 12 -slices 4 -crf 28); fi
    ffmpeg -nostdin -v error -f lavfi -i 'testsrc2=size=800x480:rate=30' -frames:v 30 -an -c:v libx264 -threads 1 -profile:v baseline -pix_fmt yuv420p -colorspace smpte170m -color_range tv -color_primaries smpte170m -color_trc smpte170m "${extra[@]}" -f h264 "$w/$fixture.h264"
    python3 tests/sh4/decoder/embed_fixture.py "$w/$fixture.h264" "$out/fixtures/$fixture.c"
    sha256sum "$w/$fixture.h264" | sed "s|$w/||"
done
(cd "$out"; find . -type f ! -name SOURCE_SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SOURCE_SHA256SUMS)
echo "Staged public source and generated fixture inputs. Copy privately into the isolated QNX build host; run sh build.sh /private/staged/native /new/private/output."
