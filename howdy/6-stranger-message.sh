#!/bin/bash
# Shows a message when the face scan sees someone who clearly is not you.
#   sudo bash 6-stranger-message.sh "Your message"     turn on, or change the text
#   sudo bash 6-stranger-message.sh off                turn off
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Run with sudo."; exit 1; }
[ -n "${1:-}" ] || { sed -n '3,4p' "$0"; exit 1; }
here=$(cd "$(dirname "$0")" && pwd); lib=/usr/local/libexec/howdy-ir
if [ "$1" = off ]; then sed -i '/stranger-message.*# howdy-ir$/d' /etc/pam.d/{gdm-password,sudo,sudo-i}; echo "The message is OFF."; exit 0; fi
install -d -m 755 $lib /etc/howdy-ir
printf '%s\n' "$1" > /etc/howdy-ir/message.txt; chmod 644 /etc/howdy-ir/message.txt
install -m 755 "$here/stranger-message" $lib/stranger-message
install -m 644 "$here/video_capture.py" /lib/security/howdy/recorders/video_capture.py
for f in /etc/pam.d/gdm-password /etc/pam.d/sudo /etc/pam.d/sudo-i; do
  if [ "$(grep -c 'pam_howdy\.so' $f)" != 1 ] || grep -q stranger-message $f; then continue; fi
  cp -a $f "/var/backups/howdy-ir/$(basename $f).before-message"
  n=$(mktemp /etc/pam.d/.howdy-ir.XXXXXX)
  awk -v m="-auth	[default=ignore]	pam_exec.so quiet stdout $lib/stranger-message	# howdy-ir" '{print} /pam_howdy\.so/ {print m}' $f > "$n"
  chown root:root "$n"; chmod 644 "$n"; mv "$n" $f
done
echo "ON for: $(cd /etc/pam.d && grep -l stranger-message * | tr '\n' ' ')"; echo "Message: $1"
