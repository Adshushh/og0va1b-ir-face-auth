#!/bin/bash
# Turns face unlock off for the lock screen and the login screen.
[ "$(id -u)" = 0 ] || { echo "Run with sudo."; exit 1; }
sed -i '/# howdy-ir$/d' /etc/pam.d/gdm-password
rm -f /usr/local/libexec/howdy-ir/screen-is-locked; rmdir /usr/local/libexec/howdy-ir 2>/dev/null
grep -q howdy /etc/pam.d/gdm-password && echo "Still mentioned." || echo "Face unlock is OFF for the lock and login screens."
