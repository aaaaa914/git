#!/bin/sh
# Read-only survey of the course board.
# Paste it into the serial console, or run "sh board-survey.sh".
# It prints identification facts and writes nothing.
# Lines stay short so that pasting over 115200 baud is reliable.
sec() { echo; echo "=== $1 ==="; }
have() {
    command -v "$1" >/dev/null 2>&1 && echo yes || echo no
}
show() {
    if [ -r "$2" ]; then
        printf '%s: ' "$1"
        tr '\n' ' ' < "$2"
        echo
    fi
}

sec date
date

sec identity
uname -a
cat /proc/version 2>/dev/null
cat /proc/cmdline 2>/dev/null
cat /etc/os-release 2>/dev/null
if [ -r /sys/firmware/devicetree/base/model ]; then
    tr -d '\000' < /sys/firmware/devicetree/base/model
    echo
fi
cpu='^(Processor|model name|Hardware|Revision|Serial|Model)'
grep -E "$cpu" /proc/cpuinfo 2>/dev/null | sort -u
grep -E '^(MemTotal|MemFree)' /proc/meminfo 2>/dev/null

sec storage
cat /proc/mtd 2>/dev/null
ls /dev/mtd* /dev/mmcblk* /dev/sd? 2>/dev/null
df -h 2>/dev/null

sec loader-and-libraries
ls -l /lib/ld* /usr/lib/ld* 2>/dev/null
ls -l /lib/*/ld* /usr/local/lib/ld* 2>/dev/null
ls /lib 2>/dev/null | head -n 40
ls -l /bin/busybox 2>/dev/null

sec display
cat /proc/fb 2>/dev/null
ls -l /dev/fb* 2>/dev/null
for fb in /sys/class/graphics/fb*; do
    [ -d "$fb" ] || continue
    echo "$fb"
    show name "$fb/name"
    show virtual_size "$fb/virtual_size"
    show bits_per_pixel "$fb/bits_per_pixel"
    show stride "$fb/stride"
    show modes "$fb/modes"
    show mode "$fb/mode"
    show rotate "$fb/rotate"
done

sec input
cat /proc/bus/input/devices 2>/dev/null
ls -l /dev/input 2>/dev/null
for ev in /sys/class/input/event*; do
    [ -d "$ev" ] || continue
    echo "$ev"
    show name "$ev/name"
    show device_name "$ev/device/name"
    show ev "$ev/capabilities/ev"
    show key "$ev/capabilities/key"
    show abs "$ev/capabilities/abs"
done

sec processes
ps 2>/dev/null

sec startup
grep -v '^#' /etc/inittab 2>/dev/null
ls /etc/init.d 2>/dev/null

sec kernel-log
pat='lcd|fb|display|panel|backlight|pwm|touch|ft5'
pat="$pat|goodix|gt9|ads7846|tsc|input:|s5p6818|soc"
dmesg 2>/dev/null | grep -i -E "$pat" | head -n 60

sec tools-on-board
for c in sh bash busybox rx sx chmod ls cat cp mv kill top free dmesg
do
    printf '%s=%s ' "$c" "$(have "$c")"
done
echo
echo
echo "=== end of survey. Nothing was written. ==="
