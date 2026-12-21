#!/bin/sh
# Run in the Ubuntu guest with "sh tools/course-check.sh". No root or network needed.
set -eu
export LC_ALL=C
root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
cd "$root"
out=${GEC_OUT:-"$HOME/gec-build"}
mkdir -p "$out"
printf 'Source %s\nOutput %s\n' "$root" "$out"
uname -srm
if [ -r /etc/os-release ]; then grep '^PRETTY_NAME=' /etc/os-release; fi

native=${HOST_CC:-gcc}
cross=${ARM_CC:-arm-linux-gcc}
command -v "$native"
"$native" -std=c99 -Wall -Wextra -Werror examples/hello.c -o "$out/hello-host"
message=$("$out/hello-host")
printf '%s\n' "$message"
[ "$message" = 'Hello, GEC!' ] || exit 1

if [ "${1:-}" = "--host-only" ]; then exit 0; fi
if ! command -v "$cross" >/dev/null; then
    PATH="$PATH:/usr/local/arm/5.4.0/usr/bin"
    export PATH
fi
command -v "$cross" || { echo 'Missing ARM compiler. Check ARM_CC and PATH.' >&2; exit 1; }
"$cross" -dumpmachine
"$cross" --version | head -n 1
"$cross" -std=c99 -Wall -Wextra -Werror examples/hello.c -o "$out/hello-arm"
file "$out/hello-arm"
readelf -h "$out/hello-arm" | grep -E 'Class:|Data:|Machine:|Flags:'
readelf -h "$out/hello-arm" | grep -Eq 'Machine: +ARM$' || {
    echo 'Expected the course ARM32 compiler. Review the target before deployment.' >&2
    exit 1
}
readelf -l "$out/hello-arm" | grep 'interpreter' || true
echo 'ARM ELF checked. Execution on the board is still required.'
