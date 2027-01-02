#!/bin/sh
# PRIVATE compile-only procedure: run only inside a licensed SDK environment.
# Stage with tools/prepare_r02bb.py on the modern host first.
set -eu
[ "${QNX_LICENSE_CONFIRMED:-}" = 1 ] || { echo 'Authorized QNX SDK required' >&2; exit 1; }
[ "$#" = 2 ] || { echo 'usage: check_r02bb_qnx.sh PREPARED_CANDIDATE NEW_OUTPUT_DIR' >&2; exit 1; }
src="$1/src"
out="$2"
[ -f "$src/h264bsd_stream.h" ] && [ -f "$src/h264bsd_stream.c" ] || exit 1
[ -f tests/r02bb_bitstream.c ] || { echo 'Run from staged project root' >&2; exit 1; }
command -v qcc >/dev/null
mkdir "$out"
# No linking or runtime action: inspect the untouched ET_REL objects offline.
for f in h264bsd_stream h264bsd_cavlc h264bsd_vlc; do
    qcc -V3.3.5,gcc_ntoshle -Wc,-std=gnu99,-m4 -O2 \
        -DR02BB_INLINE_BITS -I"$src" -c "$src/$f.c" -o "$out/$f.o"
done
qcc -V3.3.5,gcc_ntoshle -Wc,-std=gnu99,-m4 -O2 \
    -DR02BB_INLINE_BITS -I"$src" -c tests/r02bb_bitstream.c -o "$out/bitstream_boundary.o"
(cd "$out" && md5sum h264bsd_stream.o h264bsd_cavlc.o h264bsd_vlc.o bitstream_boundary.o > MD5SUMS)
echo 'Compile-only objects created; transfer privately for strict ELF/object review. Not executable.'
