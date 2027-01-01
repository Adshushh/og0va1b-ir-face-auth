# og0va1b-ir-face-auth

Infrared face unlock for the **HP ENVY x360 13-bf0xxx** on Ubuntu. It contains Linux drivers for the
laptop's infrared camera (OG0VA1B) and face light (TI LM3643), and sets up
[Howdy](https://github.com/boltgolt/howdy) to use them for the login screen, the lock screen and `sudo`.
Your password always keeps working.

> **Only for this laptop.** The light driver sets real current levels for its infrared LEDs, so the
> installer stops on any other board. Built and tested on one machine.

## Requirements

- HP ENVY x360 2-in-1 13-bf0xxx, board `8A28` (check with `cat /sys/class/dmi/id/board_name`)
- Ubuntu 26.04 with GNOME, kernel 7.0.0-56 or a later 7.0.0 (check with `uname -r`)
- Secure Boot off (signed modules are not tested)

## Setup

Run the steps in order, and go on only if the one before it succeeded.

**1. Install the drivers, then restart**

```bash
sudo apt install git dkms linux-headers-$(uname -r)
git clone https://github.com/Adshushh/og0va1b-ir-face-auth.git
cd og0va1b-ir-face-auth
sudo bash install.sh
```

**2. Check that the infrared camera and light are attached**

```bash
bash check.sh
```

**3. Install Howdy and enroll your face**

```bash
sudo bash howdy/1-install.sh
sudo bash howdy/2-enroll.sh
```

If you wear glasses, put them on and add another view with `sudo howdy add`.

**4. Turn face unlock on**

```bash
sudo bash howdy/3-enable-sudo.sh     # sudo
sudo bash howdy/4-enable-lock.sh     # lock screen
sudo bash howdy/5-enable-login.sh    # optional: login screen and sudo -i
```

**5. Recommended: require open eyes**

Without this, a sleeping face can unlock the laptop. The check is trained on your own eyes, and the
pictures never leave your computer.

```bash
sudo python3 howdy/eye-capture.py                            # about 3 minutes
python3 howdy/eye-train.py photos/eyes photos/eye-model.npz
sudo python3 howdy/eye-test.py                               # go on only if closed eyes never get through
sudo bash howdy/7-eyes-open.sh
```

Then delete the `photos/eyes` folder; the pictures are no longer needed.

**6. Optional: show a message when someone else is seen**

```bash
sudo bash howdy/6-stranger-message.sh "Hands off"
```

This also explains at the prompt when the open-eyes check refuses.

## Turn off or remove

```bash
sudo howdy disable 1         # pause face unlock (0 turns it back on)
sudo bash howdy/undo.sh      # remove Howdy and the face data
sudo bash undo.sh            # remove the drivers, then restart
```

## Security

This is a convenience and is **weaker than a password**.

- A photo on a phone screen was rejected. Printed photos and other people's faces are **not tested**.
- The open-eyes check was tested on one person only, and it doesn't stop photos.
- While you sit at the laptop, any program that runs `sudo` can be approved by your face.
- The light's infrared output has not been measured. The driver limits it to about 60 mA per output
  and 8 seconds at a time.

## Known limits

- A newer kernel series needs a matching `dkms/ipu-bridge.c`. Until then, only the password works.
- Pop-up password windows still need the password.
- After a face login, apps may ask for your password to open the saved-passwords keyring.
- Waking from sleep is not tested.

## Files

| Path | What it does |
|---|---|
| `dkms/og0ve1b.c` | Infrared sensor driver |
| `dkms/ipu-bridge.c` | Ubuntu's kernel file plus one entry that connects the sensor |
| `dkms/ir-light-lm3643.c` | Face light driver |
| `howdy/video_capture.py` | Howdy camera adapter: light, exposure, camera lock |
| `howdy/eyes_open.py` | Open-eyes check; any error is a refusal |
| `howdy/diagnose.py` | Measures light, exposure and match scores |

## Credits and licence

GPL-2.0, see [LICENSE](LICENSE).

- `og0ve1b.c`: Copyright Linaro Ltd, by Vladimir Zapolskiy, with OG0VA1B support from
  [bamarc/dragonfly-folio-camera-mod](https://github.com/bamarc/dragonfly-folio-camera-mod).
  Changed here: a 5 ms delay after the clock starts, and gain control through register 0x3508.
- `ipu-bridge.c`: from the Linux kernel (Ubuntu 7.0.0-56.56). Changed here: one `OVTI00AB` entry.
- Howdy and the dlib models are downloaded during setup and are not part of this repository.
