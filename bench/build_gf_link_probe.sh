#!/bin/sh
# Run only in a licensed, isolated QNX 6.3.x development host.
# All outputs are private and NOT deployable.
set -eu
[ "$#" -eq 3 ] || { echo "usage: $0 /private/libgf.so.1 /private/ref-libc.so.2 /new/private/output"; exit 2; }
case "$1:$2:$3" in /*:/*:/*) ;; *) echo "absolute paths required"; exit 2;; esac
[ -f "$1" ] && [ -f "$2" ] || { echo "reference files required"; exit 2; }
[ ! -e "$3" ] || { echo "output must not exist"; exit 2; }
src=$(CDPATH= cd "$(dirname "$0")" && pwd)
qcc -V >/dev/null 2>&1 || { echo "QNX compiler not ready"; exit 2; }
mkdir -p "$3/link-only"
for opt in 0 2; do
    qcc -V3.3.5,gcc_ntoshle -Wc,-std=gnu99,-m4 -O"$opt" -Wall -W -Werror \
        -c "$src/gf_link_probe.c" -o "$3/client-O$opt.o"
    if qcc -V3.3.5,gcc_ntoshle -Wc,-m4 "$3/client-O$opt.o" "$1" \
           -o "$3/client-O$opt-direct" >"$3/direct-O$opt.log" 2>&1; then
        echo "O$opt direct link accepted; static reference audit still required"
    else
        rm -f "$3/client-O$opt-direct"
        echo "O$opt direct link rejected; see private direct-O$opt.log"
    fi
done
qcc -V3.3.5,gcc_ntoshle -Wc,-std=gnu99,-m4 -shared -Wl,-soname,libgf.so.1 \
    "$src/gf_link_only_stub.c" -o "$3/link-only/libgf.so.1"
for opt in 0 2; do
    qcc -V3.3.5,gcc_ntoshle -Wc,-m4 "$3/client-O$opt.o" "$3/link-only/libgf.so.1" \
        -o "$3/client-O$opt-link-only"
done
echo "Build only complete. Audit each client separately with tools/audit_gf_link.py and both private reference providers."
echo "Never execute the probe or install the stand-in on a target."
