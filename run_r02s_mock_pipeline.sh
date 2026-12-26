#!/bin/bash
# All surfaces are private malloc-like RAM; no QNX/device operations.
set -euo pipefail
dep=$(realpath "${1:?Usage: run_r02s_mock_pipeline.sh /absolute/path/to/h264bsd [host|sh4]}")
arch=${2:-host}
cd "$(dirname "$0")"
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
ulimit -c 0
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1
cc=${CC:-cc}
python3 tests/test_probe_gf_wrappers.py
for variant in ref lut; do
    flags=()
    if [[ $variant == lut ]]; then flags=(-DMID_BAND_FAST); fi
    "$cc" -std=c99 -O1 -g -Wall -Wextra -Werror "${flags[@]}" \
        -fsanitize=address,undefined -fno-sanitize-recover=all -no-pie \
        src/mid_frame.c src/mid_frame_fast.c src/mid_validate.c src/mid_bands.c \
        src/mid_presenter.c src/mid_mock_gf.c tests/test_mid_mock_gf.c -o "$w/mock_test"
    "$w/mock_test"
done
R02S_MOCK_GF=1 bash run_r02f_lifecycle.sh "$dep" "$arch"
