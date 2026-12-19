#!/bin/sh
# PREPARES OFFLINE EXECUTABLES ONLY. No vehicle access, no deployment.
# Run in an isolated build VM with a valid licensed QNX Momentics SDK.
set -eu
cd "$(dirname "$0")"
: "${QNX_HOST:?Set QNX_HOST to the installed licensed SDK host path}"
: "${QNX_TARGET:?Set QNX_TARGET to the installed licensed SDK target path}"
qcc="${QCC:-$QNX_HOST/usr/bin/qcc}"
test -x "$qcc" || { echo "qcc is missing/not executable: $qcc" >&2; exit 2; }
test -d "$QNX_TARGET/shle" || { echo "Missing QNX little-endian SH target sysroot" >&2; exit 2; }
command -v readelf >/dev/null
command -v python3 >/dev/null
interp=$(readelf -l "$qcc" 2>/dev/null | sed -n 's/.*Requesting program interpreter: \(.*\)\].*/\1/p')
if [ -n "$interp" ] && [ ! -e "$interp" ]; then
    echo "Missing qcc host interpreter $interp; use a compatible licensed SDK VM" >&2
    exit 2
fi
export QNX_HOST QNX_TARGET
export PATH="$QNX_HOST/usr/bin:$PATH"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM
# Explicitly select compiler 3.3.5 and target from the inspected SDK config.
variant=${QNX_SH_VARIANT:-3.3.5,gcc_ntoshle}
"$qcc" "-V$variant" -Wc,-std=gnu99 -O2 -D_QNX_SOURCE \
    src/mid_frame.c src/mid_frame_fast.c bench/convert_bench.c \
    -o "$work/convert_bench"
python3 tools/check_qnx_sh4_elf.py "$work/convert_bench"
# Optional separate pinned open-source decoder sources. No network.
case ${1:-} in
    "") ;;
    *) decoder="$1/src"
       test -f "$decoder/h264bsd_decoder.h"
       "$qcc" "-V$variant" -Wc,-std=gnu99 -O2 -D_QNX_SOURCE -I"$decoder" \
           src/mid_frame.c src/mid_frame_fast.c bench/decode_bench.c "$decoder"/*.c \
           -o "$work/decode_bench"
       python3 tools/check_qnx_sh4_elf.py "$work/decode_bench" ;;
esac
mkdir -p build/qnx-sh4
# Publish only validated local executables and report their hashes; never
# transfer or execute them on an ECU from this script.
for name in convert_bench decode_bench; do
    if [ -f "$work/$name" ]; then
        cp "$work/$name" "build/qnx-sh4/$name"
        sha256sum "build/qnx-sh4/$name"
    fi
done
echo 'Offline build only; not a flash image or proof of ABI compatibility.'
