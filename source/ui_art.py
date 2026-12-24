"""Selection screen art for the 6D (720x480, 8-bit). Same design as PhotoSim for the a7S 0.70/0.72, laid out for a 3:2
screen. The film goes in User Def. 3, so there is nothing to pick but the film. Writes UI.BIN, FILM0-4.BIN and layout.h."""
import json, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from common import *
F = '/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf'
B_ = lambda s: ImageFont.truetype(F % '-Bold', s)
R_ = lambda s: ImageFont.truetype(F % '', s)
BG = (16, 16, 16); SUR = (6, 6, 7); AMB = (240, 176, 64); GOLD = (240, 192, 96); SEL = (38, 38, 42)
NAMES = ['Stock', 'Tri-Pan 400', 'Portrait 400', 'Velvet 50', 'K-Chrome 64']
DESC = ['Camera as Canon made it', 'Black & white negative', 'Color negative', 'Color slide', 'Vintage color slide']
ABOUT = ["The camera's own color and tone, with no film look applied.",
         "Classic fast black-and-white film with a soft toe and firm contrast.",
         "Professional color negative film. Soft contrast, warm natural skin tones and a gentle roll-off into bright highlights.",
         "Slow color slide film. Very saturated color, deep blacks and punchy contrast for landscapes. Try -1/3 to -2/3 EV.",
         "Classic daylight slide film. Warm, rich reds, deep blues and dense shadows. Try -1/3 EV for richer color."]
INK = [(0x46, 0xd2, 0x5a), (0xe6, 0xe6, 0xe6), (0xe0, 0x60, 0x7a), (0xf6, 0xc5, 0x40), (0xe0, 0x2a, 0x2a)]
BASE = [((60, 60, 64), (30, 30, 33)), ((92, 92, 98), (58, 58, 62)), ((196, 110, 52), (128, 62, 28)), ((44, 44, 46), (16, 16, 18)), ((44, 44, 46), (16, 16, 18))]
CH = json.load(open(ART + '/chart.json'))['chart']
rgb = lambda h: tuple(bytes.fromhex(h))
PH = [Image.open(ART + '/photo%d.png' % i) for i in range(5)]
CAN = []
for i in range(5):
    c = Image.open(ART + '/can%d.png' % i); CAN.append(c.crop((0, 0, c.width, 132)))
# ---- geometry ----
ORDER = [1, 2, 3, 4, 0]                               # films in the order of the frames, as on the a7S; Stock is last
PX, PY, PW, PHH = 0, 0, 720, 292                      # per-film panel: text column + viewfinder
VX, VY, VW, VH = 367, 20, 333, 222
SX, SY, SW, SH = 8, 298, 704, 136                     # strip box, over the full width
CX, CY, CW, CHH = 8, 298, 100, 136                    # canister chamber
WX0, WX1 = 112, 648; FY, FH = 308, 116; P = 180; TW, TH = 138, 92; GX = 380
KX, KY, KW, KH, KN = 656, 298, 56, 136, 8
DW, DH, DP = 196, 18, 18; DX, DY = GX - DW // 2, 439  # frame dots and number, under the middle frame
HY, TY = 459, 440                                     # hint line, REWIND/ADVANCE labels
STX, STY, STW, STH = 20, 110, 200, 20                 # status line
def wrap(t, f, w):
    out = []; l = ''
    for x in t.split():
        if f.getlength((l + ' ' + x).strip()) > w: out.append(l); l = x
        else: l = (l + ' ' + x).strip()
    return out + [l]
def panel(i):
    im = Image.new('RGB', (720, 480), BG); d = ImageDraw.Draw(im); ink = INK[i]
    d.text((20, 10), 'DRJS PhotoSim', font=B_(13), fill=GOLD)
    d.text((19, 38), NAMES[i], font=B_(27), fill=(255, 255, 255)); d.text((20, 76), DESC[i], font=B_(13), fill=(206, 206, 206))
    d.rectangle([20, 100, 86, 103], fill=ink)
    for k, l in enumerate(wrap(ABOUT[i], R_(14), 318)): d.text((20, 138 + k * 19), l, font=R_(14), fill=(180, 180, 180))
    x0, y0, w, h, g = 20, 208, 50, 16, 3
    for k in range(24):
        x = x0 + k % 6 * (w + g); y = y0 + k // 6 * (h + g); d.rectangle([x, y, x + w - 1, y + h - 1], fill=rgb(CH[i][k]))
    d.rounded_rectangle([VX - 12, VY - 12, VX + VW + 11, VY + VH + 43], 18, fill=SUR)
    ph = PH[i].resize((VW, VH), Image.LANCZOS)
    m = Image.new('L', (VW * 2, VH * 2), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, VW * 2 - 1, VH * 2 - 1], 20, fill=255); m = m.resize((VW, VH), Image.LANCZOS)
    v = Image.new('L', (VW // 4, VH // 4), 0); ImageDraw.Draw(v).ellipse([-VW * .0625, -VH * .075, VW * .3125, VH * .325], fill=255); v = v.filter(ImageFilter.GaussianBlur(10)).resize((VW, VH), Image.BICUBIC)
    ph = Image.composite(ph, Image.blend(ph, Image.new('RGB', ph.size), .35), v); im.paste(ph, (VX, VY), m)
    bx0, by0, bx1, by1 = VX + 58, VY + 36, VX + VW - 58, VY + VH - 36
    for x, y, a, b in ((bx0, by0, 1, 1), (bx1, by0, -1, 1), (bx0, by1, 1, -1), (bx1, by1, -1, -1)): d.line([(x, y + b * 19), (x, y), (x + a * 19, y)], fill=(20, 20, 20), width=2)
    d.rectangle([VX + VW // 2 - 6, VY + VH // 2 - 6, VX + VW // 2 + 6, VY + VH // 2 + 6], outline=(20, 20, 20), width=2)
    y = VY + VH + 12
    for t, dx, f in (('P', 6, B_(13)), ('125', 30, B_(13)), ('F5.6', 70, B_(13)), ('ISO', 118, R_(13)), ('100', 146, B_(13))): d.text((VX + dx, y), t, font=f, fill=(236, 236, 228))
    n = NAMES[i].upper(); d.text((VX + VW - 6 - B_(13).getlength(n), y), n, font=B_(13), fill=ink)
    return im.crop((PX, PY, PX + PW, PY + PHH))
def status(i, loaded):
    im = Image.new('RGB', (STW, STH), BG); ImageDraw.Draw(im).text((0, 2), 'Loaded in the camera' if loaded else 'Press SET to load', font=R_(13), fill=INK[i] if loaded else (146, 146, 146)); return im
def dots(i):
    n = ORDER.index(i); S = 4; im = Image.new('RGB', (DW * S, DH * S), BG); d = ImageDraw.Draw(im)
    for k in range(5): d.ellipse([(3 + k * DP) * S, 3 * S, (13 + k * DP) * S, 13 * S], fill=INK[i] if k == n else (70, 70, 72))
    im = im.resize((DW, DH), Image.LANCZOS); ImageDraw.Draw(im).text((104, 1), 'Frame %d of 5' % (n + 1), font=B_(13), fill=(146, 146, 146)); return im
def strip():
    im = Image.new('RGB', (5 * P, FH)); d = ImageDraw.Draw(im)
    for i in range(5):
        x0 = (4 - ORDER.index(i)) * P; e, b = BASE[i]
        d.rectangle([x0, 0, x0 + P - 1, FH - 1], fill=b); d.rectangle([x0, 0, x0 + P - 1, 2], fill=e); d.rectangle([x0, FH - 3, x0 + P - 1, FH - 1], fill=e)
        im.paste(PH[i].resize((TW, TH), Image.LANCZOS), (x0 + (P - TW) // 2, (FH - TH) // 2))
        for x in range(x0 + 3, x0 + P, 12): d.rectangle([x, 4, x + 5, 9], fill=(10, 8, 6)); d.rectangle([x, FH - 10, x + 5, FH - 5], fill=(10, 8, 6))
    return im
def knob(ph):
    a = np.zeros((KH, KW, 3), np.uint8); y = np.arange(KH); a[:] = (40 + 30 * np.sin(np.pi * y / KH)).astype(np.uint8)[:, None, None]
    for k in range(40):
        g = (k + ph / KN) / 40 * 2 * math.pi
        if math.cos(g) > .05:
            c = KH / 2 - KH / 2 * math.sin(g); w = .6 + 1.6 * math.cos(g); a[max(0, int(c - w / 2)):int(c + w / 2) + 1, 3:-3] = 92
    return Image.fromarray(a)
def text(t, f, col, h, bg=BG, w=None, ty=2):
    w = w or int(f.getlength(t)) + 4; im = Image.new('RGB', (w, h), bg); ImageDraw.Draw(im).text(((w - f.getlength(t)) / 2, ty), t, font=f, fill=col); return im
HINTS = ['Left/Right: wind film    SET: load and shoot    INFO: about', 'Recording: the film can\'t be changed', 'SET or INFO: back']
def about():
    im = Image.new('RGB', (720, 480), BG); d = ImageDraw.Draw(im); d.text((40, 24), 'DRJS PhotoSim for EOS 6D', font=B_(24), fill=GOLD); d.text((560, 33), 'Version 0.86', font=R_(14), fill=(150, 150, 150)); d.rectangle([40, 62, 680, 63], fill=(70, 70, 74))
    y = 78
    for t, c in (("Film looks", 1), ("A tone curve and color table in User Def. 3, plus sliders, modeled on", 0), ("manufacturers' published data sheets. The viewfinder photos show the", 0), ("idea of each film, not the camera's exact output.", 0),
                 ("Built on the work of", 1), ("Magic Lantern project and contributors (GPL). Looks built with", 0), ("colour-science (BSD-3-Clause). DejaVu fonts.", 0), ("Photo", 1), ("DRJs Photography. Film versions made from the same photo.", 0), ("Please note", 1),
                 ("Not affiliated with or endorsed by Canon, the Magic Lantern project or", 0), ("any film maker. No warranty: use at your own risk.", 0), ("Written with an AI assistant.", 0), ("Shot log", 1), ("ML/DATA/PHOTOSIM/SHOTS.CSV", 0)):
        if c: y += 7
        d.text((40, y), t, font=B_(15) if c else R_(15), fill=(235, 235, 235) if c else (180, 180, 180)); y += 22
    return im
def rgba_over(c, bg):
    b = Image.new('RGBA', c.size, bg + (255,)); b.alpha_composite(c); return b.convert('RGB')
def cans(h, body):
    out = []
    for i, c in enumerate(CAN):
        if body: c = c.crop((0, 0, 62, 132))
        c = c.resize((round(c.width * h / 132), h), Image.LANCZOS); out.append((rgba_over(c, (10, 10, 11)), np.asarray(c)[..., 3] > 110))
    return out
if __name__ == '__main__':
    st = strip(); dim = Image.fromarray((np.asarray(st) * .35).astype(np.uint8)); kn = [knob(k) for k in range(KN)]; big = cans(CHH - 8, False)
    greys = [(v, v, v) for v in (30, 52, 78, 108, 146, 180, 212, 255)]
    fixed = np.array([BG, SUR, SEL, AMB, GOLD, (10, 10, 11), (20, 20, 22), (200, 202, 206), (124, 100, 54)] + greys, float)
    ap = lambda im: np.asarray(im).reshape(-1, 3)
    train = np.vstack([ap(st)[::4], ap(dim)[::12], ap(kn[0])[::6]] + [np.asarray(c)[m] for c, m in big] + [np.asarray(big[2][0])[big[2][1]]] * 2)     # the blue sky must not take all the colours
    spal = np.vstack([fixed, kmeans(train, NSTA - len(fixed), fixed)]); S0 = FIRST + NDYN
    sq = lambda im, k=.0, bayer=0: mapto(np.asarray(im), spal, k=k, bayer=bayer) + S0
    ids = []; sp = []
    def add(n, a): ids.append(n); sp.append(a)
    add('STRIP', sq(st, .85)); add('STRIP_DIM', sq(dim, .85))
    for i, (c, m) in enumerate(big): add('CAN%d' % i, np.where(m, sq(c, .6), 0))
    for k in range(KN): add('KNOB%d' % k, sq(kn[k]))
    for t in ('REWIND', 'ADVANCE'): add(t, sq(text(t, B_(12), (112, 112, 112), 16, w=round(B_(12).getlength(t)) + 2, ty=1)))
    for k, h in enumerate(HINTS): add('HINT%d' % k, sq(text(h, R_(13), (150, 150, 150), 20, w=560)))
    add('ABOUT', sq(about()))
    d, body = pack_sprites(sp)
    open(OUT + '/UI.BIN', 'wb').write(b'PSU2' + struct.pack('<II', len(sp), NSTA) + yuv(spal).tobytes() + d + body)
    rep = {}
    for i in range(5):
        im = np.asarray(panel(i)); stim = [np.asarray(status(i, k)) for k in (0, 1)] + [np.asarray(dots(i))]
        ink = np.array(INK[i], float); bg = np.array(BG, float); tr = [bg + (ink - bg) * f for f in (.35, .7, 1)] ; gr = [np.full(3, v, float) for v in (28, 48, 72, 98, 124, 146, 172, 196, 226, 255)]; go = [bg + (np.array(GOLD) - bg) * f for f in (.35, .7, 1)]
        fx = np.unique(np.round(np.vstack([tr, gr, go, [rgb(c) for c in CH[i]]])), axis=0); ph = im[VY - PY:VY - PY + VH, VX - PX:VX - PX + VW]
        mo = ph[int(VH * .10):int(VH * .81), int(VW * .45):int(VW * .55)].reshape(-1, 3); tr2 = np.vstack([ap(ph)[::2]] + [mo] * 3)     # more weight for the monument
        pal = np.vstack([fx, kmeans(tr2, NDYN - len(fx), fx, seed=i)])
        q = np.zeros(im.shape[:2], np.uint8); isbg = (im == np.array(BG)).all(-1); issur = (im == np.array(SUR)).all(-1); inph = np.zeros(isbg.shape, bool); inph[VY - PY:VY - PY + VH, VX - PX:VX - PX + VW] = 1
        isbg &= ~inph; q[:] = mapto(im, pal, ~(isbg | issur) & ~inph, k=0) + FIRST; p2 = mapto(im, pal, inph, k=.9) + FIRST; q = np.where(inph, p2, q); q[isbg] = S0; q[issur] = S0 + 1
        ss = [np.where((s == np.array(BG)).all(-1), S0, mapto(s, pal, k=0) + FIRST) for s in stim]
        d, body = pack_sprites([q] + ss); open(OUT + '/FILM%d.BIN' % i, 'wb').write(b'PSF2' + struct.pack('<II', 4, NDYN) + yuv(pal).tobytes() + d + body); print(NAMES[i], 'fixed', len(fx), 'photo colours', NDYN - len(fx))
    G = dict(PX=PX, PY=PY, PW=PW, PH=PHH, SX=SX, SY=SY, SW=SW, SH=SH, CX=CX, CY=CY, CW=CW, CH=CHH, WX0=WX0, WX1=WX1, FY=FY, FH=FH, PITCH=P, THUMB_W=TW, GX=GX, KX=KX, KY=KY, KN=KN, DX=DX, DY=DY, HY=HY, TY=TY, STX=STX, STY=STY, STW=STW, STH=STH)
    with open(ROOT + '/src/photosim/layout.h', 'w') as f:
        f.write('/* Generated by ui_art.py - do not edit */\n#pragma once\n#define PAL_FIRST %d\n#define PAL_COUNT %d\n#define PAL_DYN %d\n#define PAL_STATIC %d\n' % (FIRST, NCOL, NDYN, NSTA))
        for k, n in enumerate(('BG', 'SURROUND', 'SEL', 'AMBER', 'GOLD', 'CHAMBER', 'BODY', 'RAIL', 'FRAME_FIXED')): f.write('#define C_%s %d\n' % (n, S0 + k))
        for k, v in G.items(): f.write('#define L_%s %d\n' % (k, v))
        f.write('enum {' + ', '.join('S_' + n for n in ids) + ', S_COUNT};\nenum {F_PANEL, F_READY, F_LOADED, F_DOTS, F_COUNT};\n')
