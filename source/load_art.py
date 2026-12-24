"""Loading animation for one film: renders the a7S 0.70 scene at 720x480 and packs it as changes between frames (LOADn.BIN)."""
import sys, time
import numpy as np
from PIL import Image
import scene6d as sc
from common import *
from ui_art import CAN, NAMES, INK
FPS = 15; END = 6.3
def ops(old, new):
    """[u16 skip][u16 n | 0x8000 = one colour][data]; positions run through the 720x480 picture row by row"""
    o = old.ravel(); n = new.ravel(); out = bytearray(); pos = 0
    ch = np.flatnonzero(o != n)
    if not len(ch): return b''
    cut = np.flatnonzero(np.diff(ch) > 6); starts = np.r_[ch[0], ch[cut + 1]]; ends = np.r_[ch[cut], ch[-1]] + 1
    def lit(a, b):
        nonlocal pos
        while b > a:
            m = min(b - a, 0x7fff); out.extend(struct.pack('<HH', 0, m) + n[a:a + m].tobytes()); a += m
    for a, b in zip(starts, ends):
        gap = a - pos
        while gap > 65535: out += struct.pack('<HH', 65535, 0); gap -= 65535
        if gap: out += struct.pack('<HH', gap, 0)
        seg = n[a:b]; e = np.r_[0, np.flatnonzero(np.diff(seg)) + 1, len(seg)]; L = np.diff(e); p = 0
        for k in np.flatnonzero(L >= 10):
            lit(a + p, a + e[k]); r = int(L[k])
            q = r
            while q: m = min(q, 0x7fff); out += struct.pack('<HH', 0, 0x8000 | m) + bytes([seg[e[k]]]); q -= m
            p = e[k + 1]
        lit(a + p, b); pos = b
    return bytes(out)
if __name__ == '__main__':
    i = int(sys.argv[1]); only = [float(v) for v in sys.argv[2:]]; t0 = time.time(); ts = only or [k / FPS for k in range(int(END * FPS) + 1)]
    fr = [np.asarray(sc.frame(t, CAN[i].crop((0, 0, CAN[i].width, 132)), NAMES[i], INK[i])) for t in ts]
    if only:
        for t, f in zip(ts, fr): Image.fromarray(f).save(OUT + '/test_%d_%.2f.png' % (i, t))
        sys.exit()
    fixed = np.array([(16, 16, 16), INK[i], (240, 192, 96), (225, 225, 225), (28, 28, 30), (40, 40, 43)], float)
    px = np.vstack([f[::3, ::3].reshape(-1, 3) for f in fr[6::4]]); hi = px[px.max(1) > 60]; lo = px[(px.max(1) <= 60) & (px.max(1) > 17)]
    rng = np.random.default_rng(3); lo = lo[rng.choice(len(lo), min(len(lo), len(hi) // 2), False)]
    pal = np.vstack([fixed, kmeans(np.vstack([hi, lo]), NCOL - len(fixed), fixed)])
    body = b''; old = np.full((480, 720), FIRST, np.uint8); sizes = []
    for t, f in zip(ts, fr):
        q = mapto(f, pal, bayer=5) + FIRST; q[(f == 16).all(-1)] = FIRST; b = ops(old, q); b += b'\0' * (-len(b) % 4); body += struct.pack('<II', int(t * 1000), len(b)) + b; old = q; sizes.append(len(b))
    open(OUT + '/LOAD%d.BIN' % i, 'wb').write(b'PSA2' + struct.pack('<II', len(ts), NCOL) + yuv(pal).tobytes() + body)
    print(NAMES[i], len(ts), 'frames', len(body) // 1024, 'KB, largest', max(sizes) // 1024, 'KB', round(time.time() - t0), 's')
