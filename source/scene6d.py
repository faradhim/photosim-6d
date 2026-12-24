"""Loading scene v4 for DRJS PhotoSim (640x480), modelled on a black SLR seen from the back (user's reference photo).
- all-black body: top plate with shoulders, prism with hot shoe (flash holder), rectangular eyepiece with pale window,
  small round button beside it; knurled shutter-speed dial with silver centre, flat advance lever, release button
- loading spindle (rewind knob) on the left: knurled base wheel, shaft, knob disc with crank. Pulled up to load,
  pushed down after the canister tucks in; its fork drops into the canister.
- interior: chamber recess, gate with 4 chrome rails and metal shutter blades, black sprocket roller,
  white take-up spool with gear base
- back door hinged on the right, starts swung open past square (~115 deg) showing its inside (dotted pressure plate,
  spring bar, felt light seal); closes through edge-on to the leatherette outside with latch and memo holder.
The camera layer is drawn on an 800x600 logical canvas and shown at 0.8x so the open door fits on screen."""
import math, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

S = 2
LW, LH = 800, 600          # logical camera canvas
CW, CH_ = LW * S, LH * S
OUT_W, OUT_H = 720, 480
CS, CDX, CDY = 0.88, 98, -13        # camera layer scale and place: the camera body is in the middle of the 720x480 screen
FB = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
FR = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
FC = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'

# geometry on the logical canvas
BX0, BX1 = 28, 568
TOP0, TOP1 = 196, 262          # top plate
BOD0, BOD1 = 262, 456          # body (back opening area)
OPEN = (44, 272, 552, 448)
CHB = (54, 280, 176, 440)      # film chamber
LIP = 24
GATE = (214, 288, 398, 432)
RAILS = (294, 302, 418, 426)   # y of the 4 rails: outer top, inner top, inner bottom, outer bottom
FILM_T, FILM_B = 300, 420
SPR = (410, 286, 432, 436)     # sprocket roller
TAKE = (452, 296, 512, 430)    # take-up spool
KNOB_X = 115                   # loading spindle (rewind) axis = middle of the chamber and of the canister
CAN_K = 116 / 91; CAN_BODY = 62  # canister art: scale, and width of the canister without the film end
DIAL_X = 452                   # shutter dial axis
PRISM = (236, 132, 360, 196)

def s(v): return int(round(v * S))
def lerp(a, b, t): return a + (b - a) * t
def ease(t): t = max(0., min(1., t)); return t * t * (3 - 2 * t)
def ease_in(t): t = max(0., min(1., t)); return t * t
def ease_out(t): t = max(0., min(1., t)); return 1 - (1 - t) * (1 - t)
def D(img): return ImageDraw.Draw(img)
def rect(img, b, c):
    if b[2] > b[0] and b[3] > b[1]: D(img).rectangle([s(b[0]), s(b[1]), s(b[2]) - 1, s(b[3]) - 1], fill=c)
def rrect(img, b, r, c):
    if b[2] > b[0] and b[3] > b[1]: D(img).rounded_rectangle([s(b[0]), s(b[1]), s(b[2]) - 1, s(b[3]) - 1], radius=s(r), fill=c)
def poly(img, pts, c): D(img).polygon([(s(x), s(y)) for x, y in pts], fill=c)
def ell(img, b, c): D(img).ellipse([s(b[0]), s(b[1]), s(b[2]) - 1, s(b[3]) - 1], fill=c)
def line(img, a, b, c, w=1): D(img).line([(s(a[0]), s(a[1])), (s(b[0]), s(b[1]))], fill=c, width=max(1, int(w * S)))
def _grad(stops, n):
    xs = np.linspace(0, 1, n); out = np.zeros((n, 3)); P = [p for p, _ in stops]; C = np.array([c for _, c in stops], float)
    for k in range(3): out[:, k] = np.interp(xs, P, C[:, k])
    return out.astype(np.uint8)
def vgrad(img, b, stops, mask=None):
    x0, y0, x1, y1 = s(b[0]), s(b[1]), s(b[2]), s(b[3])
    if x1 <= x0 or y1 <= y0: return
    img.paste(Image.fromarray(np.repeat(_grad(stops, y1 - y0)[:, None, :], x1 - x0, 1), 'RGB'), (x0, y0), mask)
def hgrad(img, b, stops, mask=None):
    x0, y0, x1, y1 = s(b[0]), s(b[1]), s(b[2]), s(b[3])
    if x1 <= x0 or y1 <= y0: return
    img.paste(Image.fromarray(np.repeat(_grad(stops, x1 - x0)[None, :, :], y1 - y0, 0), 'RGB'), (x0, y0), mask)
def rmask(b, r):
    m = Image.new('L', (s(b[2]) - s(b[0]), s(b[3]) - s(b[1])), 0)
    D(m).rounded_rectangle([0, 0, m.width - 1, m.height - 1], radius=s(r), fill=255); return m

BLK_V = [(0, (64, 64, 68)), (0.12, (40, 40, 43)), (0.6, (26, 26, 28)), (1, (14, 14, 15))]
BLK_H = [(0, (18, 18, 20)), (0.1, (44, 44, 48)), (0.35, (34, 34, 37)), (0.8, (40, 40, 44)), (1, (16, 16, 18))]
CHR_H = [(0, (110, 112, 116)), (0.1, (205, 207, 210)), (0.3, (240, 241, 243)), (0.55, (168, 170, 174)), (0.8, (222, 223, 226)), (1, (96, 98, 102))]
RAIL = [(0, (252, 252, 254)), (0.5, (196, 198, 202)), (1, (120, 122, 126))]
WHITE_H = [(0, (150, 150, 152)), (0.25, (236, 236, 236)), (0.55, (248, 248, 248)), (0.85, (206, 206, 208)), (1, (140, 140, 142))]

def knurl(img, x0, x1, y0, y1, base=(30, 30, 33), tooth=(70, 70, 74), step=3.2):
    hgrad(img, (x0, y0, x1, y1), [(0, (12, 12, 13)), (0.3, base), (0.7, base), (1, (10, 10, 11))])
    cx = (x0 + x1) / 2; r = (x1 - x0) / 2
    a = 0.0
    while a < math.pi:
        x = cx - r * math.cos(a)
        rect(img, (x - 0.5, y0 + 1, x + 0.6, y1 - 1), tooth)
        a += step / r

def build_static(ink):
    img = Image.new('RGBA', (CW, CH_), (0, 0, 0, 0))
    # soft shadow under the camera
    sh = Image.new('L', (CW, CH_), 0); D(sh).ellipse([s(BX0 + 20), s(BOD1 - 8), s(BX1 - 20), s(BOD1 + 20)], fill=140)
    img.paste((0, 0, 0, 255), (0, 0), sh.filter(ImageFilter.GaussianBlur(s(9))))
    # top plate: shoulders stepping down at both ends
    vgrad(img, (BX0 + 10, TOP0 + 12, BX1 - 10, TOP1), BLK_V, rmask((BX0 + 10, TOP0 + 12, BX1 - 10, TOP1), 14))
    vgrad(img, (BX0 + 40, TOP0, BX1 - 40, TOP0 + 30), BLK_V, rmask((BX0 + 40, TOP0, BX1 - 40, TOP0 + 30), 12))
    line(img, (BX0 + 46, TOP0 + 1.5), (BX1 - 46, TOP0 + 1.5), (96, 96, 102), 1)
    # prism hump with hot shoe (flash holder) on top
    x0, y0, x1, y1 = PRISM
    vgrad(img, (x0, y0 + 10, x1, TOP0 + 16), BLK_V, rmask((x0, y0 + 10, x1, TOP0 + 16), 16))
    poly(img, [(x0 + 10, y0 + 12), (x0 + 24, y0), (x1 - 24, y0), (x1 - 10, y0 + 12)], (48, 48, 52))
    vgrad(img, (x0 + 30, y0 - 12, x1 - 30, y0 + 2), [(0, (120, 122, 126)), (0.4, (70, 72, 76)), (1, (40, 40, 44))])   # shoe base
    rect(img, (x0 + 26, y0 - 14, x1 - 26, y0 - 10), (150, 152, 156)); rect(img, (x0 + 34, y0 - 10, x1 - 34, y0 - 6), (24, 24, 26))
    rect(img, (x0 + 56, y0 - 6, x1 - 56, y0), (90, 92, 96))                    # contact
    # eyepiece: rectangular bezel, pale window
    ex0, ey0, ex1, ey1 = 262, 214, 334, 266
    rrect(img, (ex0 - 6, ey0 - 14, ex1 + 6, ey1 + 6), 4, (22, 22, 24))
    rect(img, (ex0 - 2, ey0 - 10, ex1 + 2, ey0 - 4), (54, 54, 58))           # grip ribs
    rrect(img, (ex0, ey0, ex1, ey1), 3, (40, 40, 44))
    vgrad(img, (ex0 + 8, ey0 + 8, ex1 - 8, ey1 - 8), [(0, (236, 240, 244)), (1, (196, 202, 210))])
    # small round button left of the eyepiece
    ell(img, (212, 224, 240, 252), (16, 16, 18)); ell(img, (215, 227, 237, 249), (52, 52, 56)); ell(img, (221, 233, 231, 243), (26, 26, 28))
    # right: shutter-speed dial (knurled, silver centre) and release button
    knurl(img, DIAL_X - 34, DIAL_X + 34, 176, 198)
    ell(img, (DIAL_X - 34, 168, DIAL_X + 34, 184), (36, 36, 40)); ell(img, (DIAL_X - 28, 170, DIAL_X + 28, 182), (22, 22, 24))
    ell(img, (DIAL_X - 9, 172.5, DIAL_X + 9, 179.5), (200, 202, 206))
    for k in range(9):
        a = math.pi * (k + 0.5) / 9; x = DIAL_X - 26 * math.cos(a); rect(img, (x - 0.5, 179, x + 0.5, 181.5), (220, 220, 220))
    hgrad(img, (510, 186, 540, 200), BLK_H); ell(img, (510, 181, 540, 191), (54, 54, 58))   # release button
    return img

def advance_lever(img, swing):
    """flat lever behind the dial, rounded end (static here: swing 0)"""
    poly(img, [(DIAL_X - 30, 196), (DIAL_X + 74, 190), (DIAL_X + 76, 200), (DIAL_X - 30, 206)], (30, 30, 33))
    ell(img, (DIAL_X + 64, 186, DIAL_X + 86, 204), (36, 36, 40)); line(img, (DIAL_X - 26, 196.5), (DIAL_X + 70, 191), (70, 70, 76), 0.8)

def spindle(img, lift):
    """loading spindle on the left: knurled base wheel on the top plate, shaft (visible when lifted), knob with crank"""
    knurl(img, KNOB_X - 40, KNOB_X + 40, TOP0 + 2, TOP0 + 24, base=(28, 28, 31), tooth=(66, 66, 70))
    ell(img, (KNOB_X - 40, TOP0 - 6, KNOB_X + 40, TOP0 + 10), (38, 38, 42)); ell(img, (KNOB_X - 34, TOP0 - 3, KNOB_X + 34, TOP0 + 7), (20, 20, 22))
    top = TOP0 - 8 - 40 * lift                    # knob rises with the shaft
    if lift > 0.02: hgrad(img, (KNOB_X - 5, top + 10, KNOB_X + 5, TOP0 + 2), CHR_H)
    hgrad(img, (KNOB_X - 30, top, KNOB_X + 30, top + 12), BLK_H)
    ell(img, (KNOB_X - 30, top - 7, KNOB_X + 30, top + 7), (40, 40, 44)); ell(img, (KNOB_X - 24, top - 4, KNOB_X + 24, top + 4), (26, 26, 28))
    poly(img, [(KNOB_X + 10, top - 3), (KNOB_X + 44, top - 10), (KNOB_X + 46, top - 4), (KNOB_X + 12, top + 3)], (34, 34, 37))   # crank
    ell(img, (KNOB_X + 40, top - 13, KNOB_X + 52, top - 1), (44, 44, 48))

def build_body_interior():
    img = Image.new('RGBA', (CW, CH_), (0, 0, 0, 0))
    vgrad(img, (BX0, BOD0 - 4, BX1, BOD1), [(0, (44, 44, 48)), (0.08, (30, 30, 33)), (1, (16, 16, 18))], rmask((BX0, BOD0 - 4, BX1, BOD1), 10))
    vgrad(img, (BX0 + 8, BOD0 - 4, BX1 - 8, BOD0 + 4), [(0, (10, 10, 11)), (1, (30, 30, 33))])
    x0, y0, x1, y1 = OPEN
    rect(img, (x0 - 3, y0 - 3, x1 + 3, y1 + 3), (54, 54, 58)); rect(img, (x0, y0, x1, y1), (14, 14, 15))
    rect(img, (x1 - 6, y0 + 6, x1 - 2, y1 - 6), (5, 5, 6)); rect(img, (x0 + 2, y0 + 6, x0 + 6, y1 - 6), (5, 5, 6))   # light-seal grooves
    rrect(img, (x0 - 12, 340, x0 - 4, 370), 2, (6, 6, 7))                     # latch notch (left)
    # film chamber recess (squared, with a step at the bottom like the reference)
    hgrad(img, CHB, [(0, (8, 8, 9)), (0.25, (26, 26, 28)), (0.6, (18, 18, 20)), (1, (6, 6, 7))])
    rect(img, (CHB[0] + 14, CHB[3] - 20, CHB[2] - 14, CHB[3] - 4), (30, 30, 33)); ell(img, (KNOB_X - 20, CHB[3] - 22, KNOB_X + 20, CHB[3] - 8), (10, 10, 11))
    # gate: frame, metal shutter blades, 4 chrome rails
    rect(img, (GATE[0] - 16, GATE[1] - 8, GATE[2] + 16, GATE[3] + 8), (24, 24, 26))
    vgrad(img, GATE, [(0, (34, 34, 38)), (0.5, (46, 46, 52)), (1, (30, 30, 34))])
    gx0, gy0, gx1, gy1 = GATE[0] + 30, GATE[1] + 26, GATE[2] - 30, GATE[3] - 26
    rect(img, (gx0, gy0, gx1, gy1), (38, 38, 42))
    for k in range(5):                                                         # blade edges
        a = gx0 + k * 30
        line(img, (a, gy1), (a + 64, gy0), (60, 60, 66), 0.9)
    line(img, (gx0, gy0 + 40), (gx1, gy0 + 8), (58, 58, 64), 0.9); line(img, (gx0 + 20, gy1), (gx1, gy0 + 60), (56, 56, 62), 0.9)
    for yr, h in ((RAILS[0], 4), (RAILS[1], 3), (RAILS[2], 3), (RAILS[3], 4)):
        vgrad(img, (GATE[0] - 14, yr - h / 2, GATE[2] + 14, yr + h / 2), RAIL)
    # sprocket roller (black with teeth) and white take-up spool with gear base
    hgrad(img, SPR, BLK_H)
    for y in range(SPR[1] + 6, SPR[3] - 4, 10):
        rect(img, (SPR[0] - 3, y, SPR[0] + 1, y + 4), (90, 90, 96)); rect(img, (SPR[2] - 1, y, SPR[2] + 3, y + 4), (90, 90, 96))
    hgrad(img, (TAKE[0] + 18, TAKE[1] - 6, TAKE[2] - 18, TAKE[1] + 40), BLK_H)          # spool shaft above
    hgrad(img, (TAKE[0], TAKE[1] + 30, TAKE[2], TAKE[3] - 14), WHITE_H)
    ell(img, (TAKE[0] - 8, TAKE[3] - 22, TAKE[2] + 8, TAKE[3] - 2), (176, 176, 178))
    for k in range(18):
        a = math.pi * (k + 0.5) / 18; x = (TAKE[0] + TAKE[2]) / 2 - (TAKE[2] - TAKE[0] + 16) / 2 * math.cos(a)
        rect(img, (x - 0.7, TAKE[3] - 12, x + 0.7, TAKE[3] - 4), (120, 120, 122))
    ell(img, (TAKE[0], TAKE[1] + 24, TAKE[2], TAKE[1] + 36), (230, 230, 230))
    return img

def build_lip():
    img = Image.new('RGBA', (CW, CH_), (0, 0, 0, 0))
    vgrad(img, (CHB[0] - 2, CHB[1] - 10, CHB[2] + 2, CHB[1] + LIP), [(0, (36, 36, 39)), (0.75, (28, 28, 30)), (0.92, (64, 64, 68)), (1, (10, 10, 11))])
    return img

def fork(img, depth):
    cx = KNOB_X; y = CHB[1] + LIP - 6 + 12 * depth
    hgrad(img, (cx - 8, CHB[1] + LIP - 8, cx + 8, y + 2), CHR_H)
    rect(img, (cx - 8, y, cx - 4, y + 8), (190, 192, 196)); rect(img, (cx + 4, y, cx + 8, y + 8), (190, 192, 196))

EDGE_FONT = None
def film(img, x_end, shift, wrap):
    global EDGE_FONT
    if EDGE_FONT is None: EDGE_FONT = ImageFont.truetype(FC, s(6.5))
    x0 = KNOB_X + CAN_BODY * CAN_K / 2 - 2                                # out of the canister's side
    if x_end <= x0: return
    vgrad(img, (x0, FILM_T, x_end, FILM_B), [(0, (196, 110, 52)), (0.08, (168, 86, 38)), (0.2, (120, 58, 26)), (0.8, (112, 54, 24)), (0.92, (160, 82, 36)), (1, (188, 104, 48))])
    pitch = 9.6; x = x0 + 3 - (shift % pitch)
    while x + 5 < x_end:
        if x >= x0 + 2:
            for yh in (FILM_T + 3.5, FILM_B - 10.5): rrect(img, (x, yh, x + 5.6, yh + 7), 1.3, (14, 8, 4))
        x += pitch
    if wrap:
        hgrad(img, (TAKE[0] + 2, FILM_T - 2, TAKE[2] - 2, FILM_B + 2), [(0, (70, 34, 14)), (0.35, (176, 96, 46)), (0.6, (140, 72, 32)), (1, (58, 28, 12))])

def pebble(w, h, seed, base=40, amp=12):
    rng = np.random.default_rng(seed)
    im = Image.fromarray((rng.random((h, w)) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.6))
    a = np.asarray(im, np.float32); em = np.pad(a[1:, 1:] - a[:-1, :-1], ((1, 0), (1, 0)))
    v = np.clip(base + em * amp / 18.0, 0, 255).astype(np.uint8)
    return np.stack([v, v, (v.astype(int) + 2).clip(0, 255).astype(np.uint8)], -1)

def build_door_out(ink):
    """outside of the door (as seen when closed): leatherette, chrome bands, latch on the LEFT, hinge knuckles on the right"""
    dw, dh = BX1 - BX0, BOD1 - BOD0 + 2
    tex = Image.new('RGBA', (s(dw), s(dh)), (0, 0, 0, 0))
    tex.paste(Image.fromarray(pebble(s(dw), s(dh), 7), 'RGB'), (0, 0), rmask((0, 0, dw, dh), 10))
    vgrad(tex, (6, 0, dw - 6, 5), [(0, (120, 122, 126)), (1, (30, 30, 34))])
    hgrad(tex, (8, dh / 2 - 26, 22, dh / 2 + 26), BLK_H, rmask((8, dh / 2 - 26, 22, dh / 2 + 26), 4))      # latch (left)
    rect(tex, (12, dh / 2 - 4, 18, dh / 2 + 4), (90, 92, 96))
    for yk in (34, dh - 44): hgrad(tex, (dw - 8, yk, dw, yk + 12), BLK_H)                                  # hinge knuckles (right)
    mx, my, mw, mh = 36, dh / 2 - 34, 78, 68                                                               # memo holder
    hgrad(tex, (mx - 4, my - 4, mx + mw + 4, my + mh + 4), CHR_H, rmask((mx - 4, my - 4, mx + mw + 4, my + mh + 4), 3))
    rect(tex, (mx, my, mx + mw, my + mh), (14, 14, 16)); rect(tex, (mx + 4, my + 4, mx + mw - 4, my + mh - 4), ink)
    vgrad(tex, (mx + 4, my + 4, mx + mw - 4, my + 16), [(0, (255, 255, 255)), (1, ink)])
    return tex

def build_door_in():
    """inside of the door (seen while it is open past square): black, felt seal, dotted pressure plate, spring bar.
    In door coordinates u=0 is the hinge edge on the left of this texture."""
    dw, dh = BX1 - BX0, BOD1 - BOD0 + 2
    tex = Image.new('RGBA', (s(dw), s(dh)), (0, 0, 0, 0))
    vgrad(tex, (0, 0, dw, dh), [(0, (40, 40, 44)), (0.5, (28, 28, 31)), (1, (20, 20, 22))], rmask((0, 0, dw, dh), 10))
    rect(tex, (4, 4, dw - 4, 10), (14, 14, 15)); rect(tex, (4, dh - 10, dw - 4, dh - 4), (14, 14, 15))      # felt seals
    px0, py0, px1, py1 = 150, 26, 420, dh - 26                                                             # pressure plate
    vgrad(tex, (px0, py0, px1, py1), [(0, (70, 70, 74)), (1, (50, 50, 54))])
    for yy in np.arange(py0 + 5, py1 - 3, 5):
        for xx in np.arange(px0 + 5 + (2.5 if int(yy) % 2 else 0), px1 - 3, 5): rect(tex, (xx, yy, xx + 1.4, yy + 1.4), (98, 98, 104))
    sx = 80; rect(tex, (sx - 6, 22, sx + 6, dh - 22), (60, 60, 66)); rect(tex, (sx - 2, 30, sx + 2, dh - 30), (110, 112, 116))  # spring bar
    for yy in (40, dh - 46): ell(tex, (sx - 4, yy - 4, sx + 4, yy + 4), (200, 200, 204))
    return tex

def door(img, tex_out, tex_in, angle):
    """hinge on the right edge (x = BX1). angle 0 = shut, 90 = toward the viewer, 115 = open past square (as in the
    reference photo). For angle < 90 the outside faces us; for angle > 90 the inside. Drawn column by column."""
    th = math.radians(angle)
    dw = BX1 - BX0; y0 = BOD0 - 2; dh = tex_out.height / S; cy = y0 + dh / 2; f = 1000.0
    inside = angle > 90
    tex = tex_in if inside else tex_out
    shade = 0.32 + 0.68 * abs(math.cos(th)) ** 0.6
    cols = tex.width; prev = None
    order = range(cols) if inside else range(cols - 1, -1, -1)
    for c in order:
        u = (c / (cols - 1)) if inside else (cols - 1 - c) / (cols - 1)          # 0 at the hinge
        x = dw * u * math.cos(th); z = dw * u * math.sin(th)
        sc = f / (f - z * 0.6)
        X = BX1 - x * sc
        cw_ = max(1, int(s(dw * abs(math.cos(th)) * sc / cols)) + 1)
        xp = int(s(X)) - (cw_ - 1 if not inside else 0)
        if prev is not None and xp == prev: continue
        prev = xp
        col = tex.crop((c, 0, c + 1, tex.height)).resize((cw_, max(1, int(tex.height * sc))), Image.NEAREST)
        a = np.asarray(col).astype(np.float32); a[..., :3] *= shade
        img.alpha_composite(Image.fromarray(a.astype(np.uint8), 'RGBA'), (xp, int(s(cy) - col.height / 2)))

T_STAMP, D_STAMP = 4.65, 0.3          # LOADED falls onto the closed back, like a rubber stamp
def stamp_art(name, ink):
    """the LOADED plate with the film's name, drawn large so that it can be scaled"""
    k = S * 2; w, h = 196, 84; im = Image.new('RGBA', (w * k, h * k), (0, 0, 0, 0)); d = D(im)
    f = ImageFont.truetype(FB, 34 * k); fs = ImageFont.truetype(FB, 14 * k)
    d.rounded_rectangle([0, 0, w * k - 1, h * k - 1], radius=9 * k, fill=ink + (255,))
    d.rounded_rectangle([4 * k, 4 * k, (w - 4) * k - 1, (h - 4) * k - 1], radius=6 * k, fill=(16, 16, 16, 255))
    d.text((w * k / 2, 32 * k), 'LOADED', font=f, fill=ink + (255,), anchor='mm')
    d.text((w * k / 2, 63 * k), name, font=fs, fill=(225, 225, 225, 255), anchor='mm')
    return im

def stamp(img, name, ink, t):
    u = (t - T_STAMP) / D_STAMP
    if u <= 0: return
    if name not in CACHE: CACHE[name] = stamp_art(name, ink)
    art = CACHE[name]; k = S * 2; w, h = art.size
    cx = (CDX + (BX0 + BX1) / 2 * CS) * S; cy = (CDY + (BOD0 + BOD1) / 2 * CS) * S
    v = (t - T_STAMP - D_STAMP) / 0.35                                    # after the hit
    if 0 < v < 1:                                                         # a ring runs outwards
        g = 26 * ease_out(v); ov = Image.new('RGBA', img.size, (0, 0, 0, 0)); a, b = w / k / 2 + g, h / k / 2 + g
        D(ov).rounded_rectangle([cx - a * S, cy - b * S, cx + a * S, cy + b * S], radius=(9 + g) * S, outline=ink + (int(200 * (1 - v)),), width=3 * S)
        img.alpha_composite(ov)
    z = lerp(2.3, 1, ease_in(u)) if u < 1 else 1 - 0.05 * math.sin(math.pi * min(1, max(0, v) * 1.6))
    im = art.resize((int(w * z * S / k), int(h * z * S / k)), Image.LANCZOS)
    q = (t - T_STAMP - D_STAMP - 0.4) / 0.45                              # a glint runs over the plate
    if 0 < q < 1:
        gl = Image.new('L', im.size, 0); x = lerp(-60, im.width + 20, q); H = im.height
        D(gl).polygon([(x + 40, 0), (x + 76, 0), (x + 36, H), (x, H)], fill=130)
        gl = gl.filter(ImageFilter.GaussianBlur(5)); al = im.getchannel('A')
        im = Image.composite(Image.new('RGBA', im.size, (255, 255, 255, 255)), im, gl); im.putalpha(al)
    if u < 1: im.putalpha(im.getchannel('A').point(lambda c: int(c * min(1, 0.25 + 0.75 * u))))
    img.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

ST = None; CACHE = {}
def frame(t, can, name, ink):
    global ST
    if ST is None: ST = (build_static(ink), build_body_interior(), build_lip(), build_door_out(ink), build_door_in())
    top, body, lip, dout, din = ST
    T_IN, T_LIFT, T_DROP, T_TUCK, T_PUSH, T_LEAD, T_ADV, T_DOOR = 0.0, 0.45, 0.85, 1.65, 1.95, 2.25, 3.0, 3.55
    cam = Image.new('RGBA', (CW, CH_), (0, 0, 0, 0))
    cam.alpha_composite(top); cam.alpha_composite(body)
    # loading spindle: up for loading, pushed down once the canister is in
    lift = ease((t - T_LIFT) / 0.3) * (1 - ease((t - T_PUSH) / 0.25))
    # canister
    lead = ease((t - T_LEAD) / 0.75); adv = ease((t - T_ADV) / 0.5); x_film = lerp(KNOB_X + 41, TAKE[0] + 30, lead)
    cx = KNOB_X - CAN_BODY * CAN_K / 2
    if t > T_LEAD and x_film > cx + can.width * CAN_K: can = can.crop((0, 0, CAN_BODY, can.height))   # its film end is the pulled film now
    chh = can.height * CAN_K; cimg = can.resize((s(can.width * CAN_K), s(chh)), Image.LANCZOS)
    y_in = CHB[3] - 6 - chh; y_up = CHB[1] + LIP - 26
    tucked = t >= T_TUCK
    if t >= T_DROP:
        u = (t - T_DROP) / 0.8
        cy = lerp(-170, y_in, ease(u)) - math.sin(math.pi * min(1, u)) * 26 if not tucked else lerp(y_in, y_up, ease((t - T_TUCK) / 0.3))
        if tucked: cam.alpha_composite(cimg, (s(cx), s(cy))); cam.alpha_composite(lip)
        else: cam.alpha_composite(lip); fork(cam, 0); cam.alpha_composite(cimg, (s(cx), s(cy)))
    else: cam.alpha_composite(lip)
    if tucked or t < T_DROP: fork(cam, ease((t - T_PUSH) / 0.25))
    if t > T_LEAD: film(cam, x_film, adv * 4 * 9.6, lead >= 1)
    # door: open past square (115 deg) until it swings shut, accelerating, small rebound at the end
    if t < T_DOOR: ang = 115
    else:
        k = ease_in((t - T_DOOR) / 0.9); ang = 115 * (1 - k)
        if t > T_DOOR + 0.9: ang = 3 * math.sin(math.pi * min(1, (t - T_DOOR - 0.9) / 0.18))
    if ang == 115:                                    # the open door does not move: draw it once
        if 'door' not in CACHE: CACHE['door'] = Image.new('RGBA', (CW, CH_), (0, 0, 0, 0)); door(CACHE['door'], dout, din, ang)
        cam.alpha_composite(CACHE['door'])
    else: door(cam, dout, din, ang)
    spindle(cam, lift); advance_lever(cam, 0)
    out = Image.new('RGBA', (OUT_W * S, OUT_H * S), (16, 16, 16, 255))
    small = cam.resize((int(CW * CS), int(CH_ * CS)), Image.LANCZOS)
    dy = (1 - ease_out((t - T_IN) / 0.45)) * 420
    v = (t - T_STAMP - D_STAMP) / 0.2
    if 0 <= v < 1: dy += 4 * math.cos(v * math.pi / 2)                    # the hit pushes the camera down a little
    layer = Image.new('RGBA', out.size, (0, 0, 0, 0)); layer.paste(small, (s(CDX), s(CDY + dy))); out.alpha_composite(layer)
    d = D(out); ft = ImageFont.truetype(FB, s(13))
    d.text((s(14), s(8)), 'DRJS PhotoSim', font=ft, fill=(240, 192, 96))
    if T_DOOR + 0.9 <= t < T_DOOR + 1.1:
        ov = Image.new('RGBA', out.size, (0, 0, 0, 0))
        D(ov).rectangle([s(CDX + BX0 * CS + 4), s(CDY + (BOD0 + 60) * CS), s(CDX + BX0 * CS + 20), s(CDY + (BOD1 - 60) * CS)], fill=(255, 255, 255, 90)); out.alpha_composite(ov)
    stamp(out, name, ink, t)
    return out.convert('RGB').resize((OUT_W, OUT_H), Image.LANCZOS)

