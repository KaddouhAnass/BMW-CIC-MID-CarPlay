#!/bin/sh
# Preserve default -O0 and -O2 as mandatory gates; diagnosis is never a waiver.
set -eu
cd "$(dirname "$0")"
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT HUP INT TERM
gate=0
"${SH4_CC:-sh4-linux-gnu-gcc}" --version
"${SH4_QEMU:-qemu-sh4}" --version
# Do not export binaries in this matrix (each profile builds a different ELF).
unset SH4_EXPORT_BINARY
for spec in '-O0 default' '-O1 default' '-Os default' '-O2 default' '-O2 frame-O0' '-O2 validate-O0' '-O2 no-if-conversion' '-O2 no-scheduling' '-O2 no-gcse' '-O2 no-ter' '-O2 no-delay-slot' '-O2 no-inline' '-O2 no-dom' '-O2 no-forwprop' '-O2 no-expensive' '-O2 smoke-O0' '-O2 only-mid_frame' '-O2 only-mid_validate' '-O2 only-mid_frame_fast' '-O2 only-mid_bands' '-O2 only-mid_presenter' '-O2 only-freestanding_smoke'; do
    set -- $spec
    opt=$1; profile=$2
    if SH4_OPT="$opt" SH4_PROFILE="$profile" sh run_sh4_linux_tests.sh >"$w/log" 2>&1; then
        echo "SH4_DIAG $opt $profile PASS"
    else
        code=$?
        echo "SH4_DIAG $opt $profile FAIL exit=$code"
        grep -E 'SH4 smoke returned|error:|Error:|unexpected dynamic|Segmentation|Illegal' "$w/log" || :
        if [ "$profile" = default ] && { [ "$opt" = -O0 ] || [ "$opt" = -O2 ]; }; then
            gate=1
            cat "$w/log"
        fi
    fi
done
exit "$gate"
