# Howdy extra check: the recognised person must have their eyes open.
#
# Howdy treats a check that crashes as passed, so everything here is wrapped: any error
# is a refusal, and Howdy then asks for the password. Identity is checked again in every
# frame, so nobody can match with a sleeping face and then show their own open eyes.
#
# The model is trained on the owner's own eyes with eye-capture.py and eye-train.py.
import sys
import time

import cv2
import numpy as np

from rubberstamps import RubberStamp

MODEL = "/etc/howdy-ir/eye-model.npz"
ABORT = 12			# Howdy result that refuses without showing "Unknown error" on screen
W, H, SPAN = 96, 64, 2.2	# eye picture; its width is 2.2 x the distance between the eye corners
OPEN, IN_A_ROW = 0.7, 3		# score needed, and how many frames in a row


def eye_pictures(raw, points):
	"""Level pictures of both eyes from a raw frame, given dlib's 5 face points"""
	pictures = []
	for a, b in ((points[0], points[1]), (points[2], points[3])):
		if a[0] > b[0]:
			a, b = b, a
		width = float(np.hypot(*(b - a)))
		if width < 8:
			return None
		c = (a + b) / 2
		m = cv2.getRotationMatrix2D((float(c[0]), float(c[1])), float(np.degrees(np.arctan2(*(b - a)[::-1]))), W / (SPAN * width))
		m[:, 2] += np.array([W / 2, H / 2]) - c
		pictures.append(cv2.warpAffine(raw, m, (W, H), flags=cv2.INTER_LINEAR))
	return pictures


def features(eye):
	"""Shape features of one eye picture, independent of its brightness"""
	low, high = np.percentile(eye, (2, 98))
	grey = (np.clip((eye - low) / max(high - low, 1e-3), 0, 1) * 255).astype(np.uint8)
	grey = cv2.resize(cv2.GaussianBlur(grey, (3, 3), 0), (48, 32), interpolation=cv2.INTER_AREA)
	hog = cv2.HOGDescriptor((48, 32), (16, 16), (8, 8), (8, 8), 9).compute(grey).ravel()
	small = cv2.resize(grey, (12, 8), interpolation=cv2.INTER_AREA).astype(np.float32).ravel() / 255
	return np.concatenate([hog, (small - small.mean()) / (small.std() + 1e-6) * .05])


class EyeModel:
	def __init__(self, path=None):
		with np.load(path or MODEL, allow_pickle=False) as data:
			self.mean, self.weights = data["mu"].astype(float), data["w"].astype(float)
		if self.weights.shape != (self.mean.size + 1,) or not np.all(np.isfinite(self.weights)):
			raise ValueError("the eye model is damaged")

	def openness(self, pictures):
		"""0 (closed) to 1 (open), both eyes averaged"""
		logits = []
		for side, eye in enumerate(pictures):
			eye = eye.astype(np.float32) - 64
			x = features(eye if side == 0 else eye[:, ::-1]) - self.mean
			logits.append(np.clip(x @ self.weights[:-1] + self.weights[-1], -20, 20))
		value = float(1 / (1 + np.exp(-np.mean(logits))))
		if len(logits) != 2 or not np.isfinite(value):
			raise ValueError("no usable answer from the eye model")
		return value


class EyeCheck:
	"""Looks at one frame at a time; used by the login check and by eye-test.py"""

	def __init__(self, capture, detector, points, encoder, clahe, encodings, limit, scale, model=None):
		self.capture, self.detector, self.points, self.encoder, self.clahe = capture, detector, points, encoder, clahe
		self.encodings, self.limit, self.scale = np.array(encodings), float(limit), float(scale)
		self.model = model or EyeModel()

	def frame(self):
		"""Return (openness, match) for the enrolled person in the next frame, or (0, None)"""
		ok, raw = self.capture.internal.read()
		if not ok:
			raise OSError("the camera stopped")
		grey, k = self.capture._scale_raw(raw), self.scale
		small = cv2.resize(cv2.cvtColor(grey, cv2.COLOR_GRAY2BGR), None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
		best = (0.0, None)
		for face in self.detector(cv2.resize(self.clahe.apply(grey), None, fx=k, fy=k, interpolation=cv2.INTER_AREA), 1):
			shape = self.points(small, getattr(face, "rect", face))
			match = float(np.linalg.norm(self.encodings - np.array(self.encoder.compute_face_descriptor(small, shape, 1)), axis=1).min())
			if best[1] is None or match < best[1]:
				eyes = eye_pictures(raw, np.array([(p.x, p.y) for p in shape.parts()], dtype=float) / k)
				best = (self.model.openness(eyes) if eyes and 0 < match < self.limit else 0.0, match)
		return best


class eyes_open(RubberStamp):
	def declare_config(self):
		pass

	def run(self):
		reason = "closed"
		try:
			if self.check() is True:
				return True
		except Exception as error:
			print("Eye check failed: %s" % error)
			reason = "error"
		try:	# imported here because Howdy skips a check that fails to load, which would let closed eyes in
			from recorders.video_capture import leave_note
			leave_note("eyes", reason)
		except Exception:
			pass	# only the message is lost, the refusal below still happens
		sys.exit(ABORT)

	def check(self):
		scan = sys.modules["__main__"]	# Howdy's compare.py
		check = EyeCheck(self.video_capture, self.face_detector, self.pose_predictor, scan.face_encoder,
			self.clahe, scan.encodings, scan.video_certainty, scan.scaling_factor)
		in_a_row, end = 0, time.monotonic() + min(float(self.options["timeout"]), 3.0)
		while time.monotonic() < end:
			in_a_row = in_a_row + 1 if check.frame()[0] >= OPEN else 0
			if in_a_row >= IN_A_ROW:
				return True
		return False
