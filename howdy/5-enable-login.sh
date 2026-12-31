#!/bin/bash
# Face first, then password, at the login screen too (after a restart or logout), and for sudo -i.
# To go back to face on the lock screen only: 4-disable-lock.sh, then 4-enable-lock.sh.
set -euo pipefail
[ "$(id -u)" = 0 ] && [ -n "${SUDO_USER:-}" ] || { echo "Run with sudo from your own account."; exit 1; }
g=/etc/pam.d/gdm-password; i=/etc/pam.d/sudo-i; b=/var/backups/howdy-ir
grep -q 'pam_howdy\.so.*# howdy-ir$' $g || { echo "Turn on the lock screen first (4-enable-lock.sh)."; exit 1; }
[ "$(grep -c '^@include common-auth$' $i)" = 1 ] || { echo "Unexpected contents in $i. Nothing changed."; exit 1; }
cat <<'T'
This removes the rule that a login after a restart or logout needs your password.

 - Anyone your face check accepts can then log in as you. It rejected a photo on a
   phone, but a printed photo and other people's faces are untested.
 - A face login does not unlock your saved passwords. Apps may still ask for your
   password after you log in.
 - Your password keeps working everywhere as the fallback.

T
read -rp "Type yes to turn it on: " a; [ "$a" = yes ] || { echo "Nothing changed."; exit 1; }
put() { chown root:root "$2"; chmod 644 "$2"; mv "$2" "$1"; }
cp -a $g $b/gdm-password.before-login; [ -e $b/sudo-i.before-howdy ] || cp -a $i $b/sudo-i.before-howdy
n=$(mktemp /etc/pam.d/.howdy-ir.XXXXXX); sed '/screen-is-locked.*# howdy-ir$/d' $g > "$n"; put $g "$n"
if ! grep -q pam_howdy $i; then
  n=$(mktemp /etc/pam.d/.howdy-ir.XXXXXX)
  awk -v h="-auth	sufficient	/lib/security/howdy/pam_howdy.so	# howdy-ir" '/^@include common-auth$/ {print h} {print}' $i > "$n"; put $i "$n"
fi
echo "ENABLED: face first, then password, at the login screen, lock screen, sudo and sudo -i."
