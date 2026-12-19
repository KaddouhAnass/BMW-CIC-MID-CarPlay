#!/bin/bash
# Run the exact same strict -O2 base-SH4 ELF under both emulator versions.
# Requires Docker; ELF files stay in a temporary private directory.
set -euo pipefail
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for dist in bookworm trixie; do
    docker run --rm --network=bridge -v "$PWD:/work:ro" -v "$tmp:/probe" -w /work "debian:$dist-slim" sh -ec '
        apt-get update -qq
        apt-get install -y --no-install-recommends gcc-sh4-linux-gnu libc6-dev-sh4-cross qemu-user binutils >/dev/null
        sh4-linux-gnu-gcc --version
        qemu-sh4 --version
        # Both old/new compiler outputs are retained even if emulation fails.
        status=0
        SH4_OPT=-O2 SH4_EXPORT_BINARY="/probe/$1.elf" sh run_sh4_linux_tests.sh > /probe/build-"$1".log 2>&1 || status=$?
        test -s "/probe/$1.elf" || { cat /probe/build-"$1".log; exit 1; }
        sha256sum "/probe/$1.elf"
        echo "SH4_CROSS native_pair compiler=$1 emulator=$1 exit=$status"
        if [ "$1" = trixie ]; then
            status=0
            qemu-sh4 -cpu sh7750r /probe/bookworm.elf || status=$?
            echo "SH4_CROSS mixed_pair compiler=bookworm emulator=trixie exit=$status"
        fi
    ' sh "$dist"
done
docker run --rm --network=bridge -v "$tmp:/probe:ro" debian:bookworm-slim sh -ec '
    apt-get update -qq
    apt-get install -y --no-install-recommends qemu-user >/dev/null
    qemu-sh4 --version
    sha256sum /probe/trixie.elf
    status=0
    qemu-sh4 -cpu sh7750r /probe/trixie.elf || status=$?
    echo "SH4_CROSS mixed_pair compiler=trixie emulator=bookworm exit=$status"
'
# This is an experiment; baseline gates live in run_sh4_diagnostics.sh.
