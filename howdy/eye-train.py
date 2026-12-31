#!/usr/bin/python3
"""Trains the open-eyes check on the pictures from eye-capture.py. Runs only on this computer.
Usage: eye-train.py photos/eyes eye-model.npz"""
import glob, os, sys
sys.path[:0] = ["/lib/security/howdy", os.path.dirname(os.path.abspath(__file__))]
import cv2, numpy as np
from eyes_open import features

X, y = [], []
for name in sorted(glob.glob(sys.argv[1] + "/*.npz")):
	with np.load(name) as data:
		for pair in data["eyes"].astype(np.float32) - 64:
			for side, eye in enumerate(pair):
				eye = np.ascontiguousarray(eye if side == 0 else eye[:, ::-1])
				for angle, dx, dy, zoom in ((0, 0, 0, 1), (6, 3, 0, 1), (-6, -3, 0, 1), (0, 0, 3, 1.08), (0, 0, -3, .93)):
					m = cv2.getRotationMatrix2D((48, 32), angle, zoom); m[:, 2] += (dx, dy)
					X.append(features(cv2.warpAffine(eye, m, (96, 64), borderMode=cv2.BORDER_REPLICATE))); y.append(str(data["label"]) == "open")
X, y = np.array(X), np.array(y, float); mu = X.mean(0); Z = np.c_[X - mu, np.ones(len(X))]; w = np.zeros(Z.shape[1])
c = np.where(y > 0, .5 / y.sum(), .5 / (1 - y).sum()); reg = np.r_[np.full(len(mu), 1e-4), 0]
for _ in range(25):	# logistic regression, Newton's method
	q = 1 / (1 + np.exp(-np.clip(Z @ w, -30, 30))); H = (Z * (c * q * (1 - q) + 1e-9)[:, None]).T @ Z + np.diag(reg + 1e-9)
	d = np.linalg.solve(H, Z.T @ (c * (q - y)) + reg * w); w -= d
	if abs(d).max() < 1e-6: break
np.savez(sys.argv[2], mu=mu.astype(np.float32), w=w.astype(np.float32)); os.chmod(sys.argv[2], 0o600)
print("trained on %d pictures (%d open), saved %s" % (len(y) // 5, y.sum() // 5, sys.argv[2]))
