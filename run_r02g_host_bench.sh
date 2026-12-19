#!/bin/bash
set -euo pipefail
dep=$(realpath "${1:?Usage: run_r02g_host_bench.sh /absolute/path/to/h264bsd}")
cd "$(dirname "$0")"
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1
cc=${CC:-cc}
flags=(-std=gnu99 -O2 -Wall -Wextra -Werror)
target=()
runner=()
if [[ ${R02G_I386_EMULATE:-0} == 1 ]]; then
    [[ ${R02G_I386:-0} == 1 ]] || exit 2
    runner=(qemu-i386)
fi
echo "R02G_HOST i386=${R02G_I386:-0} emulated_i386=${R02G_I386_EMULATE:-0}"
if [[ ${R02G_I386:-0} == 1 ]]; then target=(-m32 -DMID_REQUIRE_32BIT); fi
if [[ ${R02G_SANITIZE:-0} == 1 ]]; then flags=(-std=gnu99 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie); fi
"$cc" "${target[@]}" "${flags[@]}" src/mid_posix_clock.c tests/test_mid_posix_clock.c -o "$w/clock"
"${runner[@]}" "$w/clock"
python3 tools/prepare_h264bsd.py "$dep" "$w/verified" --mode patched
decoder="$w/verified/src"
objects=()
# Patched decoder compiled with allocator substitution only in decoder TUs.
for f in "$decoder"/*.c; do
    o="$w/$(basename "$f" .c).o"
    "$cc" "${target[@]}" -I"$decoder" \
        -Dmalloc=r02e_alloc -Dfree=r02e_free \
        "${flags[@]}" -Wno-error -c "$f" -o "$o"
    objects+=("$o")
done
for fixture in motion multislice; do
    bash prepare_r02g_fixture.sh "$w/$fixture" "$fixture"
    "$cc" "${target[@]}" "${flags[@]}" -I"$decoder" -DR02E_ARENA_SIZE=5242880 \
        src/mid_frame.c src/mid_validate.c src/mid_bands.c src/mid_presenter.c src/mid_playback.c src/mid_posix_clock.c \
        tests/sh4/decoder/arena.c bench/playback_bench.c "$w/$fixture/fixture.c" "${objects[@]}" -o "$w/playback"
    "${runner[@]}" "$w/playback" throughput
    "${runner[@]}" "$w/playback" paced
done
echo 'PASS: R02G POSIX host benchmark, both fixtures and modes; not QNX'
