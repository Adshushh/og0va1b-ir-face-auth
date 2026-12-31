#!/bin/bash
# Installs Howdy with the infrared camera adapter. Does NOT enable it for any login.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Run with sudo."; exit 1; }
here=$(cd "$(dirname "$0")" && pwd)
backup=/var/backups/howdy-ir; rec=/lib/security/howdy/recorders
stop() { echo; echo "STOPPED: $*"; echo "Face unlock is not enabled anywhere. Run undo.sh to clean up."; exit 1; }
trap 'stop "a step failed (line $LINENO)"' ERR
[ -w /sys/class/leds/ir_face_light/brightness ] || stop "the infrared light driver is not loaded"

echo "== 1/6 Backing up the login settings"
install -d -m 700 "$backup"
[ -e "$backup/pam.d" ] || cp -a /etc/pam.d "$backup/pam.d"
before=$(cd /etc/pam.d && sha256sum * | sha256sum)

echo "== 2/6 Adding Howdy's official package source (only the howdy package is allowed from it)"
cat > /etc/apt/preferences.d/howdy-ir <<'P'
Package: *
Pin: release o=LP-PPA-boltgolt-howdy
Pin-Priority: -1

Package: howdy
Pin: release o=LP-PPA-boltgolt-howdy
Pin-Priority: 500
P
add-apt-repository -y ppa:boltgolt/howdy
apt-cache policy howdy | grep -q 'boltgolt/howdy' || stop "howdy was not found in the package source"

echo "== 3/6 Blocking automatic login changes, now and in future updates"
divert() { dpkg-divert --local --rename --divert "$2" --add "$1"; }
divert /usr/share/pam-configs/howdy /usr/share/howdy/pam-config.not-used
divert $rec/video_capture.py $rec/video_capture_upstream.py

echo "== 4/6 Installing Howdy (this compiles the face library and takes several minutes)"
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends howdy v4l-utils

echo "== 5/6 Camera adapter and recognition models"
install -m 644 "$here/video_capture.py" $rec/video_capture.py
tmp=$(mktemp -d)
while read -r sum f; do
  curl -sSfL --retry 3 -o "$tmp/$f.bz2" "https://github.com/davisking/dlib-models/raw/master/$f.bz2"
  echo "$sum  $tmp/$f.bz2" | sha256sum -c --quiet
  bzip2 -d "$tmp/$f.bz2"; install -m 644 "$tmp/$f" "/etc/howdy/dlib-data/$f"; rm -f "$tmp/$f"
done <<'M'
abb1f61041e434465855ce81c2bd546e830d28bcbed8d27ffbe5bb408b11553a dlib_face_recognition_resnet_model_v1.dat
db9e9e40f092c118d5eb3e643935b216838170793559515541c56a2b50d9fc84 mmod_human_face_detector.dat
6e787bbebf5c9efdb793f6cd1f023230c4413306605f24f299f12869f95aa472 shape_predictor_5_face_landmarks.dat
M
rmdir "$tmp"
install -d -m 700 /etc/howdy/models
sed -i -E 's/^detection_notice *=.*/detection_notice = true/; s/^use_cnn *=.*/use_cnn = false/; s#^device_path *=.*#device_path = /dev/video8#' /etc/howdy/config.ini

echo "== 6/6 Checking"
env -i PATH=/usr/bin:/bin python3 -c "
import sys; sys.path.insert(0, '/lib/security/howdy')
import dlib, cv2, recorders.video_capture as v
print('face library', dlib.__version__, '| camera', v.find_camera())
assert v.find_camera() and v.VideoCapture is not v.UpstreamVideoCapture"
after=$(cd /etc/pam.d && sha256sum * | sha256sum)
[ "$before" = "$after" ] || stop "the login settings changed unexpectedly (backup: $backup/pam.d)"
! grep -rqs howdy /etc/pam.d || stop "howdy is unexpectedly mentioned in /etc/pam.d"
echo; echo "INSTALLED. Login settings are unchanged. Next: 2-enroll.sh"
