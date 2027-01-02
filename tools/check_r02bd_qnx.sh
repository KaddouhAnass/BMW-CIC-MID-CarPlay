#!/bin/sh
# Offline licensed QNX SDK only; four compile-only objects per mode.
set -eu
[ "${QNX_LICENSE_CONFIRMED:-}" = 1 ] || { echo 'Authorized QNX SDK required' >&2; exit 1; }
[ "$#" = 2 ] || { echo 'usage: check_r02bd_qnx.sh STAGED_ROOT NEW_OUTPUT_DIR' >&2; exit 1; }
stage="$1"
out="$2"
command -v qcc >/dev/null
[ -f "$stage/tests/r02bb_bitstream.c" ]
mkdir "$out"
for mode in baseline inline show-only flush-only; do
    src="$stage/$mode/src"
    [ -f "$src/h264bsd_stream.h" ] && [ -f "$src/h264bsd_stream.c" ]
    mkdir "$out/$mode"
    def=
    [ "$mode" = baseline ] || def=-DR02BB_INLINE_BITS
    for f in h264bsd_stream h264bsd_cavlc h264bsd_vlc; do
        qcc -V3.3.5,gcc_ntoshle -Wc,-std=gnu99,-m4 -O2 $def -I"$src" \
            -c "$src/$f.c" -o "$out/$mode/$f.o"
    done
    qcc -V3.3.5,gcc_ntoshle -Wc,-std=gnu99,-m4 -O2 $def -I"$src" \
        -c "$stage/tests/r02bb_bitstream.c" -o "$out/$mode/bitstream_boundary.o"
    (cd "$out/$mode" && md5sum bitstream_boundary.o h264bsd_cavlc.o h264bsd_stream.o h264bsd_vlc.o > MD5SUMS)
    echo "PASS compile-only $mode"
done
