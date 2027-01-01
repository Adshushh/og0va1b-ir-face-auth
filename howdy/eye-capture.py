#!/usr/bin/python3
"""Saves small crops of your eyes only (never the whole face) to photos/eyes, readable only by you.
They stay on this computer, are ignored by git, and are meant to be deleted once the eye check is built."""
import configparser, os, pwd, sys, time
here = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = ["/lib/security/howdy"]
import cv2, dlib, numpy as np
import paths_factory as p
import recorders.video_capture as vc

PER_ROUND, SECONDS, W, H, SPAN = 8, 4.0, 96, 64, 2.2	# crop width is 2.2 x the distance between the eye corners
SHUT = ", CLOSE your eyes, count slowly to 7"
ROUNDS = [("open", "", "eyes OPEN, look at the camera"), ("closed", "", "sit normally" + SHUT),
	("open", "", "eyes OPEN, look at the middle of the screen"), ("closed", "", "head tilted a little to one side" + SHUT),
	("open", "", "eyes OPEN, head tilted a little to one side"), ("closed", "", "chin slightly up" + SHUT),
	("open", "", "eyes OPEN, chin slightly up"), ("closed", "", "a little further away" + SHUT),
	("open", "glasses", "GLASSES ON, eyes OPEN, look at the camera"), ("closed", "glasses", "GLASSES ON" + SHUT),
	("open", "glasses test", "GLASSES ON, eyes OPEN, look at the screen"), ("closed", "glasses test", "GLASSES ON, head tilted a little" + SHUT),
	("open", "test", "GLASSES OFF, eyes OPEN, move your head slowly"), ("closed", "test", "glasses off, head turned slightly" + SHUT)]

def main():
	owner = pwd.getpwnam(os.environ["SUDO_USER"]); out = os.path.join(here, "..", "photos", "eyes")
	for folder in (os.path.dirname(out), out):	# the parent too: eye-train.py saves the model there without sudo
		os.makedirs(folder, mode=0o700, exist_ok=True); os.chown(folder, owner.pw_uid, owner.pw_gid); os.chmod(folder, 0o700)
	print(__doc__); print("%d short rounds. Phone face down. Type s to skip a round (for example, no glasses)." % len(ROUNDS))
	config = configparser.ConfigParser(); config.read(p.config_file_path())
	detect = dlib.get_frontal_face_detector(); clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
	shape = dlib.shape_predictor(p.shape_predictor_5_face_landmarks_path()); k = 2 / 3; kept = 0
	for n, (label, tag, say) in enumerate(ROUNDS, 1):
		if input("\n%d/%d  %s. Press Enter to start. " % (n, len(ROUNDS), say)).strip().lower() == "s": continue
		time.sleep(1.5); eyes = []; seen = 0; cap = vc.VideoCapture(config)
		try:
			cap.read_frame(); start = time.monotonic()
			while time.monotonic() - start < SECONDS:
				ok, raw = cap.internal.read()
				if not ok: break
				if time.monotonic() - start < len(eyes) * SECONDS / PER_ROUND: continue
				grey = cap._scale_raw(raw); small = cv2.resize(clahe.apply(grey), None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
				faces = detect(small, 1); seen += 1
				if len(faces) != 1: continue
				q = np.array([(a.x, a.y) for a in shape(cv2.resize(cv2.cvtColor(grey, cv2.COLOR_GRAY2BGR), None, fx=k, fy=k, interpolation=cv2.INTER_AREA), faces[0]).parts()], dtype=float) / k
				pair = []
				for a, b in ((q[0], q[1]), (q[2], q[3])):
					if a[0] > b[0]: a, b = b, a
					c = (a + b) / 2; m = cv2.getRotationMatrix2D((float(c[0]), float(c[1])), float(np.degrees(np.arctan2(*(b - a)[::-1]))), W / (SPAN * float(np.hypot(*(b - a)))))
					m[:, 2] += np.array([W / 2, H / 2]) - c; pair.append(cv2.warpAffine(raw, m, (W, H), flags=cv2.INTER_LINEAR))
				eyes.append(pair)
				if len(eyes) >= PER_ROUND: break
		finally:
			cap.release()
		print("   saved %d pictures of each eye%s" % (len(eyes), "" if len(eyes) >= 5 else " (few: your face was hard to see)"))
		if eyes:
			f = os.path.join(out, "%02d-%s.npz" % (n, label)); fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
			with os.fdopen(fd, "wb") as h: np.savez(h, eyes=np.array(eyes, dtype=np.uint16), label=label, tag=tag)
			os.chown(f, owner.pw_uid, owner.pw_gid); kept += 2 * len(eyes)
	print("\nDONE. %d eye pictures saved in photos/eyes. Light is now %s." % (kept, open(vc.LIGHT).read().strip()))

if __name__ == "__main__":
	main()
