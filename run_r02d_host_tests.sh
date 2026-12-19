#!/bin/sh
# Full host regression; synthetic data only, no vehicle, QNX or network I/O.
set -eu
cd "$(dirname "$0")"
case ${1:-} in "") echo 'usage: ./run_r02d_host_tests.sh /absolute/path/to/h264bsd' >&2; exit 2;; esac
dep=$1
cc=${CC:-cc}
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT HUP INT TERM
export PYTHONDONTWRITEBYTECODE=1
sh run_host_tests.sh
sh run_r02_host_tests.sh 3
sh run_r02b_host_tests.sh 3
sh run_r02c_host_tests.sh
python3 tests/test_prepare_h264bsd.py
# Compile every first-party renderer unit-test program under fail-fast sanitizers.
for name in mid_frame mid_frame_fast mid_bands mid_presenter mid_bounds mid_playback; do
    "$cc" -std=c99 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie \
        src/mid_frame.c src/mid_validate.c src/mid_frame_fast.c src/mid_bands.c src/mid_presenter.c src/mid_playback.c "tests/test_$name.c" -o "$w/test"
    "$w/test"
    echo "SANITIZER PASS: $name"
done
H264BSD_MODE=upstream H264BSD_SANITIZE=0 H264BSD_FIXTURE=motion sh run_decoder_test.sh "$dep"
H264BSD_MODE=patched H264BSD_SANITIZE=1 H264BSD_FIXTURE=motion sh run_decoder_test.sh "$dep"
H264BSD_MODE=patched H264BSD_SANITIZE=1 H264BSD_FIXTURE=multislice sh run_decoder_test.sh "$dep"
H264BSD_MODE=patched sh run_r02_decoder_bench.sh "$dep"
echo 'PASS: complete R02D offline host regression'
