#!/bin/bash
# Synthetic offline host comparison; never target execution or GF access.
set -euo pipefail
dep=$(realpath "${1:?Usage: run_r02m_profiles.sh /absolute/path/to/h264bsd}")
cd "$(dirname "$0")"
w=$(mktemp -d);trap 'rm -rf "$w"' EXIT
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1
cc=${CC:-cc}; flags=(-std=gnu99 -O2 -Wall -Wextra -Werror); target=(); runner=()
if [[ ${R02M_I386:-0} == 1 ]]; then target=(-m32 -DMID_REQUIRE_32BIT); fi
if [[ ${R02M_I386_EMULATE:-0} == 1 ]]; then [[ ${R02M_I386:-0} == 1 ]] || exit 2; runner=(qemu-i386); fi
if [[ ${R02M_SANITIZE:-0} == 1 ]]; then flags=(-std=gnu99 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie); fi
repeats=${R02M_REPEATS:-3}; [[ $repeats =~ ^[1-5]$ ]] || exit 2
common=(src/mid_frame.c src/mid_frame_fast.c src/mid_validate.c src/mid_bands.c src/mid_presenter.c src/mid_digest_sink.c)
for variant in ref lut; do
    opt=(); if [[ $variant == lut ]]; then opt=(-DMID_BAND_FAST); fi
    "$cc" "${target[@]}" "${flags[@]}" "${opt[@]}" "${common[@]}" tests/test_mid_digest_sink.c -o "$w/sink"
    "${runner[@]}" "$w/sink"
    "$cc" "${target[@]}" "${flags[@]}" "${opt[@]}" "${common[@]}" tests/test_mid_bands.c -o "$w/bands"
    "${runner[@]}" "$w/bands"
done
python3 tools/prepare_h264bsd.py "$dep" "$w/verified" --mode patched
decoder="$w/verified/src";objects=()
for f in "$decoder"/*.c; do
    o="$w/$(basename "$f" .c).o"
    "$cc" "${target[@]}" "${flags[@]}" -I"$decoder" -Wno-error -Dmalloc=r02e_alloc -Dfree=r02e_free -c "$f" -o "$o"
    objects+=("$o")
done
for fixture in motion multislice; do
    bash prepare_r02g_fixture.sh "$w/$fixture" "$fixture"
    for profile in baseline full_ref full_lut digest_ref digest_lut; do
        cap=4718592; opts=()
        case "$profile" in
          baseline) cap=5242880;;
          full_ref) ;;
          full_lut) opts=(-DMID_BAND_FAST);;
          digest_ref) cap=3145728;opts=(-DMID_BENCH_DIGEST_ONLY);;
          digest_lut) cap=3145728;opts=(-DMID_BENCH_DIGEST_ONLY -DMID_BAND_FAST);;
        esac
        "$cc" "${target[@]}" "${flags[@]}" "${opts[@]}" -I"$decoder" -DR02E_ARENA_SIZE="$cap" \
            "${common[@]}" src/mid_playback.c src/mid_posix_clock.c tests/sh4/decoder/arena.c \
            bench/playback_bench.c "$w/$fixture/fixture.c" "${objects[@]}" -o "$w/$profile"
    done
    for ((i=1;i<=repeats;i++)); do
        # Reverse alternate repetitions to reduce systematic timing-order bias.
        order=(baseline full_ref full_lut digest_ref digest_lut)
        if ((i%2==0)); then order=(digest_lut digest_ref full_lut full_ref baseline); fi
        for profile in "${order[@]}"; do
            echo "R02M profile=$profile fixture=$fixture repetition=$i"
            "${runner[@]}" "$w/$profile" throughput
        done
    done
    for profile in baseline full_ref full_lut digest_ref digest_lut; do
        echo "R02M profile=$profile fixture=$fixture repetition=paced"
        "${runner[@]}" "$w/$profile" paced
    done
done
echo 'PASS: R02M host profile matrix; digest-only is not a display backend, timings are not target FPS'
