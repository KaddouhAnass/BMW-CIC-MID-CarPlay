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
export QNX_HOST QNX_TARGET
export PATH="$QNX_HOST/usr/bin:$PATH"
# Independent i386 execution test catches a missing compatibility kernel
# even if the dynamic loader is installed. Deliberately fails closed.
python3 tools/probe_qnx_host.py --qcc "$qcc" --run-qcc
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM
# Explicitly select compiler 3.3.5 and target from the inspected SDK config.
variant=${QNX_SH_VARIANT:-3.3.5,gcc_ntoshle}
opt=${QNX_OPT:--O2}
case "$opt" in -O0|-O2) ;; *) echo 'QNX_OPT must be -O0 or -O2' >&2; exit 2;; esac
echo "QNX optimization: $opt (unverified on target)"
"$qcc" "-V$variant" -Wc,-std=gnu99,-m4 "$opt" -D_QNX_SOURCE \
    bench/qnx_abi_smoke.c -o "$work/qnx_abi_smoke"
python3 tools/check_qnx_sh4_elf.py --allow-sh3e "$work/qnx_abi_smoke"
"$qcc" "-V$variant" -Wc,-std=gnu99,-m4 "$opt" -D_QNX_SOURCE \
    src/mid_frame.c src/mid_validate.c src/mid_bands.c bench/band_bench.c -o "$work/band_bench"
python3 tools/check_qnx_sh4_elf.py --allow-sh3e "$work/band_bench"
"$qcc" "-V$variant" -Wc,-std=gnu99,-m4 "$opt" -D_QNX_SOURCE \
    src/mid_frame.c src/mid_validate.c src/mid_bands.c src/mid_presenter.c tests/test_mid_presenter.c \
    -o "$work/presenter_mock_test"
python3 tools/check_qnx_sh4_elf.py --allow-sh3e "$work/presenter_mock_test"
"$qcc" "-V$variant" -Wc,-std=gnu99,-m4 "$opt" -D_QNX_SOURCE \
    src/mid_frame.c src/mid_validate.c src/mid_frame_fast.c bench/convert_bench.c \
    -o "$work/convert_bench"
python3 tools/check_qnx_sh4_elf.py --allow-sh3e "$work/convert_bench"
# Optional separate pinned open-source decoder sources. No network.
case ${1:-} in
    "") ;;
    *) python3 tools/prepare_h264bsd.py "$1" "$work/verified" --mode "${H264BSD_MODE:-patched}"
       decoder="$work/verified/src"
       "$qcc" "-V$variant" -Wc,-std=gnu99,-m4 "$opt" -D_QNX_SOURCE -I"$decoder" \
           src/mid_frame.c src/mid_validate.c src/mid_frame_fast.c src/mid_bands.c bench/decode_bench.c "$decoder"/*.c \
           -o "$work/decode_bench"
       python3 tools/check_qnx_sh4_elf.py --allow-sh3e "$work/decode_bench" ;;
esac
mkdir -p build/qnx-sh4
# Publish only validated local executables and report their hashes; never
# transfer or execute them on an ECU from this script.
# Unique output directory prevents stale executables from being mistaken
# for a successful build of the current sources.
output=$(mktemp -d build/qnx-sh4/run.XXXXXX)
for name in qnx_abi_smoke band_bench presenter_mock_test convert_bench decode_bench; do
    if [ -f "$work/$name" ]; then
        cp "$work/$name" "$output/$name"
        sha256sum "$output/$name"
    fi
done
echo 'Offline build only; not a flash image or proof of ABI compatibility.'
