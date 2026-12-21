#!/bin/sh
# Read-only inventory of the course Ubuntu guest or any Linux host.
# Run with "sh tools/guest-preflight.sh [EXPORTED_SOURCE_DIR]".
# Exit status is 1 when a FAIL line was printed.
set -u
export LC_ALL=C

fails=0
warns=0
pass() { printf '[PASS] %s: %s\n' "$1" "$2"; }
warn() { printf '[WARN] %s: %s\n' "$1" "$2"; warns=$((warns + 1)); }
fail() { printf '[FAIL] %s: %s\n' "$1" "$2"; fails=$((fails + 1)); }
info() { printf '[INFO] %s: %s\n' "$1" "$2"; }
one_line() { head -n 1; }

info system "user $(id -un), home $HOME, now $(date '+%Y-%m-%d %H:%M %Z')"
info system "$(uname -srm)"
if [ -r /etc/os-release ]; then
    name=$(grep '^PRETTY_NAME=' /etc/os-release)
    info system "${name#PRETTY_NAME=}"
fi
case "$(uname -m)" in
    x86_64) info system 'x86_64 build host. The machine type says nothing about the board.' ;;
    *) info system "$(uname -m) machine. The course image is x86_64; check the VM settings." ;;
esac

if [ -r /proc/meminfo ]; then
    avail=$(awk '/^MemAvailable:/ { print int($2 / 1024) }' /proc/meminfo)
    info memory "MemAvailable ${avail:-unknown} MiB"
fi
free_kb=$(df -Pk "$HOME" 2>/dev/null | awk 'NR == 2 { print $4 }')
if [ -n "$free_kb" ]; then
    info disk "$((free_kb / 1048576)) GiB free under $HOME"
    if [ "$free_kb" -lt 5242880 ]; then
        warn disk 'Less than 5 GiB free. Build output goes to ~/gec-build.'
    fi
else
    warn disk "Could not measure the free space under $HOME."
fi

for tool in gcc make file readelf sha256sum; do
    if command -v "$tool" >/dev/null 2>&1; then
        pass tools "$tool: $(command -v "$tool")"
    else
        fail tools "$tool is missing. tools/course-check.sh needs it."
    fi
done
if command -v gcc >/dev/null 2>&1; then info tools "$(gcc --version 2>/dev/null | one_line)"; fi
if command -v cmake >/dev/null 2>&1; then
    info tools "cmake $(cmake --version 2>/dev/null | one_line). Optional: the course VM builds without it."
fi

cross=${ARM_CC:-arm-linux-gcc}
if [ -z "${ARM_CC:-}" ] && ! command -v "$cross" >/dev/null 2>&1 && [ -x /usr/local/arm/5.4.0/usr/bin/arm-linux-gcc ]; then
    cross=/usr/local/arm/5.4.0/usr/bin/arm-linux-gcc
fi
if command -v "$cross" >/dev/null 2>&1; then
    cross=$(command -v "$cross")
    target=$("$cross" -dumpmachine 2>/dev/null) || target=
    case "$target" in
        arm*-linux-*) pass arm "$cross" ;;
        *) fail arm "Expected the course ARM32 Linux compiler, got '${target:-unknown}'. Check ARM_CC." ;;
    esac
    info arm "$target | $("$cross" --version 2>/dev/null | one_line)"
    # Syntax only: nothing is written. board.c needs these three headers for the target.
    if printf '#include <linux/fb.h>\n#include <linux/input.h>\n#include <poll.h>\nint main(void) { return 0; }\n' \
        | "$cross" -std=c99 -Wall -Wextra -Werror -x c -fsyntax-only - >/dev/null 2>&1; then
        pass arm 'linux/fb.h, linux/input.h and poll.h compile for the target.'
    else
        fail arm 'The target headers are missing or unusable. platform/linux/board.c cannot be built.'
    fi
else
    fail arm 'ARM compiler not found. Install the course toolchain or set ARM_CC.'
fi

if command -v vmware-hgfsclient >/dev/null 2>&1; then
    shares=$(vmware-hgfsclient 2>/dev/null)
    if [ -n "$shares" ]; then
        pass share "shared folders announced: $(printf '%s\n' "$shares" | tr '\n' ' ')"
    else
        warn share 'No shared folder is enabled. VM Settings > Options > Shared Folders > Always enabled.'
    fi
else
    warn share 'vmware-hgfsclient is missing or not on PATH.'
fi
if command -v vmhgfs-fuse >/dev/null 2>&1; then
    pass share "vmhgfs-fuse: $(command -v vmhgfs-fuse)"
else
    warn share 'vmhgfs-fuse is missing. Shared folders stay empty without it.'
fi
if [ -d /mnt/hgfs ]; then
    names=$(ls /mnt/hgfs 2>/dev/null | tr '\n' ' ')
    if [ -n "$names" ]; then
        pass share "/mnt/hgfs lists: $names"
    else
        warn share '/mnt/hgfs is empty. Re-check the shared folder setting, then remount.'
    fi
else
    warn share '/mnt/hgfs does not exist. VMware Tools is required for shared folders.'
fi
if command -v pgrep >/dev/null 2>&1 && pgrep -x vmtoolsd >/dev/null 2>&1; then
    info share 'vmtoolsd is running. Guest authentication is a separate check.'
fi
if [ -n "${1:-}" ]; then
    if [ -f "$1/examples/hello.c" ] && [ -r "$1/examples/hello.c" ] && [ -s "$1/examples/hello.c" ]; then
        pass source "$1 exposes examples/hello.c"
        info share "Next: (cd $1 && sh tools/course-check.sh)"
        if command -v findmnt >/dev/null 2>&1; then
            case "$(findmnt -no FSTYPE -T "$1" 2>/dev/null)" in
                *hgfs*) pass share 'Source is on a mounted VMware shared folder.' ;;
                *) warn share 'Readable local source does not verify the VMware share.' ;;
            esac
        fi
    else
        fail source "$1 lacks a readable examples/hello.c. Export the commit on the host first."
    fi
fi

connected=
for path in /sys/class/net/*; do
    [ -e "$path" ] || continue
    name=${path##*/}
    state=$(cat "$path/operstate" 2>/dev/null)
    info network "$name ${state:-unknown}"
    if [ "$name" != lo ] && [ "$state" = up ]; then connected="$connected $name"; fi
done
if [ -n "$connected" ]; then
    warn network "Connected:$connected. The preset account of the old image is public. Stay offline unless updating on purpose."
else
    pass network 'No external interface is up.'
fi

printf '%d failed, %d warnings\n' "$fails" "$warns"
[ "$fails" -gt 0 ] && exit 1
exit 0
