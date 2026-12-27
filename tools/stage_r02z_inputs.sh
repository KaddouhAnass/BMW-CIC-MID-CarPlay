#!/bin/bash
# Stage a private, license-preserving source bundle for the offline QNX SDK VM.
# No proprietary files, executable firmware, or target commands are included.
set -euo pipefail
export LC_ALL=C
dep=$(realpath "${1:?Usage: $0 /path/to/pinned/h264bsd /new/staging/directory}")
out=$(realpath -m "${2:?Provide a new staging directory}")
cd "$(dirname "$0")/.."
mkdir "$out"
cp -r src tests "$out/"
mkdir "$out/tools" "$out/generated"
cp tools/prepare_r02z_native.sh "$out/tools/"
python3 tools/prepare_h264bsd.py "$dep" "$out/prepared_decoder" --mode patched
for fixture in motion multislice; do
    extra=()
    [[ $fixture != multislice ]] || extra=(-g 12 -slices 4 -crf 28)
    ffmpeg -nostdin -v error -f lavfi -i 'testsrc2=size=800x480:rate=30' \
        -frames:v 30 -an -c:v libx264 -threads 1 -profile:v baseline \
        -pix_fmt yuv420p -colorspace smpte170m -color_range tv \
        -color_primaries smpte170m -color_trc smpte170m "${extra[@]}" \
        -f h264 "$out/generated/$fixture.h264"
    python3 tests/sh4/decoder/embed_fixture.py \
        "$out/generated/$fixture.h264" "$out/generated/$fixture.c"
done
sha256sum "$out"/generated/*.h264
echo "Prepared sources only. Transfer securely to authorized, offline SDK host."
