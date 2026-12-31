#!/bin/bash
# Removes everything install.sh added.
set -uo pipefail
[ "$(id -u)" = 0 ] || { echo "Run with sudo."; exit 1; }
pkg=ir-camera-hp; ver=1.0; src=/usr/src/$pkg-$ver
dkms remove "$pkg/$ver" --all
for f in Makefile dkms.conf og0ve1b.c ipu-bridge.c ir-light-lm3643.c; do rm -f "$src/$f"; done
[ -d "$src" ] && rmdir "$src"
old=/lib/modules/7.0.0-56-generic/updates/ir-camera
rm -f "$old/og0ve1b.ko" "$old/ipu-bridge.ko"; [ -d "$old" ] && rmdir "$old"
depmod "$(uname -r)"
modinfo -n ipu-bridge
echo "Removed. Restart to go back to the original camera setup."
