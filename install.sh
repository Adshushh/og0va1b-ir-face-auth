#!/bin/bash
# Installs the infrared camera and light drivers through DKMS for the running kernel.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Run with sudo."; exit 1; }
# The light driver's current limits are only right for this laptop's infrared LEDs.
board=$(cat /sys/class/dmi/id/board_name 2>/dev/null || true)
[ "$board" = 8A28 ] || { echo "This is board '$board', not the HP ENVY x360 13-bf0xxx (8A28). Nothing installed."; exit 1; }
here=$(cd "$(dirname "$0")" && pwd)
pkg=ir-camera-hp; ver=1.0; src=/usr/src/$pkg-$ver; kver=$(uname -r)
files="Makefile dkms.conf og0ve1b.c ipu-bridge.c ir-light-lm3643.c"
if dkms status "$pkg/$ver" | grep -q .; then dkms remove "$pkg/$ver" --all; fi
mkdir -p "$src"
for f in $files; do install -m 644 "$here/dkms/$f" "$src/$f"; done
dkms install "$pkg/$ver" -k "$kver"
# The first test version is only removed once the new one is in place.
old=/lib/modules/7.0.0-56-generic/updates/ir-camera
rm -f "$old/og0ve1b.ko" "$old/ipu-bridge.ko"
if [ -d "$old" ]; then rmdir "$old"; fi
depmod "$kver"
for m in og0ve1b ipu-bridge ir-light-lm3643; do
  f=$(modinfo -k "$kver" -n "$m")
  echo "$m -> $f"
  case $f in */updates/dkms/*) ;; *) echo "PROBLEM: wrong file for $m. Do not reboot; run undo.sh."; exit 1;; esac
done
list=$(lsinitrd "/boot/initrd.img-$kver" 2>/dev/null || true)
if [ -z "$list" ]; then echo "NOTE: could not check the boot image; look into it before rebooting."
elif grep -q 'ipu-bridge' <<<"$list"; then echo "NOTE: the boot image has its own ipu-bridge copy; look into it before rebooting."
fi
echo "Installed. Save your work and restart."
