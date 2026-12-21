#!/bin/sh
set -eu
root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
cd "$root"
sh tools/course-check.sh
out=${GEC_OUT:-"$HOME/gec-build"}
PATH="$PATH:/usr/local/arm/5.4.0/usr/bin"
export PATH
"${ARM_CC:-arm-linux-gcc}" -std=c99 -O2 -Wall -Wextra -Werror -Iinclude -Idemo \
    src/surface.c src/touch.c demo/diagnostic.c platform/linux/board.c -o "$out/gec_board"
file "$out/gec_board"
readelf -h "$out/gec_board" | grep -E 'Class:|Data:|Machine:|Flags:'
