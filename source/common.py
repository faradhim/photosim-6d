"""Shared helpers: palette conversion, quantising, file packing."""
import ctypes, os, struct
import numpy as np
from PIL import Image
ROOT = os.environ.get('PS6D_ROOT', '/tmp/w'); ART = ROOT + '/art'; OUT = ROOT + '/out'; SRC = os.path.dirname(os.path.abspath(__file__))
_l = ctypes.CDLL(SRC + '/fsdither.so')
FIRST, LAST = 80, 254                    # palette entries the module may change (Magic Lantern keeps 0-79 and 255)
NCOL = LAST - FIRST + 1
NDYN = 108; NSTA = NCOL - NDYN           # per-film colours, shared colours
def yuv(p):
    """RGB -> 0x03YYUUVV (the module replaces the 03 with the 6D's own value for a solid colour), the same conversion as the palette that looked right on a real 6D"""
    p = np.asarray(p, float); r, g, b = p.T
    y = np.clip(np.round(.2758 * r + .5411 * g + .1037 * b), 0, 255).astype(int)
    u = np.clip(np.round(-.1341 * r - .2671 * g + .4016 * b), -128, 127).astype(int) & 255
    v = np.clip(np.round(.5555 * r - .4651 * g - .0907 * b), -128, 127).astype(int) & 255
    return (3 << 24 | y << 16 | u << 8 | v).astype('<u4')
def mapto(rgb, pal, mask=None, k=.9, bayer=0):
    rgb = np.ascontiguousarray(rgb, np.uint8); h, w = rgb.shape[:2]; pal = np.ascontiguousarray(np.round(pal), np.uint8); out = np.zeros((h, w), np.uint8)
    m = None if mask is None else np.ascontiguousarray(mask, np.uint8)
    P = lambda a: None if a is None else a.ctypes.data_as(ctypes.c_void_p)
    _l.fsmap(P(rgb), P(m), w, h, P(pal), len(pal), ctypes.c_float(k), bayer, P(out)); return out
def kmeans(px, n, fixed=None, it=14, seed=1):
    """n colours for the pixel list px; `fixed` colours exist already and attract their own pixels"""
    rng = np.random.default_rng(seed); px = np.asarray(px, np.float32).reshape(-1, 3)
    if len(px) > 60000: px = px[rng.choice(len(px), 60000, False)]
    im = Image.fromarray(px.astype(np.uint8)[None]); q = im.quantize(n, method=Image.Quantize.MEDIANCUT)
    c = np.array(q.getpalette()[:3 * n], np.float32).reshape(-1, 3)
    if len(c) < n: c = np.vstack([c, px[rng.choice(len(px), n - len(c))]])
    fx = np.zeros((0, 3), np.float32) if fixed is None else np.asarray(fixed, np.float32)
    w = np.sqrt(np.array([.3, .59, .2], np.float32))
    for _ in range(it):
        a = np.vstack([c, fx]) * w; d = (a * a).sum(1) - 2 * (px * w) @ a.T; j = d.argmin(1)
        for i in range(n):
            s = px[j == i]
            c[i] = s.mean(0) if len(s) else px[rng.integers(len(px))]
    return c
def pack_sprites(items):
    """directory of (w, h, offset) and the 8-bit pictures"""
    off = 0; d = b''; body = b''
    for a in items:
        d += struct.pack('<HHI', a.shape[1], a.shape[0], off); b = a.astype(np.uint8).tobytes(); b += b'\0' * (-len(b) % 4); body += b; off += len(b)
    return d, body
