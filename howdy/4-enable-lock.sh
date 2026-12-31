#!/bin/bash
# Turns face unlock on for the lock screen only. A login after a restart still needs the password.
set -euo pipefail
[ "$(id -u)" = 0 ] && [ -n "${SUDO_USER:-}" ] || { echo "Run with sudo from your own account."; exit 1; }
here=$(cd "$(dirname "$0")" && pwd)
f=/etc/pam.d/gdm-password; backup=/var/backups/howdy-ir/gdm-password.before-howdy; gate=/usr/local/libexec/howdy-ir/screen-is-locked
[ -s "/etc/howdy/models/$SUDO_USER.dat" ] || { echo "Enroll your face first (2-enroll.sh)."; exit 1; }
grep -q pam_howdy $f && { echo "Already enabled."; exit 0; }
[ "$(grep -c '^@include common-auth$' $f)" = 1 ] || { echo "Unexpected contents in $f. Nothing changed."; exit 1; }
install -d -m 755 "$(dirname $gate)"; install -m 755 "$here/screen-is-locked" $gate
if PAM_USER=$SUDO_USER $gate; then echo "The gate says the screen is locked while it is not. Nothing changed."; exit 1; fi
cp -a $f $backup
new=$(mktemp /etc/pam.d/.gdm-password.XXXXXX)
awk -v g="-auth	[success=ignore default=1]	pam_exec.so quiet $gate	# howdy-ir" \
    -v h="-auth	sufficient	/lib/security/howdy/pam_howdy.so	# howdy-ir" \
    '/^@include common-auth$/ {print g; print h} {print}' $f > "$new"
[ "$(diff $f "$new" | grep -c '^[<>]')" = 2 ] || { rm -f "$new"; echo "The edit went wrong. Nothing changed."; exit 1; }
chown root:root "$new"; chmod 644 "$new"; mv "$new" $f
echo "ENABLED for the lock screen. Your password still works."
echo "To turn it off: sudo bash $here/4-disable-lock.sh"
