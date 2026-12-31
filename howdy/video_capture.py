# Howdy camera adapter for the HP 13-bf0 infrared camera (OG0VA1B) and face light.
#
# Installed in place of Howdy's own video_capture.py, which dpkg keeps next to it as
# video_capture_upstream.py. Only the camera reader is replaced; frame scaling and
# everything else stays upstream. Any failure here ends in Howdy asking for the password.
import atexit
import fcntl
import glob
import os
import re
import select
import subprocess
import sys
import time

import cv2
import numpy as np

from recorders.video_capture_upstream import VideoCapture as UpstreamVideoCapture

WIDTH, HEIGHT = 640, 480
FRAME_BYTES = WIDTH * HEIGHT * 2
BLACK_LEVEL = 64
EXPOSURE, GAIN = 2000, 32          # starting point, adjusted to the scene once lit
MIN_EXPOSURE, GAIN_RANGE = 100, (16, 128)
WHITE = 1023 - BLACK_LEVEL
BRIGHT_LOW, BRIGHT_TARGET, BRIGHT_HIGH = 280, 480, 700  # brightest 0.5%, black level removed
IDLE_EXPOSURE, IDLE_GAIN = 554, 16
LIGHT = "/sys/class/leds/ir_face_light/brightness"
LIGHT_LEVEL = 43        # the driver's own maximum, about 60 mA per output
SETTLE_FRAMES = 8       # dropped after the light comes on
ADJUST_FRAMES = 6       # read after an exposure change; the last one is used
FRAME_TIMEOUT = 2.0     # seconds without a frame before giving up
LOCK_TIMEOUT = 1.0      # seconds to wait for another user of this adapter
CSI, CAPTURE = "Intel IPU6 CSI2 1", "Intel IPU6 ISYS Capture 8"
NOTES = "/run/howdy-ir"  # why a scan failed, for the login message script
STRANGER_SCORE = 4.5    # Howdy score (lower is closer); between the login limit and this, stay silent
ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}


def _run(*cmd):
	return subprocess.run(cmd, env=ENV, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
		stderr=subprocess.DEVNULL, timeout=3, check=True, text=True).stdout


def find_camera():
	"""Return (media device, sensor entity name, sensor node, video node)"""
	for media in sorted(glob.glob("/dev/media*")):
		try:
			match = re.search(r"entity \d+: (og0va1b \d+-[0-9a-f]+) ", _run("/usr/bin/media-ctl", "-d", media, "-p"))
			if match:
				name = match.group(1)
				return (media, name, _run("/usr/bin/media-ctl", "-d", media, "-e", name).strip(),
					_run("/usr/bin/media-ctl", "-d", media, "-e", CAPTURE).strip())
		except (subprocess.SubprocessError, OSError):
			continue
	return None


def set_light(level):
	with open(LIGHT, "w") as led:
		led.write(str(level))


def clear_notes():
	for name in ("stranger", "eyes"):
		try:
			os.unlink(os.path.join(NOTES, name))
		except OSError:
			pass


def leave_note(name, text):
	"""Only root can write here, but anyone may read: with sudo, the message script runs as the user"""
	try:
		os.makedirs(NOTES, exist_ok=True)
		os.chmod(NOTES, 0o755)
		path = os.path.join(NOTES, name)
		with open(path, "w") as note:
			note.write(text)
		os.chmod(path, 0o644)
	except OSError:
		pass	# only the message is lost, the scan result stays the same


def note_stranger():
	"""At the end of a login scan, leave a note if a face was seen that clearly is not the user"""
	scan = sys.modules["__main__"]	# Howdy's compare.py; its best score stays 10 if no face was measured
	score = 10 * float(getattr(scan, "lowest_certainty", 10))
	if os.geteuid() == 0 and STRANGER_SCORE <= score < 100:
		leave_note("stranger", "%.2f" % score)


class InfraredReader:
	"""The few cv2.VideoCapture methods Howdy uses, fed by v4l2-ctl"""

	def __init__(self, camera):
		media, name, self.sensor, self.video = camera
		self.stream = None
		self.lit = False
		self.exposure, self.gain = EXPOSURE, GAIN
		self.lock = self._take_lock()
		atexit.register(self.release)
		for pad in ('"%s":0' % name, '"%s":0' % CSI, '"%s":1' % CSI):
			_run("/usr/bin/media-ctl", "-d", media, "-V", "%s[fmt:Y10_1X10/%dx%d]" % (pad, WIDTH, HEIGHT))
		_run("/usr/bin/v4l2-ctl", "-d", self.video,
			"--set-fmt-video=width=%d,height=%d,pixelformat=Y10 " % (WIDTH, HEIGHT))
		_run("/usr/bin/v4l2-ctl", "-d", self.sensor, "-c",
			"test_pattern=0,exposure=%d,analogue_gain=%d" % (EXPOSURE, GAIN))
		self.stream = subprocess.Popen(
			["/usr/bin/v4l2-ctl", "-d", self.video, "--stream-mmap=4", "--stream-to=-"],
			env=ENV, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)

	def _take_lock(self):
		"""Only one user at a time: a second one would reset the first one's camera"""
		lock, deadline = open(self.video, "rb", buffering=0), time.monotonic() + LOCK_TIMEOUT
		while True:
			try:
				fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
				return lock
			except OSError:
				if time.monotonic() > deadline:
					lock.close()
					raise OSError("it is already in use")
				time.sleep(0.05)

	def _frame(self):
		"""One raw frame, or None if the camera stops delivering"""
		if self.stream is None:
			return None
		data, deadline = bytearray(), time.monotonic() + FRAME_TIMEOUT
		fd = self.stream.stdout.fileno()
		while len(data) < FRAME_BYTES:
			left = deadline - time.monotonic()
			if left <= 0 or not select.select([fd], [], [], left)[0]:
				return None
			chunk = os.read(fd, FRAME_BYTES - len(data))
			if not chunk:
				return None
			data += chunk
		return np.frombuffer(bytes(data), dtype="<u2").reshape(HEIGHT, WIDTH)

	def _adjust(self, frame):
		"""Steer exposure so a near face is neither washed out nor dark. True if changed."""
		bright = float(np.percentile(frame[::4, ::4], 99.5)) - BLACK_LEVEL
		if BRIGHT_LOW <= bright <= BRIGHT_HIGH:
			return False
		# At the ceiling the real brightness is unknown, so take a bigger step
		factor = 0.35 if bright > 0.97 * WHITE else min(BRIGHT_TARGET / max(bright, 1.0), 4.0)
		total = self.exposure * self.gain * factor
		gain = int(min(max(total / EXPOSURE, GAIN_RANGE[0]), GAIN_RANGE[1]))
		exposure = int(min(max(total / gain, MIN_EXPOSURE), EXPOSURE))
		if (exposure, gain) == (self.exposure, self.gain):
			return False
		self.exposure, self.gain = exposure, gain
		_run("/usr/bin/v4l2-ctl", "-d", self.sensor, "-c", "exposure=%d,analogue_gain=%d" % (exposure, gain))
		return True

	def grab(self):
		return self._frame() is not None

	def read(self):
		if not self.lit and self.stream is not None:
			# Only now, so the light stays off while the recognition models load
			self.lit = True
			try:
				set_light(LIGHT_LEVEL)
			except OSError:
				return False, None
			for _ in range(SETTLE_FRAMES):
				if self._frame() is None:
					return False, None
		frame = self._frame()
		for _ in range(5):
			if frame is None:
				return False, None
			try:
				if not self._adjust(frame):
					break
			except (subprocess.SubprocessError, OSError):
				return False, None
			for _ in range(ADJUST_FRAMES):	# frames already under way with the old setting
				frame = self._frame()
		return frame is not None, frame

	def get(self, prop):
		return {cv2.CAP_PROP_FRAME_WIDTH: WIDTH, cv2.CAP_PROP_FRAME_HEIGHT: HEIGHT}.get(prop, 0)

	def set(self, prop, value):
		return False

	def isOpened(self):
		return self.stream is not None

	def release(self):
		if self.lit:
			self.lit = False
			try:
				set_light(0)
			except OSError:
				pass	# the driver switches it off by itself after 8 seconds
		stream, self.stream = self.stream, None
		if stream is not None:
			stream.terminate()
			try:
				stream.wait(2)
			except subprocess.TimeoutExpired:
				stream.kill()
			stream.stdout.close()
			try:
				_run("/usr/bin/v4l2-ctl", "-d", self.sensor, "-c",
					"exposure=%d,analogue_gain=%d" % (IDLE_EXPOSURE, IDLE_GAIN))
			except (subprocess.SubprocessError, OSError):
				pass
		lock, self.lock = self.lock, None
		if lock is not None:
			lock.close()


class VideoCapture(UpstreamVideoCapture):
	def __init__(self, config):
		self.internal = None
		if hasattr(sys.modules["__main__"], "lowest_certainty"):
			clear_notes()
			atexit.register(note_stranger)
		self.camera = find_camera()
		if self.camera is not None:
			# Upstream only checks that this path exists
			config.set("video", "device_path", self.camera[3])
		super().__init__(config)

	def _create_reader(self):
		if self.camera is None:
			print("The infrared camera was not found")
			raise SystemExit(14)
		self.config.set("video", "raw_black_level", str(BLACK_LEVEL))
		self.fw, self.fh = WIDTH, HEIGHT
		try:
			self.internal = InfraredReader(self.camera)
		except (subprocess.SubprocessError, OSError) as error:
			print("Could not start the infrared camera: %s" % error)
			raise SystemExit(14)
