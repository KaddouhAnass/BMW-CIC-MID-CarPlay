#!/bin/sh
# Build on the licensed Linux/i386 QNX Momentics host only. Private RAM model.
# Input: repository plus privately prepared decoder and generated fixtures.
# Output: binaries and logs, NOT for installation on a head unit.
set -eu
cd "$(dirname "$0")/.."
out=${1:?Usage: tools/prepare_r02z_native.sh /new/output/dir}
case "$out" in /*) ;; *) echo "Use absolute output dir" >&2; exit 2;; esac
mkdir "$out"
sdk=${QNX_HOST:?Source the licensed QNX SDK environment first}
: "${QNX_TARGET:?Source the licensed QNX SDK environment first}"
QCC="$sdk/usr/bin/qcc"
compiler=${R02Z_QCC_VARIANT:-3.3.5,gcc_ntoshle}
"$QCC" -V 2>&1 || :
src="src/mid_gf_pipeline.c src/mid_gf_memory.c src/mid_gf_sync.c src/mid_frame.c src/mid_frame_fast.c src/mid_validate.c src/mid_bands.c tests/r02y_ram_model.c"
test -f prepared_decoder/src/h264bsd_decoder.c
test -f generated/motion.c
test -f generated/multislice.c
compile() {
    "$QCC" -V"$compiler" -Wc,-std=gnu99,-m4 -D_QNX_SOURCE "$@"
}
for opt in O0 O2; do
    for mode in reference fast; do
        extra=
        [ "$mode" != fast ] || extra=-DMID_BAND_FAST
        echo "UNIT $opt $mode"
        compile -"$opt" -Wall -Werror $extra $src tests/test_mid_gf_pipeline.c -o "$out/unit-${opt}-${mode}"
    done
    obj="$out/obj-$opt"
    mkdir "$obj"
    common=
    for f in prepared_decoder/src/*.c; do
        name=$(basename "$f" .c)
        compile -"$opt" -Dmalloc=r02e_alloc -Dfree=r02e_free -Iprepared_decoder/src -c "$f" -o "$obj/$name.o"
        common="$common $obj/$name.o"
    done
    for f in $src tests/sh4/decoder/arena.c tests/sh4/decoder/io_host.c; do
        name=$(basename "$f" .c)
        compile -"$opt" -Wall -Werror -DMID_BAND_FAST -DR02E_ARENA_SIZE=5242880 -Iprepared_decoder/src -c "$f" -o "$obj/$name.o"
        common="$common $obj/$name.o"
    done
    for fixture in motion multislice; do
        compile -"$opt" -c "generated/$fixture.c" -o "$obj/fixture.o"
        for mode in 0 1; do
            echo "DECODE $opt $fixture priority=$mode"
            compile -"$opt" -DR02E_HOST -DR02Y_PRIORITY="$mode" -Wall -Werror -Iprepared_decoder/src -c tests/r02y_decode.c -o "$obj/decode.o"
            "$QCC" -V"$compiler" -Wc,-m4 $common "$obj/fixture.o" "$obj/decode.o" -o "$out/decode-${opt}-${fixture}-p${mode}"
        done
    done
    rm -rf "$obj"
done
echo "PASS: all 12 QNX native builds linked; no target execution"
