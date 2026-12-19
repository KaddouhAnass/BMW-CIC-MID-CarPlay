#!/bin/sh
# Native compile-only recipe, licensed QNX Momentics 6.3 / SDK host. Never
# transfers or runs a target ELF. No GF, device, flash or vehicle operations.
set -eu
dep=${1:?Usage: build_qnx_playback_bench.sh ABSOLUTE_DECODER_ROOT ABSOLUTE_SELF_GENERATED_FIXTURE_DIR}
fixture=${2:?Prepare a local fixture bundle with prepare_r02g_fixture.sh}
cd "$(dirname "$0")"
: "${QNX_HOST:?Set QNX_HOST to the installed licensed SDK host path}"
: "${QNX_TARGET:?Set QNX_TARGET to the installed licensed SDK target path}"
qcc=${QCC:-$QNX_HOST/usr/bin/qcc}
command -v python3 >/dev/null
command -v readelf >/dev/null
command -v sha256sum >/dev/null
export QNX_HOST QNX_TARGET PATH="$QNX_HOST/usr/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1 LC_ALL=C
# Read-only inventory and independent i386 probe before executing SDK tools.
python3 tools/check_qnx_sdk_layout.py --host "$QNX_HOST" --target "$QNX_TARGET" --qcc "$qcc"
if [ "${QNX_LICENSE_CONFIRMED:-0}" != 1 ]; then
    echo 'Confirm a valid SDK license and isolated build VM; set QNX_LICENSE_CONFIRMED=1 only if true.' >&2
    exit 2
fi
python3 tools/probe_qnx_host.py --qcc "$qcc" --run-qcc
python3 tools/r02g_fixture.py verify "$fixture"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM
python3 tools/prepare_h264bsd.py "$dep" "$work/verified" --mode patched
decoder="$work/verified/src"
variant=3.3.5,gcc_ntoshle
# Build both optimization levels independently. No success artifact directory
# until each executable has passed the static ELF/dependency checks.
build_one(){
    opt=$1
    dest="$work/${opt#-}"
    mkdir "$dest"
    for f in "$decoder"/*.c; do
        name=$(basename "$f" .c)
        "$qcc" "-V$variant" -Wc,-std=gnu99,-m4 "$opt" -D_QNX_SOURCE -I"$decoder" \
            -Dmalloc=r02e_alloc -Dfree=r02e_free -c "$f" -o "$dest/$name.o"
    done
    "$qcc" "-V$variant" -Wc,-std=gnu99,-m4 "$opt" -D_QNX_SOURCE -DMID_REQUIRE_QNX_TARGET \
        -I"$decoder" -DR02E_ARENA_SIZE=5242880 \
        src/mid_frame.c src/mid_validate.c src/mid_bands.c src/mid_presenter.c src/mid_playback.c src/mid_posix_clock.c \
        tests/sh4/decoder/arena.c bench/playback_bench.c "$fixture/fixture.c" "$dest/"*.o -o "$dest/playback_bench"
    "$qcc" "-V$variant" -Wc,-std=gnu99,-m4 "$opt" -D_QNX_SOURCE bench/qnx_abi_smoke.c -o "$dest/qnx_abi_smoke"
    "$qcc" "-V$variant" -Wc,-std=gnu99,-m4 "$opt" -D_QNX_SOURCE \
        src/mid_frame.c src/mid_validate.c src/mid_bands.c src/mid_presenter.c src/mid_playback.c \
        tests/test_mid_playback.c -o "$dest/playback_mock_test"
    "$qcc" "-V$variant" -Wc,-std=gnu99,-m4 "$opt" -D_QNX_SOURCE \
        src/mid_posix_clock.c tests/test_mid_posix_clock.c -o "$dest/posix_clock_test"
    for name in qnx_abi_smoke playback_mock_test posix_clock_test playback_bench; do
        python3 tools/check_qnx_sh4_elf.py --allow-sh3e "$dest/$name"
        python3 tools/check_qnx_runtime_deps.py --allow-sh3e "$dest/$name"
        readelf -h -l -d "$dest/$name" > "$dest/$name.readelf.txt"
    done
}
build_one -O0
build_one -O2
mkdir -p build/qnx-playback
out=$(mktemp -d build/qnx-playback/run.XXXXXX)
for level in O0 O2; do
    mkdir "$out/$level"
    for name in qnx_abi_smoke playback_mock_test posix_clock_test playback_bench; do
        cp "$work/$level/$name" "$work/$level/$name.readelf.txt" "$out/$level/"
    done
done
cp "$fixture/manifest.json" "$out/fixture-manifest.json"
(cd "$out"; sha256sum O0/* O2/* fixture-manifest.json > SHA256SUMS)
echo "COMPILE-ONLY output: $out. Verify on a legally licensed isolated spare-target lab; never flash or execute in-car."
