#!/bin/bash
# Turns face unlock on for sudo only, tests it, and puts the old file back if the test fails.
set -uo pipefail
[ "$(id -u)" = 0 ] && [ -n "${SUDO_USER:-}" ] || { echo "Run with sudo from your own account."; exit 1; }
f=/etc/pam.d/sudo; backup=/var/backups/howdy-ir/sudo.before-howdy
line='-auth	sufficient	/lib/security/howdy/pam_howdy.so'
[ -s "/etc/howdy/models/$SUDO_USER.dat" ] || { echo "Enroll your face first (2-enroll.sh)."; exit 1; }
grep -q pam_howdy $f && { echo "Already enabled."; exit 0; }
grep -q '^@include common-auth' $f || { echo "Unexpected contents in $f. Nothing changed."; exit 1; }
cp -a $f $backup
new=$(mktemp /etc/pam.d/.sudo.XXXXXX)
awk -v l="$line" '/^@include common-auth/ && !d {print l; d=1} {print}' $f > "$new"
chown root:root "$new"; chmod 644 "$new"; mv "$new" $f
restore() { cp -a $backup $f; echo "Face unlock for sudo is OFF again; the original file is back."; }
trap 'restore; exit 1' INT TERM HUP
echo "Testing. Look at the camera. If it does not recognise you, type your password."
if runuser -u "$SUDO_USER" -- sudo -k true; then
  trap - INT TERM HUP
  echo "ENABLED for sudo only. Your password still works."
else
  restore; exit 1
fi
