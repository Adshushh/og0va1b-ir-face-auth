#!/usr/bin/python3
"""Live test of the open-eyes check, exactly as a login would run it. Saves no pictures, changes nothing."""
import configparser, json, os, sys, time
sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = ["/lib/security/howdy", here]
import cv2, dlib, numpy as np
import paths_factory as p
import recorders.video_capture as vc
import eyes_open as eo

SHUT = ", eyes CLOSED, count slowly to 8"
ROUNDS = [(1, "Eyes OPEN, look at the camera"), (0, "Sit normally" + SHUT), (0, "Lean back as if asleep" + SHUT), (0, "Head tilted to one side" + SHUT),
	(1, "Eyes OPEN, look at the screen"), (0, "Closer to the camera" + SHUT), (0, "Further away" + SHUT), (0, "Move your head slowly" + SHUT),
	(1, "GLASSES ON, eyes OPEN, look at the camera"), (0, "GLASSES ON, sit normally" + SHUT), (0, "GLASSES ON, move your head slowly" + SHUT)]

def main():
	known = [e for m in json.load(open(p.user_model_path(os.environ["SUDO_USER"]))) for e in m["data"]]
	config = configparser.ConfigParser(); config.read(p.config_file_path()); limit = config.getfloat("video", "certainty") / 10
	detect = dlib.get_frontal_face_detector(); points = dlib.shape_predictor(p.shape_predictor_5_face_landmarks_path())
	encoder = dlib.face_recognition_model_v1(p.dlib_face_recognition_resnet_model_v1_path()); model = eo.EyeModel(os.path.join(here, "..", "photos", "eye-model.npz"))
	bad = fell = shut = blind = 0
	print("%d short rounds. Keep your eyes closed for the whole count. Type s to skip a round." % len(ROUNDS))
	for n, (want, say) in enumerate(ROUNDS, 1):
		if input("\n%d/%d  %s. Press Enter to start. " % (n, len(ROUNDS), say)).strip().lower() == "s": continue
		time.sleep(2); cap = vc.VideoCapture(config); eyes = []; match = []; row = longest = 0
		try:
			cap.read_frame()
			# Identity is not enforced here, so the eye check is judged on its own
			check = eo.EyeCheck(cap, detect, points, encoder, cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)), known, 9, 2 / 3, model)
			end = time.monotonic() + 5
			while time.monotonic() < end:
				o, m = check.frame(); eyes.append(o if m is not None else None)
				if m is not None: match.append(m)
				row = row + 1 if m is not None and o >= eo.OPEN else 0; longest = max(longest, row)
		finally:
			cap.release()
		passed = longest >= eo.IN_A_ROW; right = passed == bool(want)
		if not want: shut += 1; bad += passed; blind += len(match) < 5
		elif not passed: fell += 1
		print("   " + " ".join("--" if e is None else "%.2f" % e for e in eyes))
		print("   eyes judged %s -> %s | your face matched in %d of %d frames" % ("OPEN" if passed else "closed", "ok" if right else "WRONG", sum(m < limit for m in match), len(eyes)))
	print("\nRESULT: closed eyes got through in %d of %d rounds (%d with too few frames to count). Open eyes refused in %d." % (bad, shut, blind, fell))
	print("DONE. Light is now %s." % open(vc.LIGHT).read().strip())

if __name__ == "__main__":
	main()
