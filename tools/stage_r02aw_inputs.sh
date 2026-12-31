#!/bin/bash
# Prepare only public project sources and locally generated trusted fixtures.
# No vendor SDK, reference firmware, target execution or device access.
set -euo pipefail
export LC_ALL=C
dep=$(realpath "${1:?Usage: $0 /path/to/pinned/h264bsd /new/staging}")
out=$(realpath -m "${2:?Provide a new staging directory}")
cd "$(dirname "$0")/.."
mkdir "$out"
mkdir -p "$out/src" "$out/tests/sh4/decoder" "$out/tools" "$out/generated"
for module in mid_gf_pipeline mid_gf_memory mid_gf_sync mid_frame mid_frame_fast mid_validate mid_bands mid_stream mid_nal_stream mid_stream_session mid_scheduler mid_frame_slot; do
    cp "src/$module.c" "src/$module.h" "$out/src/"
done
cp src/mid_bounds.h src/mid_gf_guard.h "$out/src/"
cp tests/r02y_decode.c tests/r02y_ram_model.c tests/r02y_ram_model.h tests/r02av_scheduled.inc tests/r02aw_native_abi.c "$out/tests/"
cp tests/sh4/decoder/{arena.c,arena.h,io_host.c,io.h} "$out/tests/sh4/decoder/"
cp tools/prepare_r02aw_native.sh "$out/tools/"
python3 tools/prepare_h264bsd.py "$dep" "$out/prepared_decoder" --mode patched
for fixture in motion multislice; do
    extra=(); filter='testsrc2=size=800x480:rate=30'
    if [[ "$fixture" == multislice ]]; then extra=(-g 12 -slices 4 -crf 28); else filter+=',hflip'; fi
    ffmpeg -nostdin -v error -f lavfi -i "$filter" -frames:v 30 -an -c:v libx264 -threads 1 -profile:v baseline -pix_fmt yuv420p -colorspace smpte170m -color_range tv -color_primaries smpte170m -color_trc smpte170m "${extra[@]}" -f h264 "$out/generated/$fixture.h264"
done
python3 tests/r02as_fixtures.py "$out/generated/multislice.h264" "$out/generated/motion.h264" "$out/generated/session.c" "$out/generated/session.json"
# MD5 only checks accidental corruption during offline transfer. SHA-256
# and the pinned Git source lock are checked on the modern staging host.
(cd "$out"; find src tests tools generated prepared_decoder -type f -print0 | sort -z | xargs -0 md5sum > inputs.md5; find src tests tools generated prepared_decoder -type f -print0 | sort -z | xargs -0 sha256sum > inputs.sha256)
echo "Prepared $(wc -l < "$out/inputs.sha256") private build inputs; no SDK files."
