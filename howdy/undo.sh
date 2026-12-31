#!/bin/bash
# Turns face unlock off and removes Howdy, your face data and its package source.
set -uo pipefail
[ "$(id -u)" = 0 ] || { echo "Run with sudo."; exit 1; }
sed -i '/pam_howdy\.so/d' /etc/pam.d/sudo /etc/pam.d/sudo-i && echo "Face unlock is off for sudo."
bash "$(dirname "$0")/4-disable-lock.sh"
sed -i '/# howdy-ir$/d' /etc/pam.d/sudo /etc/pam.d/sudo-i
rm -f /usr/local/libexec/howdy-ir/stranger-message /etc/howdy-ir/message.txt /etc/howdy-ir/eyes-message.txt; rmdir /usr/local/libexec/howdy-ir /etc/howdy-ir 2>/dev/null
bash "$(dirname "$0")/7-eyes-open.sh" off; rm -f /etc/howdy-ir/eye-model.npz
rec=/lib/security/howdy/recorders
rm -f $rec/video_capture.py
apt-get purge -y howdy
dpkg-divert --local --rename --remove $rec/video_capture.py
dpkg-divert --local --rename --remove /usr/share/pam-configs/howdy
rm -f /etc/howdy/models/*.dat /etc/howdy/dlib-data/*.dat
for d in /etc/howdy/models /etc/howdy/dlib-data /etc/howdy; do [ -d $d ] && rmdir $d; done
add-apt-repository -y --remove ppa:boltgolt/howdy
rm -f /etc/apt/preferences.d/howdy-ir
grep -rl howdy /etc/pam.d && echo "WARNING: howdy is still mentioned in the files above." || echo "Login settings are clean."
echo "Removed. The camera and light drivers are still installed."
