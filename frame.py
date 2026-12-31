"""Reads one raw 10-bit 640x480 frame from stdin. Prints brightness; saves a PNG if given a path."""
import array, os, struct, sys, zlib
W, H = 640, 480
b = sys.stdin.buffer.read(W * H * 2)
if len(b) < W * H * 2:
    sys.exit("no frame received")
d = array.array("H"); d.frombytes(b)
s = sorted(d); n = len(s)
print("median %d  bright parts (p99) %d  max %d  overexposed %.1f%%" % (s[n // 2], s[n * 99 // 100], s[-1], 100 * sum(v >= 1015 for v in d) / n))
if len(sys.argv) > 1:
    lo, hi = 64, max(s[n * 995 // 1000], 96)
    lut = [min(255, max(0, round(255 * (max(v - lo, 0) / (hi - lo)) ** 0.6))) for v in range(65536)] if hi > lo else None
    rows = b"".join(b"\0" + bytes(lut[v] for v in d[y * W:(y + 1) * W]) for y in range(H))
    c = lambda t, x: struct.pack(">I", len(x)) + t + x + struct.pack(">I", zlib.crc32(t + x))
    with os.fdopen(os.open(sys.argv[1], os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + c(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 0, 0, 0, 0)) + c(b"IDAT", zlib.compress(rows)) + c(b"IEND", b""))
