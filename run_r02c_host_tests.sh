#!/bin/sh
set -eu
cd "$(dirname "$0")"
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT HUP INT TERM
cc=${CC:-cc}
"$cc" -std=c99 -O2 -Wall -Wextra -Werror src/mid_frame.c src/mid_validate.c src/mid_bands.c src/mid_presenter.c tests/test_mid_presenter.c -o "$w/test"
"$w/test"
"$cc" -std=c99 -O2 -Wall -Wextra -Werror src/mid_frame.c src/mid_validate.c src/mid_bands.c tests/test_mid_bands.c -o "$w/bands"
"$w/bands"
"$cc" -std=c99 -O2 -Wall -Wextra -Werror tests/test_mid_bounds.c -o "$w/bounds"
"$w/bounds"
