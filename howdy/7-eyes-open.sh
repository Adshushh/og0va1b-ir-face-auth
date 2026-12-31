#!/bin/bash
# Face unlock then also needs your eyes open, everywhere.   sudo bash 7-eyes-open.sh [off]
# Needs photos/eye-model.npz, made by eye-capture.py and eye-train.py. Try eye-test.py first.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Run with sudo."; exit 1; }
here=$(cd "$(dirname "$0")" && pwd); c=/etc/howdy/config.ini; stamp=/lib/security/howdy/rubberstamps/eyes_open.py
edit() { # on|off, printed to stdout
  python3 - "$1" "$c" <<'P'
import re, sys
s = open(sys.argv[2]).read()
head, body, rest = re.search(r"\A(.*?\n\[rubberstamps\]\n)(.*?)(\n\[.*)\Z", s, re.S).groups()
on = sys.argv[1] == "on"
body, a = re.subn(r"(?m)^enabled *=.*$", "enabled = " + ("true" if on else "false"), body)
body, b = re.subn(r"(?m)^stamp_rules *=.*\n(?:[ \t]+\S.*\n?)*", "stamp_rules =\n\t" + ("eyes_open  2.5s  faildeadly" if on else "nod  5s  failsafe  min_distance=12") + "\n", body)
assert a == 1 and b == 1, "unexpected settings file"
sys.stdout.write(head + body + rest)
P
}
new=$(mktemp /etc/howdy/.config.XXXXXX); trap 'rm -f "$new"' EXIT
if [ "${1:-}" = off ]; then edit off > "$new"; chmod --reference=$c "$new"; mv "$new" $c; rm -f $stamp; echo "The eye check is OFF. Closed eyes can unlock again."; exit 0; fi
[ -s "$here/../photos/eye-model.npz" ] || { echo "No eye model yet."; exit 1; }
install -d -m 755 /etc/howdy-ir; install -m 600 "$here/../photos/eye-model.npz" /etc/howdy-ir/eye-model.npz
install -m 644 "$here/video_capture.py" /lib/security/howdy/recorders/video_capture.py
install -m 644 "$here/eyes_open.py" $stamp
install -d -m 755 /usr/local/libexec/howdy-ir; install -m 755 "$here/stranger-message" /usr/local/libexec/howdy-ir/stranger-message
env -i /usr/bin/python3 -c "import sys; sys.path.insert(0,'/lib/security/howdy'); from rubberstamps import eyes_open; eyes_open.EyeModel()"
[ -e /var/backups/howdy-ir/config.ini.before-eyes ] || cp -a $c /var/backups/howdy-ir/config.ini.before-eyes
edit on > "$new"; chmod --reference=$c "$new"; mv "$new" $c
echo "ON: face unlock now needs your eyes open."
