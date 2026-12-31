#!/bin/bash
# Takes one infrared photo with the face light on. Root is used only for the light.
set -uo pipefail
[ "$(id -u)" = 0 ] && [ -n "${SUDO_USER:-}" ] || { echo "Run with sudo."; exit 1; }
here=$(cd "$(dirname "$0")" && pwd)
led=/sys/class/leds/ir_face_light/brightness; sensor=/dev/v4l-subdev5
[ -w "$led" ] || { echo "The infrared light driver is not loaded."; exit 1; }
as() { sudo -u "$SUDO_USER" -- "$@"; }
sensor=$(as media-ctl -e "$(as media-ctl -p | grep -oE 'og0va1b [0-9]+-[0-9a-f]+' | head -1)")
video=$(as media-ctl -e "Intel IPU6 ISYS Capture 8")
[ -e "$sensor" ] && [ -e "$video" ] || { echo "The infrared camera was not found."; exit 1; }
finish() { echo 0 > "$led"; as v4l2-ctl -d "$sensor" -c exposure=554,analogue_gain=16; }
trap finish EXIT; trap 'exit 1' INT TERM HUP
name=$(as media-ctl -p | grep -oE 'og0va1b [0-9]+-[0-9a-f]+' | head -1)
as media-ctl -V "\"$name\":0[fmt:Y10_1X10/640x480]"
as media-ctl -V '"Intel IPU6 CSI2 1":0[fmt:Y10_1X10/640x480]'
as media-ctl -V '"Intel IPU6 CSI2 1":1[fmt:Y10_1X10/640x480]'
as v4l2-ctl -d "$video" --set-fmt-video=width=640,height=480,pixelformat='Y10 '
shot() { # light, gain, [file]
  as v4l2-ctl -d "$sensor" -c test_pattern=0,exposure=1500,analogue_gain="$2"
  echo "$1" > "$led"
  printf 'light %-3s gain %-4s ' "$1" "$2"
  as timeout 5 v4l2-ctl -d "$video" --stream-mmap=4 --stream-skip=10 --stream-count=1 --stream-to=- 2>/dev/null | as python3 -I "$here/frame.py" ${3:+"$3"}
  echo 0 > "$led"
}
install -d -m 700 -o "$SUDO_USER" "$here/photos"
echo "Look at the camera from about 40-50 cm away."
sleep 2
shot 0 64
shot 10 64
shot 43 16
shot 43 64 "$here/photos/ir-lit.png"
echo "Done. Light is off. Photo: photos/ir-lit.png"
