#!/bin/bash
# Local, generated fixtures only. No QNX, GF, vehicle or network operations.
set -euo pipefail
dep=$(realpath "${1:?Usage: run_r02y_pipeline_tests.sh /absolute/path/to/pinned/h264bsd [host|sh4] [direct|stream|session|endurance|scheduled]}")
arch=${2:-host}
input_mode=${3:-direct}
case "$input_mode" in direct|stream|session|endurance|scheduled) ;; *) echo "Unknown input mode" >&2; exit 2;; esac
candidate_flags=()
case "${R02AY_CONST_TABLES:-0}" in
    0) ;;
    1) [[ "$input_mode" == scheduled ]] || { echo "R02AY candidate requires scheduled mode" >&2; exit 2; }; candidate_flags=(-DMID_FAST_CONST_TABLES);;
    *) echo "Invalid R02AY_CONST_TABLES" >&2; exit 2;;
esac
cd "$(dirname "$0")"
w=$(mktemp -d);trap 'rm -rf "$w"' EXIT
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1 ASAN_OPTIONS=detect_leaks=0
ulimit -c 0
hostcc=${CC:-cc}
sources=(src/mid_gf_pipeline.c src/mid_gf_memory.c src/mid_gf_sync.c src/mid_frame.c src/mid_frame_fast.c src/mid_validate.c src/mid_bands.c tests/r02y_ram_model.c)
if [[ "$input_mode" == direct ]]; then
for variant in reference fast; do
    extra=()
    [[ $variant != fast ]] || extra=(-DMID_BAND_FAST)
    "$hostcc" -std=c99 -O2 -Wall -Wextra -Werror -pedantic "${extra[@]}" "${sources[@]}" tests/test_mid_gf_pipeline.c -o "$w/unit"
    echo "UNIT optimized $variant";"$w/unit"
    "$hostcc" -std=c99 -O1 -g -Wall -Wextra -Werror -pedantic -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie "${extra[@]}" "${sources[@]}" tests/test_mid_gf_pipeline.c -o "$w/unit"
    echo "UNIT sanitized $variant";"$w/unit"
done
elif [[ "$arch" == host ]]; then
    for kind in optimized sanitized; do
        uflags=(-O2)
        [[ "$kind" != sanitized ]] || uflags=(-O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie)
        if [[ "$input_mode" == session || "$input_mode" == endurance || "$input_mode" == scheduled ]]; then
            "$hostcc" -std=c99 -Wall -Wextra -Werror -pedantic "${uflags[@]}" src/mid_stream.c src/mid_nal_stream.c src/mid_stream_session.c tests/test_mid_stream_session.c -o "$w/nal-unit"
            echo "R02AS_UNIT $kind"; "$w/nal-unit"
        else
            "$hostcc" -std=c99 -Wall -Wextra -Werror -pedantic "${uflags[@]}" src/mid_stream.c src/mid_nal_stream.c tests/test_mid_nal_stream.c -o "$w/nal-unit"
            echo "R02AR_UNIT $kind"; "$w/nal-unit"
        fi
    done
fi
if [[ "$input_mode" != direct ]]; then
    sources+=(src/mid_stream.c src/mid_nal_stream.c)
fi
[[ "$input_mode" != session && "$input_mode" != endurance && "$input_mode" != scheduled ]] || sources+=(src/mid_stream_session.c)
if [[ "$input_mode" == scheduled ]]; then
    sources+=(src/mid_scheduler.c src/mid_frame_slot.c)
    if [[ "$arch" == host ]]; then
        for kind in optimized sanitized; do
            uflags=(-O2)
            [[ "$kind" != sanitized ]] || uflags=(-O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie)
            "$hostcc" -std=c99 -Wall -Wextra -Werror -pedantic "${uflags[@]}" src/mid_frame_slot.c tests/test_mid_frame_slot.c -o "$w/slot-unit"
            echo "R02AV_SLOT $kind"; "$w/slot-unit"
        done
    fi
fi
python3 tools/prepare_h264bsd.py "$dep" "$w/verified" --mode patched
decoder="$w/verified/src"
"$hostcc" -std=c99 -O2 -Wall -Wextra -Werror tests/sh4/decoder/reference_pack.c -o "$w/reference_pack"
for fixture in motion multislice; do
    extra=()
    [[ "$fixture" != multislice ]] || extra=(-g 12 -slices 4 -crf 28)
    filter='testsrc2=size=800x480:rate=30'
    if [[ ( "$input_mode" == session || "$input_mode" == endurance || "$input_mode" == scheduled ) && "$fixture" == motion ]]; then filter+=',hflip';fi
    ffmpeg -nostdin -v error -f lavfi -i "$filter" -frames:v 30 -an -c:v libx264 -threads 1 -profile:v baseline -pix_fmt yuv420p -colorspace smpte170m -color_range tv -color_primaries smpte170m -color_trc smpte170m "${extra[@]}" -f h264 "$w/$fixture.h264"
    ffmpeg -nostdin -v error -i "$w/$fixture.h264" -pix_fmt yuv420p -f rawvideo "$w/$fixture.yuv"
    "$w/reference_pack" < "$w/$fixture.yuv" > "$w/$fixture.argb"
    if [[ "$input_mode" == stream ]]; then
        python3 tests/r02ar_fixture.py "$w/$fixture.h264" "$w/$fixture.c" "$w/$fixture.json"
    elif [[ "$input_mode" == direct ]]; then
        python3 tests/sh4/decoder/embed_fixture.py "$w/$fixture.h264" "$w/$fixture.c"
    fi
done
fixtures=(motion multislice)
if [[ "$input_mode" == session || "$input_mode" == endurance || "$input_mode" == scheduled ]]; then
    python3 tests/r02as_fixtures.py "$w/multislice.h264" "$w/motion.h264" "$w/session.c" "$w/session.json"
    fixtures=(session)
fi
if [[ "$input_mode" == endurance ]]; then
    ffmpeg -nostdin -v error -f lavfi -i "testsrc2=size=800x480:rate=30,vflip" -frames:v 180 -an -c:v libx264 -threads 1 -profile:v baseline -g 30 -pix_fmt yuv420p -colorspace smpte170m -color_range tv -color_primaries smpte170m -color_trc smpte170m -f h264 "$w/long.h264"
    ffmpeg -nostdin -v error -i "$w/long.h264" -pix_fmt yuv420p -f rawvideo "$w/long.yuv"
    "$hostcc" -std=c99 -O2 -Wall -Wextra -Werror -DR02_REFERENCE_FRAMES=180 tests/sh4/decoder/reference_pack.c -o "$w/reference_pack_long"
    "$w/reference_pack_long" < "$w/long.yuv" > "$w/long.argb"
    python3 tests/r02at_fixtures.py "$w/session.c" "$w/session.json" "$w/long.h264"
fi
case "$arch" in
    host) variants=(optimized sanitized);;
    sh4) variants=(strict-sh4);;
    *) echo "Unknown architecture: $arch" >&2;exit 2;;
esac
check_elf(){
    local h
    h=$(readelf -h "$1")
    grep -q 'Class:.*ELF32' <<< "$h"
    grep -q 'Data:.*little endian' <<< "$h"
    grep -Eq 'Machine:.*(SuperH|Renesas)' <<< "$h"
    grep -Eq 'Flags:.*0x9, sh4[[:space:]]*$' <<< "$h"
}
for variant in "${variants[@]}"; do
    case "$variant" in
        optimized)
            cc=$hostcc;flags=(-O2);linkflags=();runner=()
            io=tests/sh4/decoder/io_host.c;fixtflags=(-DR02E_HOST)
            ptrsize=$(python3 -c 'import struct;print(struct.calcsize("P"))');;
        sanitized)
            cc=$hostcc;flags=(-O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -fno-pie)
            linkflags=(-fsanitize=address,undefined -no-pie);runner=()
            io=tests/sh4/decoder/io_host.c;fixtflags=(-DR02E_HOST)
            ptrsize=$(python3 -c 'import struct;print(struct.calcsize("P"))');;
        strict-sh4)
            cc=${SH4_CC:-sh4-linux-gnu-gcc};qemu=${SH4_QEMU:-qemu-sh4}
            flags=(-O2 -m4 -ml -Wa,--isa=sh4 -mdiv=call-div1 -ffreestanding -fno-builtin -fno-pie -fno-stack-protector)
            linkflags=(-m4 -ml -nostdlib -static -no-pie -Wl,-e,_start)
            runner=("$qemu");ptrsize=4
            io=tests/sh4/decoder/io_sh4.c;fixtflags=()
            "$qemu" --version;;
    esac
    "$cc" --version | head -1
    mkdir "$w/$variant";obj="$w/$variant";common=()
    for f in "$decoder"/*.c; do
        name=$(basename "$f" .c)
        "$cc" "${flags[@]}" -std=c99 -Dmalloc=r02e_alloc -Dfree=r02e_free -I"$decoder" -c "$f" -o "$obj/$name.o"
        [[ "$arch" != sh4 ]] || check_elf "$obj/$name.o"
        common+=("$obj/$name.o")
    done
    for f in "${sources[@]}" tests/sh4/decoder/arena.c "$io"; do
        name=$(basename "$f" .c)
        "$cc" "${flags[@]}" -std=c99 -Wall -Wextra -Werror -DMID_BAND_FAST "${candidate_flags[@]}" -DR02E_ARENA_SIZE=5242880 -I"$decoder" -c "$f" -o "$obj/$name.o"
        [[ "$arch" != sh4 ]] || check_elf "$obj/$name.o"
        common+=("$obj/$name.o")
    done
    if [[ "$arch" == sh4 ]]; then
        "$cc" -m4 -ml -Wa,--isa=sh4 -fno-pie -c tests/sh4/start.S -o "$obj/start.o"
        "$cc" -m4 -ml -Wa,--isa=sh4 -fno-pie -c tests/sh4/decoder/write.S -o "$obj/write.o"
        common+=("$obj/start.o" "$obj/write.o")
    fi
    for fixture in "${fixtures[@]}"; do
        "$cc" "${flags[@]}" -std=c99 -c "$w/$fixture.c" -o "$obj/fixture.o"
        [[ "$arch" != sh4 ]] || check_elf "$obj/fixture.o"
        profiles=(0)
        [[ "$input_mode" != stream ]] || profiles=(0 1)
        modes=(0 1)
        if [[ "$input_mode" == session ]]; then modes=(1);profiles=(0 1 2 3 4 5 6 7);fi
        if [[ "$input_mode" == endurance ]]; then modes=(1);profiles=(0);fi
        if [[ "$input_mode" == scheduled ]]; then modes=(1);profiles=(0 1 2 3);fi
        for mode in "${modes[@]}"; do
          for profile in "${profiles[@]}"; do
            streamflags=()
            [[ "$input_mode" != stream ]] || streamflags=(-DR02AR_STREAM -DR02AR_FRAGMENT="$profile")
            [[ "$input_mode" != session ]] || streamflags=(-DR02AR_STREAM -DR02AR_FRAGMENT=1 -DR02AS_SESSION -DR02AS_CASE="$profile")
            [[ "$input_mode" != endurance ]] || streamflags=(-DR02AR_STREAM -DR02AR_FRAGMENT=1 -DR02AS_SESSION -DR02AT_ENDURANCE)
            [[ "$input_mode" != scheduled ]] || streamflags=(-DR02AR_STREAM -DR02AR_FRAGMENT=1 -DR02AS_SESSION -DR02AV_SCHEDULED -DR02AV_CASE="$profile")
            "$cc" "${flags[@]}" "${fixtflags[@]}" "${streamflags[@]}" -DR02Y_PRIORITY="$mode" -std=c99 -Wall -Wextra -Werror -I"$decoder" -c tests/r02y_decode.c -o "$obj/decode.o"
            [[ "$arch" != sh4 ]] || check_elf "$obj/decode.o"
            "$cc" "${linkflags[@]}" "${common[@]}" "$obj/fixture.o" "$obj/decode.o" -lgcc -o "$obj/pipeline"
            if [[ "$arch" == sh4 ]]; then
                check_elf "$obj/pipeline"
                phdr=$(readelf -l "$obj/pipeline")
                if grep -q INTERP <<< "$phdr";then echo "unexpected interpreter" >&2;exit 1;fi
                echo "PASS: strict ELF32 LE SH4 flag 0x9 static/no interpreter"
            fi
            echo "DECODE variant=$variant fixture=$fixture mode=$mode input=$input_mode profile=$profile"
            check_capture() {
                if [[ "$input_mode" == session ]]; then
                    python3 tests/check_r02as_decode.py "$1" "$w/multislice.yuv" "$w/multislice.argb" "$w/multislice.h264" "$w/motion.yuv" "$w/motion.argb" "$w/motion.h264" "$w/session.json" "$profile" "$ptrsize"
                elif [[ "$input_mode" == stream ]]; then
                    python3 tests/check_r02ar_decode.py "$1" "$w/$fixture.yuv" "$w/$fixture.argb" "$w/$fixture.h264" "$w/$fixture.json" "$mode" "$ptrsize" "$profile"
                else
                    python3 tests/check_r02y_decode.py "$1" "$w/$fixture.yuv" "$w/$fixture.argb" "$w/$fixture.h264" "$mode" "$ptrsize"
                fi
            }
            if [[ "$input_mode" == scheduled ]]; then
                run_scheduled() {
                    local report=$1; shift
                    local -a status
                    if timeout 180 "$@" | python3 tests/check_r02av_scheduled.py "$w/session.json" "$profile" "$ptrsize" "$report"; then
                        return 0
                    else
                        status=("${PIPESTATUS[@]}")
                        echo "Scheduled pipeline failed: runner=${status[0]} verifier=${status[1]}" >&2
                        return 1
                    fi
                }
                if [[ "$arch" == sh4 ]]; then
                    for cpu in sh7750r sh7785; do
                        echo "CPU $cpu fixture=scheduled mode=$mode profile=$profile"
                        run_scheduled "$w/$cpu.json" "${runner[@]}" -cpu "$cpu" "$obj/pipeline"
                    done
                    cmp "$w/sh7750r.json" "$w/sh7785.json"
                    echo "PASS: R02AV identical SH4 captures and reports"
                else
                    run_scheduled "$w/$variant.json" "$obj/pipeline"
                fi
            elif [[ "$input_mode" == endurance ]]; then
                run_endurance() {
                    local report=$1; shift
                    local -a status
                    if timeout 300 "$@" | python3 tests/check_r02at_endurance.py "$w/session.json" "$ptrsize" "$report"; then
                        return 0
                    else
                        status=("${PIPESTATUS[@]}")
                        echo "Endurance pipeline failed: runner=${status[0]} verifier=${status[1]}" >&2
                        return 1
                    fi
                }
                if [[ "$arch" == sh4 ]]; then
                    for cpu in sh7750r sh7785; do
                        echo "CPU $cpu fixture=endurance mode=$mode"
                        run_endurance "$w/$cpu.json" "${runner[@]}" -cpu "$cpu" "$obj/pipeline"
                    done
                    cmp "$w/sh7750r.json" "$w/sh7785.json"
                    echo "PASS: R02AT matching complete capture SHA-256 and summaries on both SH4 CPU models"
                else
                    run_endurance "$w/$variant.json" "$obj/pipeline"
                fi
            elif [[ "$arch" == sh4 ]]; then
                # Same strict base-SH4 Linux binary for both CPU models.
                # SH7785 is identified in the pinned MID startup; this is
                # CPU user-mode emulation, NOT a QNX or FPGA test.
                for cpu in sh7750r sh7785; do
                    echo "CPU $cpu fixture=$fixture mode=$mode"
                    timeout 120 "${runner[@]}" -cpu "$cpu" "$obj/pipeline" > "$w/$cpu.raw" || { rc=$?; echo "Pipeline failed: rc=$rc capture_bytes=$(wc -c < "$w/$cpu.raw")" >&2; exit "$rc"; }
                    check_capture "$w/$cpu.raw"
                done
                cmp "$w/sh7750r.raw" "$w/sh7785.raw"
                echo "PASS: R02AO identical captures fixture=$fixture mode=$mode"
                rm "$w/sh7750r.raw" "$w/sh7785.raw"
            else
                "${runner[@]}" "$obj/pipeline" > "$w/actual.raw" || { rc=$?; echo "Pipeline failed: rc=$rc capture_bytes=$(wc -c < "$w/actual.raw")" >&2; exit "$rc"; }
                check_capture "$w/actual.raw"
                rm "$w/actual.raw"
            fi
          done
        done
    done
done
echo "PASS: $arch $input_mode decoder/renderer/guard integration; private RAM only"
