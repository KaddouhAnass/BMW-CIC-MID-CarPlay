#!/bin/sh
# Compile-only, isolated licensed legacy i386 guest. Run from a PRIVATE staged
# bundle containing src/, bench/, tests/, decoder/src/ (pinned patched), and
# motion/fixture.c and multislice/fixture.c (locally generated/verified).
# Host must independently verify each staged source AND every resulting ELF.
# Does not execute target ELFs, transfer to ECU, touch graphics or flash.
set -eu
: "${QNX_HOST:?Set installed authorized SDK host path}"
: "${QNX_TARGET:?Set installed authorized SDK target path}"
[ "${QNX_LICENSE_CONFIRMED:-0}" = 1 ] || { echo 'Confirm license and isolated guest first' >&2; exit 2; }
export QNX_HOST QNX_TARGET
PATH="$QNX_HOST/usr/bin:$PATH";export PATH
qcc="$QNX_HOST/usr/bin/qcc"
test -x "$qcc";test -d "$QNX_TARGET/shle"
# Refuse existing output, so no stale result can be mistaken for success.
mkdir output
mkdir output/objects
variant=3.3.5,gcc_ntoshle
for f in decoder/src/*.c; do
    name=$(basename "$f" .c)
    "$qcc" "-V$variant" -Wc,-std=gnu99,-m4 -O2 -D_QNX_SOURCE -Idecoder/src \
        -Dmalloc=r02e_alloc -Dfree=r02e_free -c "$f" -o "output/objects/$name.o"
done
for fixture in motion multislice; do
    test -f "$fixture/fixture.c"
    mkdir "output/$fixture"
    for profile in baseline full_ref full_lut digest_ref digest_lut; do
        cap=4718592;opts=''
        case "$profile" in
            baseline) cap=5242880;;
            full_ref) ;;
            full_lut) opts='-DMID_BAND_FAST';;
            digest_ref) cap=3145728;opts='-DMID_BENCH_DIGEST_ONLY';;
            digest_lut) cap=3145728;opts='-DMID_BENCH_DIGEST_ONLY -DMID_BAND_FAST';;
        esac
        # opts is an internal fixed allowlist, not external input.
        "$qcc" "-V$variant" -Wc,-std=gnu99,-m4 -O2 -D_QNX_SOURCE -DMID_REQUIRE_QNX_TARGET \
            $opts -DR02E_ARENA_SIZE="$cap" -Idecoder/src \
            src/mid_frame.c src/mid_frame_fast.c src/mid_validate.c src/mid_bands.c src/mid_presenter.c src/mid_digest_sink.c \
            src/mid_playback.c src/mid_posix_clock.c tests/sh4/decoder/arena.c bench/playback_bench.c \
            "$fixture/fixture.c" output/objects/*.o -o "output/$fixture/$profile"
        echo "COMPILE-ONLY $fixture/$profile linked"
    done
done
