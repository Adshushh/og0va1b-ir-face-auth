#!/bin/bash
# Updates the camera adapter, enrolls three views of your face, then tests. Enables nothing.
set -uo pipefail
[ "$(id -u)" = 0 ] && [ -n "${SUDO_USER:-}" ] || { echo "Run with sudo from your own account."; exit 1; }
here=$(cd "$(dirname "$0")" && pwd); m=/etc/howdy/models/$SUDO_USER.dat
trap 'echo 0 > /sys/class/leds/ir_face_light/brightness' EXIT
install -m 644 "$here/video_capture.py" /lib/security/howdy/recorders/video_capture.py || exit 1
echo "Put your phone face down and sit as you normally would."
echo "If you can, tilt the top of the screen slightly towards you, so your face is not low in the picture."
[ -e "$m" ] && mv "$m" "$m.old"
failed() { [ -e "$m.old" ] && mv "$m.old" "$m"; echo; echo "NOT ENROLLED, the earlier face data was put back. Run diagnose.py to see why."; exit 1; }
trap 'echo; failed' INT TERM
view() {
  echo; read -rp "$1, then press Enter and hold still. " _ || failed
  local out; out=$(howdy -U "$SUDO_USER" -y add 2>&1 </dev/null) || { grep -v '^$' <<<"$out" | tail -2; failed; }
  echo "   saved"
}
view "View 1 of 3: look straight at the camera"
view "View 2 of 3: look at the middle of the screen"
view "View 3 of 3: look at the camera with your head turned very slightly"
trap - INT TERM; rm -f "$m.old"; chmod 700 /etc/howdy/models; chmod 600 "$m"
echo; echo "Now five real tests. Look at the camera or the screen, as you like."
ok=0
for i in 1 2 3 4 5; do
  sleep 1; s=$(date +%s%N)
  env -i /usr/bin/python3 /lib/security/howdy/compare.py "$SUDO_USER" >/dev/null 2>&1; r=$?
  t=$(( ($(date +%s%N) - s) / 100000000 ))
  case $r in 0) w=RECOGNISED; ok=$((ok+1));; 11) w="not recognised";; 13) w="too dark";; *) w="error $r";; esac
  echo "Test $i of 5: $w in $((t/10)).$((t%10)) s"
done
echo; echo "RESULT: recognised $ok of 5 times."
echo; echo "Last, a short measurement."
python3 "$here/diagnose.py" --short
