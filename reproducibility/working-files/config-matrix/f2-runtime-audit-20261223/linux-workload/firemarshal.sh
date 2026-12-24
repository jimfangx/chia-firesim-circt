#!/bin/sh
# FireMarshal Buildroot /etc/init.d/S99run executes this after the normal services.
fail() {
    printf 'CIRCT_LINUX_BOOT: FAIL %s\n' "$*" >&2
    exit 1
}
[ "$(uname -s)" = Linux ] || fail 'kernel is not Linux'
[ "$(cat /proc/sys/kernel/ostype)" = Linux ] || fail 'procfs is unavailable'
[ -r /etc/os-release ] || fail 'rootfs os-release is unavailable'
[ -x /sbin/poweroff ] || fail 'poweroff is unavailable'
grep -q '^MemTotal:' /proc/meminfo || fail 'kernel memory information unavailable'
[ -d /sys/devices/system/cpu/cpu0 ] || fail 'sysfs CPU information unavailable'
cat /etc/os-release || fail 'cannot read rootfs os-release'
uname -a || fail 'cannot read kernel identification'
printf 'CIRCT_LINUX_BOOT: PASS\n'
printf 'CIRCT_LINUX_POWEROFF: REQUESTED\n'
sync || fail 'sync failed'
poweroff -f
printf 'CIRCT_LINUX_POWEROFF: FAIL poweroff returned\n' >&2
exit 1
