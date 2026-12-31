#!/usr/bin/python3
"""Measures why recognition fails. Saves no pictures, changes nothing. About 40 seconds."""
import configparser, os, sys, time
sys.path.insert(0, "/lib/security/howdy")
import cv2, dlib, numpy as np
import paths_factory as p
import recorders.video_capture as vc

DRY = "--dry" in sys.argv
PHOTO = "--photo" in sys.argv
fooled = tried = 0
if PHOTO: print("Can a photo fool it? Keep your real face OUT of the camera's view, for example behind the phone.")
if DRY:
	vc.set_light = lambda n: None
	known = None
else:
	import json
	known = np.array([e for m in json.load(open(p.user_model_path(os.environ["SUDO_USER"]))) for e in m["data"]])

config = configparser.ConfigParser(); config.read(p.config_file_path())
limit = config.getfloat("video", "certainty")
detect = dlib.get_frontal_face_detector()
shape = dlib.shape_predictor(p.shape_predictor_5_face_landmarks_path())
encode = dlib.face_recognition_model_v1(p.dlib_face_recognition_resnet_model_v1_path())
clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
raw = []
scale = vc.VideoCapture._scale_raw
def record(self, f):
	raw.append((float(np.median(f)) - 64, float(np.percentile(f, 99)) - 64, time.monotonic(), 100 * float((f >= 1015).mean()))); return scale(self, f)
vc.VideoCapture._scale_raw = record

def light():
	try: return open(vc.LIGHT).read().strip()
	except OSError: return "?"

rounds = [("Look straight at the camera", 4), ("Again: look straight at the camera", 4),
	("Now look at the middle of the screen, as if reading", 4), ("Last: look straight at the camera", 4)]
if DRY: rounds = rounds[:2]
elif PHOTO: rounds = [("PHONE: show a clear photo of your face, full screen and bright, 20-30 cm from the camera", 5),
	("PHONE again: move it slowly closer and further away", 5), ("PRINTED photo of your face, 20-30 cm from the camera", 5)]
elif "--short" in sys.argv: rounds = [("Look straight at the camera", 3), ("Look at the middle of the screen", 3)]
else: input("Sit as you normally would. Press Enter when ready. ")
for n, (say, secs) in enumerate(rounds, 1):
	print("\n%d/%d  %s" % (n, len(rounds), say), flush=True); time.sleep(0 if DRY or PHOTO else 2)
	if PHOTO and input("Press Enter when ready, or type s to skip. ").strip().lower() == "s": continue
	raw.clear(); found = []; each = []; dist = []; pos = []; total = 0
	cap = vc.VideoCapture(config); on = None
	try:
		# One second with the light off: these frames must be dark
		t = time.monotonic(); off = []
		while time.monotonic() - t < 1:
			f = cap.internal._frame()
			if f is None: break
			off.append((time.monotonic() - t, float(np.percentile(f, 99)) - 64))
		stray = ["%.2fs:%.0f" % x for x in off if x[1] > 60]
		print("   light off: %d frames, %d bright %s" % (len(off), len(stray), " ".join(stray[:8])))
		t = time.monotonic()
		while time.monotonic() - t < secs:
			frame, grey = cap.read_frame(); total += 1
			on = on or light()
			small = cv2.resize(frame, None, fx=2/3, fy=2/3, interpolation=cv2.INTER_AREA)
			g = cv2.resize(clahe.apply(grey), None, fx=2/3, fy=2/3, interpolation=cv2.INTER_AREA)
			faces = detect(g, 1); found.append(len(faces))
			for f in faces[:1]:
				pos.append((f.center().x / g.shape[1], f.center().y / g.shape[0], f.width() / g.shape[1], f.bottom() / g.shape[0]))
				if known is not None:
					e = np.array(encode.compute_face_descriptor(small, shape(small, f), 1))
					d = 10 * np.linalg.norm(known - e, axis=1); dist.append(d.min()); each.append(d)
		end = light()
	finally:
		cap.release()
	print("   light start/end %s/%s | brightness median %s p99 %s" % (on, end,
		"%.0f..%.0f" % (min(r[0] for r in raw), max(r[0] for r in raw)), "%.0f..%.0f" % (min(r[1] for r in raw), max(r[1] for r in raw))))
	print("   exposure %d gain %d, at ceiling up to %.2f%%" % (getattr(cap.internal, "exposure", 0), getattr(cap.internal, "gain", 0), max(r[3] for r in raw)))
	print("   frames %d, with a face %d" % (total, sum(1 for c in found if c)))
	if DRY: print("   bright at " + (" ".join("%.2fs:%.0f" % (r[2] - t, r[1]) for r in raw if r[1] > 60)[:200] or "never"))
	if pos: print("   face centre x %.2f y %.2f, width %.2f, chin at %.2f of the picture height" % tuple(np.median(pos, axis=0)))
	if dist: print("   match best %.2f median %.2f worst %.2f (must be under %.1f): %d of %d pass" % (min(dist), np.median(dist), max(dist), limit, sum(d < limit for d in dist), len(dist)))
	if each: print("   median against each enrolled view: " + " ".join("%.2f" % v for v in np.median(each, axis=0)))
	tried += 1; fooled += any(d < limit for d in dist)
if PHOTO: print("\nRESULT: a photo was accepted in %d of %d tries." % (fooled, tried))
print("\nDONE. Light is now %s." % light())
