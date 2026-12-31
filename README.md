# Face unlock for the HP ENVY x360 13-bf0 on Linux

Gets the infrared camera and its face light working on Ubuntu, and uses them with
[Howdy](https://github.com/boltgolt/howdy) to unlock the lock screen and `sudo`.

**Only for this hardware.** Developed on one laptop: HP ENVY x360 2-in-1 13-bf0xxx (board 8A28),
Ubuntu 26.04, kernel 7.0.0-56-generic, GNOME on Wayland, Secure Boot off. Don't install it on
anything else: the light driver sets real current levels for this laptop's infrared LEDs.

## What works

| Situation | Unlocks with |
|---|---|
| Lock screen (Super + L) | Face or password |
| `sudo` | Face or password |
| After a restart or logout | Password only, or face first if you run `5-enable-login.sh` |
| Pop-up password windows | Password only: Ubuntu runs them in a sandbox without camera access |

## Security

This is a convenience and is weaker than a password.

- A photo shown on a phone was rejected. A printed photo and other people's faces are **not tested**.
- Without the open-eyes check, Howdy also matches a sleeping face. With it, closed eyes were refused in
  all 7 usable live rounds (182 frames, one person) and once at the real login screen. It doesn't stop
  photos, because their eyes are open.
- While you sit at the laptop, any program that runs `sudo` can be approved by your face.
- The light's real infrared output has not been measured. The driver limits it to torch mode, about
  60 mA per output, and 8 seconds at a time.
- With `5-enable-login.sh`, a face the check accepts is enough to log in after a restart or logout.
  A face login doesn't unlock the saved passwords, so apps may still ask for the password.

## Install

    sudo bash install.sh                  # drivers, then restart
    bash check.sh                         # all three drivers should be attached
    sudo bash howdy/1-install.sh          # Howdy and the camera adapter, enables nothing
    sudo bash howdy/2-enroll.sh           # enroll three views, then five live tests
    sudo bash howdy/3-enable-sudo.sh      # face unlock for sudo
    sudo bash howdy/4-enable-lock.sh      # face unlock for the lock screen
    sudo bash howdy/5-enable-login.sh     # optional: face first at the login screen and sudo -i too
    sudo bash howdy/6-stranger-message.sh "Hands off"   # optional: shown when someone else is seen

Optional open-eyes check, trained on your own eyes:

    sudo python3 howdy/eye-capture.py     # saves small eye crops to photos/eyes, about 3 minutes
    python3 howdy/eye-train.py photos/eyes photos/eye-model.npz
    sudo python3 howdy/eye-test.py        # live test; go on only if closed eyes never get through
    sudo bash howdy/7-eyes-open.sh        # turn it on (add "off" to turn it off)
    rm -r photos/eyes                     # the pictures are no longer needed

Run each step only if the one before it succeeded. Login files are backed up to
`/var/backups/howdy-ir` first.

## Turn off or remove

    sudo sed -i '/# howdy-ir$/d' /etc/pam.d/gdm-password    # lock and login screens
    sudo sed -i '/pam_howdy\.so/d' /etc/pam.d/sudo          # sudo only
    sudo bash howdy/undo.sh                                 # remove Howdy and the face data
    sudo bash undo.sh                                       # remove the drivers, then restart

## How it fits together

| Path | What it does |
|---|---|
| `dkms/og0ve1b.c` | Infrared sensor driver (OG0VA1B) |
| `dkms/ipu-bridge.c` | Ubuntu's kernel file plus one entry that connects the sensor |
| `dkms/ir-light-lm3643.c` | Face light driver (TI LM3643) |
| `howdy/video_capture.py` | Howdy adapter: camera setup, light, automatic exposure, camera lock |
| `howdy/screen-is-locked` | Lets face unlock run only for an already logged-in, locked session |
| `howdy/stranger-message` | Shows your message if a failed scan saw a face scoring 4.5 or worse, and logs the score |
| `howdy/eyes_open.py` | Open-eyes check: three frames in a row with open eyes and a matching face. Any error is a refusal |
| `howdy/eye-capture.py`, `eye-train.py`, `eye-test.py` | Collect eye pictures, train the check, test it live |
| `howdy/diagnose.py` | Measures light, exposure and match scores; `--photo` tests photos. Saves no pictures |
| `howdy/phone-test.py` | Checks whether another device is sending infrared |
| `light-photo.sh`, `frame.py` | Take one lit infrared photo, saved to `photos/` (ignored by git) |

## Known limits

- The drivers build only for Ubuntu's 7.0.0-56 and later 7.0.0 kernels. A newer kernel series needs a
  matching `ipu-bridge.c`; until then face unlock stops working and the password is used.
- Waking from sleep is not tested.
- Glasses need their own enrolled view (`sudo howdy add`).
- When the open-eyes check refuses, the prompt says so if `6-stranger-message.sh` is on. Howdy's own log
  calls it "general abort". To change the text, put your own in `/etc/howdy-ir/eyes-message.txt`.
- Phones with face unlock send infrared too, which can briefly brighten the picture.

## Credits and licence

GPL-2.0, see `LICENSE`.

- `og0ve1b.c`: Copyright Linaro Ltd, by Vladimir Zapolskiy, with OG0VA1B support from
  [bamarc/dragonfly-folio-camera-mod](https://github.com/bamarc/dragonfly-folio-camera-mod).
  Changed here: a 5 ms delay after the clock starts, and gain control through register 0x3508.
- `ipu-bridge.c`: from the Linux kernel (Ubuntu 7.0.0-56.56). Changed here: one `OVTI00AB` entry.
- Howdy and the dlib models are downloaded during installation and are not part of this repository.
