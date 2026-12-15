"""Short 32 "Our Closest Full Moon Since 2018": its own shots (vertical 1080 x 1920).

Moonlit skies are drawn for the real place and time (Kolkata, 23 Dec 2026, from the real-sky kit's ephemeris and the
Yale Bright Star Catalogue), but with the sky a full Moon really gives: a blue glow and only the brightest stars
(no Milky Way: moonlight washes it out). Moon images come from the NASA 4K full-Moon photo at exact angular sizes.
Shot functions read the Short's clock from api.NOW where a move is timed to the narration.
"""
import os, sys, math, functools, numpy as np, cv2, cairocffi as cairo

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, os.path.join(ROOT, 'scripts', 'realsky'))
from longform import api
from longform.api import put, at, ramp, ease, lerp, kb
import sky as RS, roof as RF, ephem as EP

VW, VH = 1080, 1920
GOLD = (255, 214, 150)
PLACE = RS.PLACES['kolkata']
AVG_ARCMIN, DEC_ARCMIN = 31.1, 33.5          # average full Moon (384,400 km) vs 23-24 Dec 2026 (356,740 km)
HAND_CLIP = os.environ.get('S32_HAND')        # Debabrata's real hand clip, when filmed (else the drawn hand)


def setup(film): pass


# ------------------------------------------------------------------ the Moon photo
@functools.lru_cache(maxsize=8)
def moon(d):
    """The NASA 4K full-Moon photo as BGRA at diameter d px, lifted to the brightness a full Moon has at night."""
    m = RS.moon_sprite(d, 1.0, 0.0, 0.0).astype(np.float32)
    m[..., :3] = np.clip(((m[..., :3] / 255) ** .72) * 1.18, 0, 1) * 255
    return m.astype(np.uint8)


def paste(img, spr, x, y, a=1.0):
    h, w = spr.shape[:2]; X, Y = int(round(x - w / 2)), int(round(y - h / 2))
    a0, b0, a1, b1 = max(0, Y), max(0, X), min(img.shape[0], Y + h), min(img.shape[1], X + w)
    if a1 <= a0 or b1 <= b0: return img
    s = spr[a0 - Y:a1 - Y, b0 - X:b1 - X].astype(np.float32); al = s[..., 3:4] / 255 * a
    img[a0:a1, b0:b1] = (img[a0:a1, b0:b1] * (1 - al) + s[..., :3] * al).astype(np.uint8); return img


def glow(img, x, y, r, strength=1.0, col=(90, 80, 70)):
    g = np.zeros((VH // 4, VW // 4, 3), np.uint8); cv2.circle(g, (int(x / 4), int(y / 4)), max(1, int(r / 4)), col, -1, cv2.LINE_AA)
    g = cv2.GaussianBlur(g, (0, 0), max(1, r / 10)); g = cv2.resize(g, (VW, VH), interpolation=cv2.INTER_LINEAR)
    return cv2.add(img, cv2.convertScaleAbs(g, alpha=strength))


# ------------------------------------------------------------------ moonlit sky (real positions, honest brightness)
@functools.lru_cache(maxsize=1)
def catalog(): return RS.load_catalog()[0]


def moonlit(az, alt, vfov, hhmm=17.75, moon_scale=1.0, roof=True):
    """The sky over our rooftop on 23 Dec 2026 at hhmm IST: twilight/moonlight blue, stars brighter than mag 2.3 only,
    the Moon at its true position and size (x moon_scale) with a halo. Returns (BGR, moon x, y, diameter px)."""
    return _moonlit(round(az, 2), round(alt, 2), round(vfov, 2), hhmm, moon_scale, roof).copy(), *_moonpos(round(az, 2), round(alt, 2), round(vfov, 2), hhmm, moon_scale)


@functools.lru_cache(maxsize=64)
def horizon_y(az, alt, vfov):
    jd, lst = RS.when(PLACE, 2026, 12, 23, 17.5); c = RS.Cam(az, alt, vfov, VW, VH, PLACE.lat, lst)
    v = np.array([[math.sin(math.radians(az)), math.cos(math.radians(az)), 0.0]]); return float(c.project_v(v)[1][0])


@functools.lru_cache(maxsize=64)
def _moonpos(az, alt, vfov, hhmm, ms):
    jd, lst = RS.when(PLACE, 2026, 12, 23, hhmm); c = RS.Cam(az, alt, vfov, VW, VH, PLACE.lat, lst)
    b = RS.bodies(c, jd, ('moon',))['moon']; return b['x'], b['y'], b['diam_deg'] * c.px_per_deg() * ms


@functools.lru_cache(maxsize=64)
def _moonlit(az, alt, vfov, hhmm, ms, roof):
    jd, lst = RS.when(PLACE, 2026, 12, 23, hhmm); c = RS.Cam(az, alt, vfov, VW, VH, PLACE.lat, lst)
    v = c.unproject_grid(); h = np.clip(v[..., 2], -0.2, 1)              # altitude sine per pixel
    top, low = np.array([62, 34, 14], np.float32), np.array([150, 112, 86], np.float32)   # BGR: deep blue -> pale horizon
    u = np.clip(h / 0.55, 0, 1)[..., None] ** .6; img = (low * (1 - u) + top * u)
    cat = catalog(); x, y, cf = c.project_v(c.eq_to_enu(cat[:, 0], cat[:, 1]))
    img = np.clip(img, 0, 255).astype(np.uint8)
    for xi, yi, m, f in zip(x, y, cat[:, 2], cf):
        if f > 0 and m < 2.3 and 0 <= xi < VW and 0 <= yi < VH:
            b = int(np.clip(255 * 10 ** (-0.4 * (m + 0.5)) * 2.2, 40, 255)); r = 1 + (m < 1.0) + (m < 0.0)
            cv2.circle(img, (int(xi), int(yi)), r, (b, b, b), -1, cv2.LINE_AA)
    mx, my, md = _moonpos(az, alt, vfov, hhmm, ms)
    img = glow(img, mx, my, md * 4 + 60, .6, (80, 70, 60)); img = glow(img, mx, my, md * 1.4 + 8, .7, (120, 115, 110))
    paste(img, moon(max(6, int(md))), mx, my)
    if roof: img = riverbank(img, mx, md, horizon_y(az, alt, vfov))
    return img


@functools.lru_cache(maxsize=8)
def bank_layer(hy):
    """A far riverbank at dusk: an uneven treeline, a low ghat wall, a few warm lamps; the river below. BGRA."""
    BANK_Y, WATER_Y = hy - 6, hy + 30
    rng = np.random.default_rng(32); srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, VW, VH); c = cairo.Context(srf)
    c.set_source_rgba(0.016, 0.018, 0.026, 1); c.move_to(0, BANK_Y)
    x = 0.0
    while x < VW + 40:                                                   # treeline: clumps of different heights
        w = rng.uniform(40, 120); h = rng.uniform(10, 34) if rng.random() > .12 else rng.uniform(40, 56)
        c.curve_to(x + w * .2, BANK_Y - h, x + w * .8, BANK_Y - h, x + w, BANK_Y - rng.uniform(4, 14)); x += w
    c.line_to(VW, WATER_Y); c.line_to(0, WATER_Y); c.close_path(); c.fill()
    for lx in rng.uniform(40, VW - 40, 7):                               # warm lamps on the far bank
        c.set_source_rgba(1.0, .78, .45, .85); c.arc(lx, WATER_Y - 14, 2.4, 0, 2 * math.pi); c.fill()
    return np.frombuffer(srf.get_data(), np.uint8).reshape(VH, VW, 4).copy()


def riverbank(img, mx, md, hy):
    """Treeline over the river; the water darkens toward us and carries a glitter path under the Moon."""
    hy = int(round(hy)); WATER_Y = hy + 30; img = RF.over(img, bank_layer(hy))
    wat = img[WATER_Y:].astype(np.float32); g = np.linspace(.55, .22, VH - WATER_Y)[:, None, None]
    img[WATER_Y:] = (wat[::-1][:VH - WATER_Y] * 0 + img[WATER_Y - 1:WATER_Y].astype(np.float32) * g).astype(np.uint8)
    rng = np.random.default_rng(int(mx) % 997); ov = np.zeros_like(img)
    for _ in range(150):                                                 # glitter: short dashes, wider and sparser near us
        yy = WATER_Y + int((rng.random() ** 1.6) * (VH - WATER_Y - 10)) + 4; k = (yy - WATER_Y) / (VH - WATER_Y)
        xx = mx + rng.normal(0, max(6, md * .5) * (1 + 3 * k)); L = int(6 + 40 * k * rng.random())
        b = int(rng.uniform(120, 235) * (1 - .5 * k))
        cv2.line(ov, (int(xx - L), yy), (int(xx + L), yy), (b, b, int(b * .95)), 1 + int(2 * k), cv2.LINE_AA)
    for lx in np.random.default_rng(32).uniform(40, VW - 40, 7):         # lamps' reflections: broken, fading
        for j in range(5): cv2.line(ov, (int(lx - 5 + j), WATER_Y + 4 + 9 * j), (int(lx + 5 - j), WATER_Y + 4 + 9 * j), (40, 95, 130), 2, cv2.LINE_AA)
    return cv2.add(img, cv2.GaussianBlur(ov, (3, 3), 0))


# ------------------------------------------------------------------ the hand (tease at frame 0, payoff at the end)
MOON_HAND = (330, 560, 118)            # Moon centre and diameter in the hand shot; the finger is ~2x the Moon's width


@functools.lru_cache(maxsize=1)
def dusk():
    """Dusk sky behind the hand: deep blue above, lighter toward the bottom, the Moon with its halo."""
    y = np.linspace(0, 1, VH)[:, None, None]
    img = (np.array([70, 36, 16], np.float32) * (1 - y) + np.array([170, 130, 110], np.float32) * y) * np.ones((1, VW, 1), np.float32)
    img = np.clip(img, 0, 255).astype(np.uint8); x, yy, d = MOON_HAND
    img = glow(img, x, yy, d * 2.2, .7, (90, 80, 70)); img = glow(img, x, yy, d * .75, .6, (120, 115, 110))
    return paste(img, moon(d), x, yy)


@functools.lru_cache(maxsize=64)
def hand_layer(lift):
    """Silhouette of a right fist at arm's length seen from behind, "pinky up": a slim little finger raised at the
    outer edge, the three big curled fingers forming the fist beside it (so it can't be misread as another gesture).
    lift 0..1 moves the nail from below the Moon to over it. BGRA. Fallback until Debabrata's real clip replaces it."""
    s_ = cairo.ImageSurface(cairo.FORMAT_ARGB32, VW, VH); c = cairo.Context(s_)
    x, ym, d = MOON_HAND; fw = 1.75 * d                                   # little finger ~1 deg; the Moon ~0.56 deg
    tip = lerp(ym + 520, ym - .30 * fw, lift); fx = x; L = 1.7 * fw
    c.set_source_rgba(0.016, 0.015, 0.02, 1)
    def rr(x0, y0, w, h, r):
        c.move_to(x0, y0 + h); c.line_to(x0, y0 + r); c.curve_to(x0, y0 - r * .3, x0 + w, y0 - r * .3, x0 + w, y0 + r); c.line_to(x0 + w, y0 + h); c.close_path()
    ky = tip + L
    rr(fx - fw / 2, tip, fw, L + 300, fw / 2); c.fill()                    # little finger (slim, at the outer edge)
    W3 = 1.55 * fw                                                         # each curled finger is much wider than the pinky
    for k, dy in enumerate((40, 0, 25)):                                   # ring, middle, index knuckles: a rounded fist top
        rr(fx + fw / 2 - 6 + k * (W3 - 8), ky + dy, W3, 900, W3 * .5); c.fill()
    c.move_to(fx - fw / 2, ky + 120); c.line_to(VW + 300, ky + 120); c.line_to(VW + 300, VH + 400); c.line_to(fx - fw * .7, VH + 400); c.close_path(); c.fill()
    c.set_source_rgba(0.07, 0.07, 0.09, 1); c.set_line_width(3)            # creases between the curled fingers
    for k in (1, 2):
        xx = fx + fw / 2 - 6 + k * (W3 - 8); c.move_to(xx, ky + (40, 0, 25)[k] + W3 * .45); c.line_to(xx + 8, ky + 420); c.stroke()
    c.set_source_rgba(0.48, 0.53, 0.66, .55); c.set_line_width(2.5)        # moonlit rim on the finger's outer edge
    c.move_to(fx - fw / 2 + 1, ky + 60); c.line_to(fx - fw / 2 + 1, tip + fw / 2)
    c.curve_to(fx - fw / 2 + 1, tip - fw * .15, fx + fw * .2, tip - fw * .16, fx + fw * .3, tip - fw * .06); c.stroke()
    c.set_source_rgba(0.40, 0.44, 0.55, .35); c.set_line_width(2)          # the nail's edge
    nw = fw * .64; c.move_to(fx - nw / 2, tip + fw * .74); c.curve_to(fx - nw / 2, tip + fw * .02, fx + nw / 2, tip + fw * .02, fx + nw / 2, tip + fw * .74); c.stroke()
    return np.frombuffer(s_.get_data(), np.uint8).reshape(VH, VW, 4).copy()


# ---- Debabrata's real hand clip (S32_HAND = folder from prep_hand.py); the drawn hand above is the fallback
import json as _json
HC = _json.load(open(os.path.join(HAND_CLIP, 'track.json'))) if HAND_CLIP else None
REAL_MOON = (560, 640, 75)            # Moon centre and diameter with the real hand
REAL_FW = 165                         # finger width on screen: the Moon (0.557 deg) is 0.45 of a ~1.2-deg little finger


@functools.lru_cache(maxsize=110)
def real_hand(idx):
    """Frame idx of the clip as BGRA in source pixels: black background keyed out, the hand darkened and cooled so it
    reads as lit by the night sky rather than by the phone's light. Returns (bgra, nail x, nail y, finger width)."""
    im = cv2.imread(os.path.join(HAND_CLIP, f'f_{idx:04d}.jpg')); g = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    a = (np.clip((g.astype(np.float32) - 22) / 30, 0, 1) * 255).astype(np.uint8)
    a = cv2.GaussianBlur(cv2.erode(a, np.ones((7, 7), np.uint8)), (5, 5), 0)                   # pull the edge in: no dark outline
    lut = np.clip(255 * (np.arange(256) / 255) ** 1.25 * .7, 0, 255).astype(np.uint8); im = cv2.LUT(im, lut)   # darker, more contrast
    im = cv2.transform(im, np.array([[1.02, .03, 0], [0, .97, .02], [0, .02, .9]], np.float32))     # slightly cooler, still skin
    t = HC['track'][str(idx)]
    return np.dstack([im, a]), t['x'], t['tip'] + .5 * t['w'], t['w']


def pingpong(n, L):
    m = n % (2 * L - 2); return m if m < L else 2 * L - 2 - m


@functools.lru_cache(maxsize=1)
def night():
    """Night sky behind the real hand: deep blue, a little lighter low down, the Moon (to scale) with its halo."""
    y = np.linspace(0, 1, VH)[:, None, None]
    img = (np.array([34, 16, 6], np.float32) * (1 - y) + np.array([92, 58, 38], np.float32) * y) * np.ones((1, VW, 1), np.float32)
    img = np.clip(img, 0, 255).astype(np.uint8); x, yy, d = REAL_MOON
    img = glow(img, x, yy, d * 5, .9, (90, 80, 70)); img = glow(img, x, yy, d * 1.6, .7, (130, 125, 120))
    return paste(img, moon(d), x, yy)


def hand_scene(lift, t_cam, idx=None):
    if HC is None or idx is None:
        img = dusk().copy(); img = RF.over(img, hand_layer(round(lift, 3)))
    else:
        bgra, nx, ny, w = real_hand(idx); k = REAL_FW / w; mx, my, _ = REAL_MOON
        ty = my + (1 - lift) * 380                                         # lift 1: the nail centred on the Moon
        M = np.float32([[k, 0, mx - k * nx], [0, k, ty - k * ny]])
        lay = cv2.warpAffine(bgra, M, (VW, VH), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        img = RF.over(night().copy(), lay)
    k = 1 + .03 * t_cam                                                    # slow push-in keeps it moving
    M = cv2.getRotationMatrix2D((VW / 2, VH * .4), 0, k)
    return cv2.warpAffine(img, M, (VW, VH), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def hand_tease(t, d):
    """Frame 0: the little finger rises toward the Moon; the shot cuts away just before it gets there."""
    idx = HC['first'] + min(int(api.NOW * 30), HC['last'] - HC['first']) if HC else None
    return hand_scene(.7 * ease(min(1.0, (api.NOW + .25) / (d + .25))), api.NOW, idx)


# ---- Debabrata's over-the-shoulder clip (S33_SHOULDER = folder from prep_shoulder.py) on "Hold out your little
# finger": he raises his little finger toward the Moon; the cut to the close-up then finishes the move on "The nail".
SHOULDER = os.environ.get('S33_SHOULDER')
SHT = _json.load(open(os.path.join(SHOULDER, 'track.json'))) if SHOULDER else None
PAYOFF_FROM = 'W5:The-0.1' if SHOULDER else 'L5-0.1'
SH_MOON = (660, 478, 16)              # Moon centre in the background's frame (frame 236) and its true-size diameter
# Phone main camera, 4K vertical: ~67 deg across the 1920-px height = ~29 px per degree, so the 0.557-deg Moon is ~16-18 px.
# Parallax: the camera is behind and left of his eye, so the Moon his nail covers appears just above-left of the tip.


def shoulder(t, d):
    """Over his shoulder: the little finger rises toward the true-size Moon, which stays fixed to the sky."""
    n = SHT['last'] - SHT['first']; idx = SHT['first'] + min(int(round(t * 30)), n)
    im = cv2.imread(os.path.join(SHOULDER, f'f_{idx:04d}.jpg'))
    lut = np.clip(255 * (np.arange(256) / 255) ** 1.1 * .88, 0, 255).astype(np.uint8); im = cv2.LUT(im, lut)
    im = cv2.transform(im, np.array([[1.03, .02, 0], [0, .98, .01], [0, .02, .92]], np.float32))
    bx, by = SHT['bg'][str(idx)]; x, y, dm = SH_MOON; x, y = x + bx, y + by
    sky = im.copy(); sky = glow(sky, x, y, dm * 6, .7, (90, 80, 70)); sky = glow(sky, x, y, dm * 1.6, .45, (150, 145, 140))
    m = moon(dm).copy(); m[..., :3] = np.clip(175 + .35 * m[..., :3].astype(np.float32), 0, 255).astype(np.uint8)
    sky = paste(sky, m, x, y)                                              # a phone sees the full Moon nearly white
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)                                   # keep the hand in front of the Moon
    front = cv2.GaussianBlur((g > 60).astype(np.float32), (5, 5), 0)[..., None]
    return (im * front + sky * (1 - front)).astype(np.uint8)


def hand_payoff(t, d):
    """The end: the same shot finishes, the nail covers the Moon on "covers", holds, then the arm lowers back to the
    frame-0 pose in the last half second so the replay is seamless."""
    tc = at('W5:covers') - at(PAYOFF_FROM); u = ease(ramp(t, d - .55, d - 1 / 30))
    f0 = .7 * ease(.25 / (at('W0:since-0.2') + .25))                       # hand_tease's lift at frame 0
    lift = lerp(.7 + .3 * ease(min(1.0, t / max(.3, tc))), f0, u)
    idx = HC['first'] + pingpong(int(round((d - t) * 30)), HC['last'] - HC['first'] + 1) if HC else None   # ends on frame 0's frame
    return hand_scene(lift, lerp(1.2 + t * .3, 0.0, u), idx)


# ------------------------------------------------------------------ the shots between
def moon_push(t, d):
    """The full Moon (NASA photo) filling the frame, pushing in."""
    img = np.zeros((VH, VW, 3), np.uint8); img[:] = (24, 14, 8); z = lerp(1.0, 1.08, ease(min(1, t / max(d, .1))))
    img = glow(img, VW / 2, VH * .42, 760 * z, .55, (80, 70, 60))
    return paste(img, moon(int(760 * z)), VW / 2, VH * .42)


def rising(t, d):
    """23 Dec at dusk: the Moon rising in the east behind a palm, true size (a gentle push-in)."""
    vf = lerp(32, 27, ease(min(1, t / max(d, .1))))
    img, mx, my, _ = moonlit(64.5, 9.0, vf, 17.0)
    return img


def side_by_side(t, d):
    """The same NASA Moon photo at the two exact sizes: an average full Moon vs 23-24 Dec 2026, then overlaid."""
    img = np.zeros((VH, VW, 3), np.uint8); img[:] = (26, 15, 9)
    k = 440 / DEC_ARCMIN; da, dd = int(AVG_ARCMIN * k), int(DEC_ARCMIN * k)
    u = ease(ramp(t, d * .55, d * .85))                                 # slide together: the difference is a thin ring
    xa, xd = lerp(VW * .27, VW * .5, u), lerp(VW * .73, VW * .5, u); y = 760
    img = glow(img, xd, y, dd * 1.1, .45, (80, 70, 60))
    paste(img, moon(dd), xd, y)
    if u < 1:
        paste(img, moon(da), xa, y, 1 - .55 * u)
    if u > .02:
        ov = img.copy(); cv2.circle(ov, (int(xa), y), da // 2, (90, 196, 255), 4, cv2.LINE_AA); img = cv2.addWeighted(ov, u, img, 1 - u, 0)
    o = 1 - ramp(t, d * .5, d * .6)
    put(img, 'AVERAGE', xa, y + dd / 2 + 40, align='c', op=o, size=34, weight=500, track=.18)
    put(img, 'FULL MOON', xa, y + dd / 2 + 86, align='c', op=o, size=34, weight=500, track=.18)
    put(img, 'THIS WEEK', xd, y + dd / 2 + 40, align='c', op=o, size=34, weight=500, track=.18, color=GOLD)
    put(img, '23–24 DEC', xd, y + dd / 2 + 86, align='c', op=o, size=34, weight=500, track=.18, color=GOLD)
    return img


def years(t, d):
    """The Moon dims behind a year ticker: 2026 -> 2027 -> 2028 (the next closer full Moon: 10 Feb 2028)."""
    img = darken_moon(.45)
    n = 2026 + min(2, int(ramp(t, .5, d * .7) * 2.999))
    put(img, str(n), VW / 2, 540, align='c', name='bebas', size=300, weight=None, color=GOLD if n == 2028 else (255, 255, 255))
    put(img, 'NEXT ONE THIS CLOSE: FEB 2028', VW / 2, 900, align='c', op=ramp(t, d * .7, d * .8), size=40, weight=500, track=.12)
    return img


@functools.lru_cache(maxsize=1)
def _dark_moon():
    img = np.zeros((VH, VW, 3), np.uint8); img[:] = (24, 14, 8); return paste(img, moon(900), VW / 2, VH * .42)


def darken_moon(k): return (_dark_moon().astype(np.float32) * k).astype(np.uint8)


def illusion(t, d):
    """The Moon low over the rooftop (5:30 pm) and high up (9:30 pm), both true size in one wide view; magnified side
    by side, the two discs match exactly."""
    img, mx, my, md = moonlit(68.0, 37.0, 96.0, 17.1)
    _, hx, hy, hd = moonlit(68.0, 37.0, 96.0, 21.5)
    a = ramp(t, .3, .8)
    if a > 0:
        img = glow(img, hx, hy, hd * 4 + 60, .6 * a, (80, 70, 60)); paste(img, moon(max(6, int(hd))), hx, hy, a)
    R = 150; cy = 900
    for (x, y, dd, cx, aa) in ((mx, my, md, VW * .28, ramp(t, 1.0, 1.4)), (hx, hy, hd, VW * .72, ramp(t, 1.4, 1.8))):
        if aa <= 0: continue
        ov = img.copy(); cv2.circle(ov, (int(cx), cy), R + 8, (18, 12, 8), -1, cv2.LINE_AA); img = cv2.addWeighted(ov, .85 * aa, img, 1 - .85 * aa, 0)
        paste(img, moon(int(dd * 9)), cx, cy, aa)
        ov = img.copy(); cv2.circle(ov, (int(cx), cy), R + 8, (200, 200, 210), 3, cv2.LINE_AA)
        cv2.line(ov, (int(x), int(y)), (int(cx + (x - cx) * (R + 8) / max(1, math.hypot(x - cx, y - cy))), int(cy + (y - cy) * (R + 8) / max(1, math.hypot(x - cx, y - cy)))), (200, 200, 210), 2, cv2.LINE_AA)
        img = cv2.addWeighted(ov, aa, img, 1 - aa, 0)
    s_ = ramp(t, 2.0, 2.4)
    if s_ > 0:
        for (dd, cx) in ((md, VW * .28), (hd, VW * .72)):
            w = dd * 9 / 2; ov = img.copy()
            cv2.line(ov, (int(cx - w), cy + R + 40), (int(cx + w), cy + R + 40), (90, 196, 255), 6, cv2.LINE_AA); img = cv2.addWeighted(ov, s_, img, 1 - s_, 0)
        put(img, 'SAME SIZE', VW / 2, 1110, align='c', op=s_, name='bebas', size=110, weight=None, color=GOLD)
    put(img, '5:05 PM', VW * .28, cy - R - 70, align='c', op=ramp(t, 1.0, 1.4), size=30, weight=500, track=.14)
    put(img, '9:30 PM', VW * .72, cy - R - 70, align='c', op=ramp(t, 1.4, 1.8), size=30, weight=500, track=.14)
    return img


# ------------------------------------------------------------------ overlays after the grade
def distance_counter(img, t):
    """From frame 0: the Earth-Moon distance counting down to this week's 356,740 km."""
    if t >= at('L1-0.1'): return img
    u = ease(ramp(t, .15, 2.4)); km = int(round(lerp(384400, 356740, u) / 10) * 10)
    put(img, f'{km:,} KM', VW / 2, 190, align='c', name='bebas', size=120, weight=None, color=GOLD)
    put(img, 'CLOSEST FULL MOON SINCE 2018' if u > .98 else 'EARTH–MOON DISTANCE', VW / 2, 330, align='c', size=34, weight=500, track=.16)
    return img
