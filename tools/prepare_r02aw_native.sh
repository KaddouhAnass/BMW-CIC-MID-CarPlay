#!/bin/sh
# Run only on an authorized, isolated licensed QNX Momentics Linux/i386 host.
# Produces private compile-only test binaries, never invokes them.
set -eu
cd "$(dirname "$0")/.."
out=${1:?Usage: tools/prepare_r02aw_native.sh /absolute/new/output}
case "$out" in /*) ;; *) echo "Use absolute new output directory" >&2; exit 2;; esac
[ "${QNX_LICENSE_CONFIRMED:-0}" = 1 ] || { echo "Confirm licensed SDK authorization first" >&2; exit 2; }
sdk=${QNX_HOST:?Source the licensed SDK configuration}
: "${QNX_TARGET:?Source the licensed SDK configuration}"
QCC="$sdk/usr/bin/qcc"
test -x "$QCC"
md5sum -c inputs.md5 > /dev/null
mkdir "$out"
compiler=3.3.5,gcc_ntoshle
"$QCC" -V > "$out/qcc-variants.txt" 2>&1 || :
grep -F "$compiler" "$out/qcc-variants.txt" > /dev/null
compile() {
    "$QCC" -V"$compiler" -Wc,-std=gnu99,-m4 -D_QNX_SOURCE "$@"
}
src="src/mid_gf_pipeline.c src/mid_gf_memory.c src/mid_gf_sync.c src/mid_frame.c src/mid_frame_fast.c src/mid_validate.c src/mid_bands.c src/mid_stream.c src/mid_nal_stream.c src/mid_stream_session.c src/mid_scheduler.c src/mid_frame_slot.c tests/r02y_ram_model.c tests/sh4/decoder/arena.c tests/sh4/decoder/io_host.c"
# The actual compiler must accept native SH4/LE QNX and 32-bit ABI macros.
compile -O0 -Wall -Werror -c tests/r02aw_native_abi.c -o "$out/native-abi.o"
for opt in O0 O2; do
    obj="$out/obj-$opt"; mkdir "$obj"; common=
    for f in prepared_decoder/src/*.c; do
        name=$(basename "$f" .c)
        compile -"$opt" -Dmalloc=r02e_alloc -Dfree=r02e_free -Iprepared_decoder/src -c "$f" -o "$obj/$name.o"
        common="$common $obj/$name.o"
    done
    for f in $src; do
        name=$(basename "$f" .c)
        compile -"$opt" -Wall -Werror -DMID_BAND_FAST -DR02E_ARENA_SIZE=5242880 -Iprepared_decoder/src -c "$f" -o "$obj/$name.o"
        common="$common $obj/$name.o"
    done
    compile -"$opt" -c generated/session.c -o "$obj/fixture.o"
    for profile in 0 1 2 3; do
        echo "R02AW_NATIVE_LINK opt=$opt case=$profile"
        compile -"$opt" -Wall -Werror -DR02E_HOST -DR02Y_PRIORITY=1 -DR02AR_STREAM -DR02AR_FRAGMENT=1 -DR02AS_SESSION -DR02AV_SCHEDULED -DR02AV_CASE="$profile" -Iprepared_decoder/src -c tests/r02y_decode.c -o "$obj/decode.o"
        "$QCC" -V"$compiler" -Wc,-m4 $common "$obj/fixture.o" "$obj/decode.o" -o "$out/scheduled-$opt-c$profile"
    done
    rm -rf "$obj"
done
(cd "$out"; md5sum scheduled-* native-abi.o > outputs.md5)
echo "R02AW_NATIVE_LINK_PASS 8 compile-only outputs"
