#!/bin/sh
# Compile-only, no GF calls, no target connection, no execution of outputs.
# Run on a licensed QNX 6.3.x Linux development host. The staged directory
# must contain original project sources and verified public decoder/fixtures.
set -eu
[ "$#" -eq 2 ] || { echo "usage: $0 /private/staged/native /new/private/output" >&2; exit 2; }
case "$1:$2" in /*:/*) ;; *) echo "absolute paths required" >&2; exit 2;; esac
[ ! -e "$2" ] || { echo "output must not exist" >&2; exit 2; }
src=$1
out=$2
qcc -V >/dev/null 2>&1 || { echo "QNX compiler not ready" >&2; exit 2; }
mkdir -p "$out/obj"
cd "$src"
compile() {
    qcc -V3.3.5,gcc_ntoshle -Wc,-std=gnu99,-m4 -O2 -D_QNX_SOURCE "$@"
}
for f in decoder/*.c; do
    n=$(basename "$f" .c)
    compile -Dmalloc=r02e_alloc -Dfree=r02e_free -Idecoder -c "$f" -o "$out/obj/decoder-$n.o"
done
for f in src/mid_frame.c src/mid_validate.c src/mid_frame_fast.c src/mid_bands.c src/mid_presenter.c src/mid_playback.c src/mid_mock_gf.c tests/sh4/decoder/arena.c tests/sh4/decoder/io_host.c; do
    n=$(basename "$f" .c)
    compile -Wall -Werror -DR02E_ARENA_SIZE=5242880 -Idecoder -c "$f" -o "$out/obj/client-$n.o"
done
for fixture in motion multislice; do
    compile -c "fixtures/$fixture.c" -o "$out/fixture-$fixture.o"
    for mode in 0 1; do
        compile -Wall -Werror -DR02E_HOST -DR02F_FAULTS="$mode" -DR02S_MOCK_GF -Idecoder -Itests/sh4/decoder -c tests/sh4/playback/lifecycle.c -o "$out/lifecycle-$mode.o"
        qcc -V3.3.5,gcc_ntoshle -Wc,-m4 "$out"/obj/*.o "$out/fixture-$fixture.o" "$out/lifecycle-$mode.o" -o "$out/$fixture-$mode"
        echo "LINKED (not executed): $fixture-$mode"
    done
done
echo "Build complete; audit all four links privately against the exact reference libc. Never deploy these outputs."
