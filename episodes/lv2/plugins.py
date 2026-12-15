"""Long video 2 (time dilation): shot functions and sound plug-ins only this story needs.
Shot functions: fn(t, d, **args) -> BGR uint8 frame (t = seconds into the shot, d = its length).
Renders that need heavy compute (black hole, neutron star) are made by scripts/relativity and read as media files."""
import os, sys, math, functools, numpy as np, cv2
from longform import api as A
from longform.api import W, H, put, ramp, ease, lerp, still, kb, clip
from longform import kinetic as K

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'relativity'))
import truescale as TS, footstep as FS, starfield as SF, nsmap as NM

AMBER = (255, 196, 92); PEACH = (255, 214, 150); ICE = (150, 214, 255); WHITE = (255, 255, 255); GREY = (215, 215, 222)
Y = 365.25 * 86400
RENDERS = os.environ.get('LV2_RENDERS', '/tmp/lv2r')


def _r(name): return os.path.join(RENDERS, name)
def eo(x): return 1 - (1 - min(max(x, 0.0), 1.0)) ** 3


@functools.lru_cache(4)
def stars(seed=7, dim=1.0):
    return (TS.stars_bg(seed).astype(np.float32) * dim).astype(np.uint8)


def dark_stars(t, d, dim=0.8, seed=7):
    return A.kb(stars(seed, dim), t, max(d, 3.0), 1.0, 1.0 + 0.012 * max(d, 3.0), (.5, .5), (.47, .52))


def black(t, d):
    return np.zeros((H, W, 3), np.uint8)


def _zoom(t, d, rate=0.014):
    """Scale of a slow push-in for a held card: about 1.4% a second, never more than 4.5% in all."""
    D = max(d, 3.0); return 1.0 + min(rate * D, .045) * min(max(t / D, 0.0), 1.0)


def _zimg(img, z):
    return cv2.warpAffine(img, np.float32([[z, 0, (1 - z) * W / 2], [0, z, (1 - z) * H / 2]]), (W, H), flags=cv2.INTER_LINEAR)


def _zp(x, y, z):
    """Where a point of the card lands after the push-in. Text is drawn after the push at these points, so it moves
    with the picture but stays sharp, and the contrast check measures it where it really is."""
    return W / 2 + (x - W / 2) * z, H / 2 + (y - H / 2) * z


def _alpha_paste(img, rgba, x, y, op=1.0):
    """Paste an RGBA (BGR+A) sprite with its top-left at (x, y)."""
    h, w = rgba.shape[:2]; x, y = int(x), int(y)
    a0, b0, a1, b1 = max(0, y), max(0, x), min(H, y + h), min(W, x + w)
    if a1 <= a0 or b1 <= b0: return img
    s = rgba[a0 - y:a1 - y, b0 - x:b1 - x].astype(np.float32); al = s[..., 3:4] / 255 * op
    img[a0:a1, b0:b1] = (img[a0:a1, b0:b1].astype(np.float32) * (1 - al) + s[..., :3] * al).astype(np.uint8)
    return img


def _glow(img, k=0.6, sig=18):
    sm = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    sm = cv2.GaussianBlur(sm, (0, 0), sig / 4)
    return cv2.add(img, (cv2.resize(sm, (W, H)).astype(np.float32) * k).astype(np.uint8))


def _dial(img, cx, cy, r, ang, col, op=1.0, label=None, sub=None, lab_col=None):
    ov = img.copy()
    cv2.circle(ov, (int(cx), int(cy)), int(r), (22, 18, 16), -1, cv2.LINE_AA)
    cv2.circle(ov, (int(cx), int(cy)), int(r), col[::-1], 4, cv2.LINE_AA)
    for k in range(12):
        q = 2 * np.pi * k / 12
        cv2.line(ov, (int(cx + .8 * r * np.cos(q)), int(cy + .8 * r * np.sin(q))), (int(cx + .93 * r * np.cos(q)), int(cy + .93 * r * np.sin(q))), (205, 200, 200), 3, cv2.LINE_AA)
    q = ang - np.pi / 2
    cv2.line(ov, (int(cx), int(cy)), (int(cx + .78 * r * np.cos(q)), int(cy + .78 * r * np.sin(q))), col[::-1], 6, cv2.LINE_AA)
    cv2.circle(ov, (int(cx), int(cy)), 8, col[::-1], -1, cv2.LINE_AA)
    img[:] = cv2.addWeighted(ov, op, img, 1 - op, 0)
    if label: put(img, label, cx, cy + r + 24, align='c', op=op, size=30, weight=600, track=0.16, color=lab_col or col)
    if sub: put(img, sub, cx, cy + r + 66, align='c', op=op * .9, size=24, weight=500, track=0.08, color=GREY)
    return img


# ------------------------------------------------------------------ cold open
def footstep(t, d):
    return FS.frame(t)


def rule_card(t, d, t2=2.0, t3=3.4):
    img = stars(7, .55).copy()
    yy, xx = np.mgrid[:H, :W]
    halo = np.exp(-((xx - W / 2) ** 2 + (yy - 470) ** 2) / (2 * 380 ** 2)).astype(np.float32)
    img = np.clip(img + (halo * 40 * ramp(t, 0, 1))[..., None] * np.array([1.0, .8, .5], np.float32), 0, 255).astype(np.uint8)
    img = K.draw_line(img, 'THE ONE RULE', t, name='oswald', size=46, y=300, weight=500, track=0.4, glow=0.3, accent=('RULE',))
    img = K.draw_line(img, "YOU CAN'T BE HURT", t - t2 + 0.3, size=150, y=380, glow=0.6)
    img = K.draw_line(img, 'EVERYTHING ELSE: REAL PHYSICS', t - t3 + 0.2, name='oswald', size=56, y=590, weight=500, track=0.1, glow=0.3, accent=('REAL', 'PHYSICS'))
    return img


@functools.lru_cache(1)
def _trip_thumbs():
    def load(p, crop=None):
        im = A.still(p, 2400)
        if crop: h, w = im.shape[:2]; x0, y0, x1, y1 = crop; im = im[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
        return im
    out = []
    out.append(load('nasa-iss068e068975.jpg'))
    out.append(load('sdo-sun-aia304-4096.jpg', (.08, .08, .92, .92)))
    wd = TS.white_dwarf(150); bg = np.zeros((600, 600, 3), np.uint8); out.append(_alpha_paste(bg, wd, 0, 0))
    out.append(_ns('ns_full', 1.0))
    cap = cv2.VideoCapture(_r('bhA.mp4')); ok, fr = cap.read(); out.append(fr if ok else np.zeros((540, 960, 3), np.uint8))
    st = FS.frame(3.5); out.append(st)
    return out


def trip_tiles(t, d, every=0.95, hi=None):
    """Six trips as tiles, each smaller than the last (each trip is shorter). A slow push-in keeps a held card alive."""
    img = stars(7, .5).copy(); z = _zoom(t, d); labels = []
    names = [('1 YEAR', 'SPACE STATION'), ('1 MONTH', 'THE SUN'), ('1 WEEK', 'SIRIUS B'), ('1 DAY', 'NEUTRON STAR'), ('1 NIGHT', 'BLACK HOLE'), ('1 STEP', 'FASTEST PARTICLE')]
    sizes = [300, 268, 238, 212, 190, 170]; gap = 22; tot = sum(sizes) + gap * 5; x = (W - tot) / 2
    thumbs = _trip_thumbs()
    for i, s in enumerate(sizes):
        u = eo(ramp(t, i * every, i * every + .45)) if every > 0 else eo(ramp(t, 0, .35))
        if hi is not None and i != hi: u *= .55
        if u <= 0: x += s + gap; continue
        th = thumbs[i]; h, w = th.shape[:2]; c = min(h, w)
        sq = cv2.resize(th[(h - c) // 2:(h + c) // 2, (w - c) // 2:(w + c) // 2], (s, s), interpolation=cv2.INTER_AREA)
        yt = int(520 - s / 2 + (1 - u) * 60)
        a0, a1 = max(0, yt), min(H, yt + s)
        img[a0:a1, int(x):int(x) + s] = cv2.addWeighted(img[a0:a1, int(x):int(x) + s], 1 - u, sq[a0 - yt:a1 - yt], u, 0)
        cv2.rectangle(img, (int(x), yt), (int(x) + s, yt + s), (150, 196, 255) if i == (hi if hi is not None else min(5, int(t / every))) else (90, 90, 96), 4 if i == hi else 2, cv2.LINE_AA)
        labels.append((names[i], x + s / 2, u))
        x += s + gap
    img = _zimg(img, z)
    for (n0, n1), cx, u in labels:
        px, py = _zp(cx, 520 + 300 / 2 + 22, z); put(img, n0, px, py, align='c', op=u, name='bebas', size=46, weight=None, color=PEACH)
        px, py = _zp(cx, 520 + 300 / 2 + 70, z); put(img, n1, px, py, align='c', op=u * .85, size=20, weight=500, track=0.12, color=GREY)
    return img


@functools.lru_cache(16)
def _fit(txt, width, sz=58, name='bebas'):
    """Largest size (<= sz) at which the text fits the width."""
    while sz > 30 and A.sprite(txt, name=name, size=sz, weight=None)[0].shape[1] > width: sz -= 2
    return sz


def predict(t, d, tq=0.0, tm=None, tw=None, tdy=None, ts=None, tp=None):
    """Earth far away; the question builds, then answer cards A-D pop as each option is spoken. Slow push-in."""
    z = _zoom(t, d); img = stars(5, .7).copy()
    e = TS.disc('earth'); TS.paste_disc(img, e, W * .5, 250, 60)
    img = _zimg(img, z)
    img = K.draw_line(img, 'HOW SHORT A TRIP COSTS EVERYONE YOU KNOW?', t - tq, size=82, y=int(_zp(0, 360, z)[1]), glow=0.4, accent=('EVERYONE',))
    cards = [('A', 'A MONTH', tm), ('B', 'A WEEK', tw), ('C', 'A DAY', tdy), ('D', "ONE NIGHT'S SLEEP", ts)]
    ws, ch, gap = [340, 340, 340, 560], 150, 28; x0 = (W - (sum(ws) + 3 * gap)) / 2      # the long answer gets the wide card
    for i, (k, txt, t0) in enumerate(cards):
        if t0 is None: continue
        u = eo(ramp(t, t0, t0 + .3))
        if u <= 0: continue
        cw = ws[i]; x = x0 + sum(ws[:i]) + i * gap; y = 560 + (1 - u) * 40
        (xa, ya), (xb, yb) = _zp(x, y, z), _zp(x + cw, y + ch, z)
        ov = img.copy(); cv2.rectangle(ov, (int(xa), int(ya)), (int(xb), int(yb)), (40, 30, 24), -1); img = cv2.addWeighted(ov, .7 * u, img, 1 - .7 * u, 0)
        cv2.rectangle(img, (int(xa), int(ya)), (int(xb), int(yb)), (92, 196, 255) if i == 3 else (200, 200, 205), 2, cv2.LINE_AA)
        put(img, k, *_zp(x + 36, y + 30, z), op=u, name='bebas', size=80, weight=None, color=AMBER)
        sz = _fit(txt, cw - 110)
        put(img, txt, *_zp(x + 100, y + 75 - sz * .45, z), op=u, name='bebas', size=sz, weight=None, color=WHITE)
    if tp is not None:
        img = K.draw_line(img, 'PICK ONE IN THE COMMENTS', t - tp, name='oswald', size=44, y=int(_zp(0, 800, z)[1]), weight=500, track=0.16, glow=0.2, accent=('COMMENTS',))
    return img


def big_questions(t, d, q1=None, t1=0.0, q2=None, t2=0.0, head=None):
    """One or two big centred questions, each appearing as it is spoken (the last word in amber)."""
    qs = [(q, t0, (q.split()[-1].rstrip('?'),)) for q, t0 in ((q1, t1), (q2, t2)) if q]
    img = stars(7, .55).copy(); n = len(qs)
    if head: put(img, head, W / 2, 250 if n > 1 else 340, align='c', op=ramp(t, .1, .5), size=34, weight=600, track=0.3, color=AMBER)
    for i, (txt, t0, acc) in enumerate(qs):
        y = (360 + 230 * i) if n > 1 else 440
        img = K.draw_line(img, txt, t - t0, size=120 if len(txt) < 26 else 96, y=y, glow=0.5, accent=tuple(acc))
    return img


def title_card(t, d):
    img = stars(9, .6).copy()
    return K.title_card(img, 'ONE SECOND HERE', '= 10,000 YEARS ON EARTH', t, accent=('10,000',))


# ------------------------------------------------------------------ chapter 1
def head_feet(t, d, th=3.0):
    img = A.clip('rooftop-gathering_pexels-32284758.mp4', t, start=1.0, zoom=1.25, zoom1=1.36, cx=.42, cy=.56)
    img = (img.astype(np.float32) * .62).astype(np.uint8)
    u = ramp(t, th, th + .5)
    if u > 0:
        sp = 2 * np.pi / 6.0
        _dial(img, W - 330, 300, 78, sp * t * 1.0006 + .5, PEACH, u, 'HEAD', 'TICKS FASTER')
        _dial(img, W - 330, 640, 78, sp * t, ICE, u, 'FEET', 'TICKS SLOWER')
        put(img, 'DIFFERENCE GREATLY EXAGGERATED', W - 330, 860, align='c', op=u * .75, size=20, weight=500, track=0.1, color=GREY)
    return img


def _clock_box(img, x, y, val, col, op=1.0, label=None):
    ov = img.copy(); cv2.rectangle(ov, (int(x - 150), int(y - 60)), (int(x + 150), int(y + 60)), (18, 18, 22), -1)
    cv2.rectangle(ov, (int(x - 150), int(y - 60)), (int(x + 150), int(y + 60)), col[::-1], 3, cv2.LINE_AA)
    img[:] = cv2.addWeighted(ov, op, img, 1 - op, 0)
    put(img, val, x, y - 36, align='c', op=op, name='bebas', size=64, weight=None, color=col)
    if label: put(img, label, x, y + 72, align='c', op=op, size=24, weight=500, track=0.14, color=GREY)
    return img


def atomic_clocks(t, d, tg=7.0, ts=9.5):
    """NIST 2010: one clock lifted 33 cm runs faster; then gravity bends a grid and slows a clock; speed slows one too."""
    img = np.zeros((H, W, 3), np.uint8); img[:] = (24, 20, 18)
    u1 = 1 - ramp(t, tg - .3, tg + .2)
    if u1 > 0:
        lift = eo(ramp(t, 1.2, 2.6)) * 160
        cv2.line(img, (300, 800), (W - 300, 800), (120, 120, 130), 4, cv2.LINE_AA)
        base = 12.0 + t
        _clock_box(img, 700, 720, f'{base:09.6f}', ICE, u1, 'ON THE BENCH')
        _clock_box(img, 1220, 720 - lift, f'{base * (1 + 4e-17 * (lift > 1)):09.6f}', PEACH, u1, '33 CM HIGHER')
        if lift > 10:
            cv2.arrowedLine(img, (1420, 720), (1420, int(720 - lift)), (150, 196, 255), 3, cv2.LINE_AA, tipLength=0.2)
            put(img, '33 CM', 1440, 690 - lift / 2, op=u1, name='bebas', size=50, weight=None, color=AMBER)
        put(img, 'NIST · 2010', 300, 120, op=u1, size=30, weight=600, track=0.2, color=AMBER)
        put(img, 'THE HIGHER CLOCK RUNS FASTER', 300, 170, op=u1 * ramp(t, 3, 3.5), name='bebas', size=70, weight=None, color=WHITE)
        put(img, 'BY ABOUT 4 PARTS IN 100 MILLION BILLION', 300, 250, op=u1 * ramp(t, 3.5, 4), size=26, weight=500, track=0.08, color=GREY)
    u2 = ramp(t, tg - .2, tg + .3) * (1 - ramp(t, ts - .3, ts))
    if u2 > 0:
        ov = np.zeros_like(img)
        for k in range(-14, 15):
            pts = []
            for j in range(-20, 21):
                x = j * 50; z = k * 50; r = math.hypot(x, z) / 260
                yv = -220 * math.exp(-r * r) ; pts.append((W / 2 + x * 1.3, 640 + z * .35 + yv + z * 0))
            cv2.polylines(ov, [np.int32(pts)], False, (180, 150, 110), 1, cv2.LINE_AA)
            pts = []
            for j in range(-20, 21):
                x = k * 50; z = j * 50; r = math.hypot(x, z) / 260
                yv = -220 * math.exp(-r * r); pts.append((W / 2 + x * 1.3, 640 + z * .35 + yv))
            cv2.polylines(ov, [np.int32(pts)], False, (180, 150, 110), 1, cv2.LINE_AA)
        cv2.circle(ov, (W // 2, 860), 60, (120, 170, 230), -1, cv2.LINE_AA)
        img = cv2.addWeighted(img, 1, ov, u2, 0)
        k = ease(ramp(t, tg + .3, ts - .6)); slow = 1 - .6 * k
        _dial(img, W / 2 - 520, 380 + 250 * k, 70, 2 * np.pi * (t - tg) * slow, PEACH, u2, 'NEAR A MASS', 'TICKS SLOWER')
        _dial(img, W / 2 + 520, 380, 70, 2 * np.pi * (t - tg), ICE, u2, 'FAR AWAY')
        put(img, 'GRAVITY SLOWS TIME', W / 2, 120, align='c', op=u2, name='bebas', size=86, weight=None, color=WHITE)
    u3 = ramp(t, ts - .1, ts + .3)
    if u3 > 0:
        img = (img.astype(np.float32) * (1 - .8 * u3)).astype(np.uint8)
        x = W * (.15 + .7 * ((t - ts) / max(1.0, d - ts)))
        for j in range(12): cv2.line(img, (int(x - 40 - j * 30), 540), (int(x - 60 - j * 30), 540), (90, 150, 230), 6 - j // 3, cv2.LINE_AA)
        _dial(img, x, 540, 70, 2 * np.pi * (t - ts) * .5, PEACH, u3)
        put(img, 'SO DOES SPEED', W / 2, 200, align='c', op=u3, name='bebas', size=96, weight=None, color=WHITE)
        put(img, 'ILLUSTRATION · EFFECT EXAGGERATED', W / 2, 860, align='c', op=u3 * .7, size=22, weight=500, track=0.1, color=GREY)
    return img


def phone(t, d, name='phone-maps.mp4'):
    """Debabrata's own phone with the map open (filmed for this video; account picture blurred, cut before it zooms to a town)."""
    return A.clip(name, t, start=0.0, speed=min(1.0, 1.9 / max(d, .1)))   # 2 s of footage, never frozen at the end


def gps(t, d, tn=6.0):
    img = TS.gps(t + 2.5)
    u = ramp(t, tn, tn + .4)
    if u > 0:
        put(img, '+38 MICROSECONDS', W - 120, 760, align='r', op=u, name='bebas', size=86, weight=None, color=AMBER)
        put(img, 'PER DAY, FAST', W - 120, 850, align='r', op=u, size=30, weight=500, track=0.16, color=WHITE)
    return img


@functools.lru_cache(1)
def _map():
    """A generic street map (no real place): pale land, white streets, a river."""
    rng = np.random.default_rng(4); img = np.zeros((H, W, 3), np.uint8); img[:] = (218, 228, 232)
    for k in range(70):
        y = rng.integers(0, H); cv2.line(img, (0, int(y)), (W, int(y + rng.integers(-80, 80))), (255, 255, 255), int(rng.integers(3, 8)), cv2.LINE_AA)
    for k in range(110):
        x = rng.integers(0, W); cv2.line(img, (int(x), 0), (int(x + rng.integers(-60, 60)), H), (255, 255, 255), int(rng.integers(3, 8)), cv2.LINE_AA)
    for k in range(6):
        x = rng.integers(0, W); cv2.line(img, (int(x), 0), (int(x + rng.integers(-300, 300)), H), (180, 210, 245), 14, cv2.LINE_AA)
    pts = [(x, 700 + 120 * math.sin(x / 300)) for x in range(-20, W + 40, 20)]
    cv2.polylines(img, [np.int32(pts)], False, (230, 200, 160), 46, cv2.LINE_AA)
    for k in range(18):
        x, y = rng.integers(0, W), rng.integers(0, H); cv2.rectangle(img, (int(x), int(y)), (int(x + rng.integers(60, 200)), int(y + rng.integers(60, 160))), (196, 222, 200), -1)
    return img


def map_drift(t, d, km=11.0, span=30.0):
    img = _map().copy(); ppk = W / span
    u = ease(ramp(t, .6, d - .6)); x0, y0 = W * .3, H * .45; ang = -0.35
    x = x0 + math.cos(ang) * km * ppk * u; y = y0 + math.sin(ang) * km * ppk * u
    for j in range(0, int(km * ppk * u), 18):
        cv2.circle(img, (int(x0 + math.cos(ang) * j), int(y0 + math.sin(ang) * j)), 3, (200, 120, 60), -1, cv2.LINE_AA)
    cv2.circle(img, (int(x0), int(y0)), 12, (60, 160, 60), -1, cv2.LINE_AA)
    put(img, 'WHERE YOU ARE', x0, y0 + 30, align='c', size=24, weight=600, track=0.08, color=WHITE)
    ov = img.copy(); cv2.circle(ov, (int(x), int(y)), 38, (255, 160, 60), -1, cv2.LINE_AA); img = cv2.addWeighted(ov, .3, img, .7, 0)
    cv2.circle(img, (int(x), int(y)), 15, (255, 120, 30), -1, cv2.LINE_AA); cv2.circle(img, (int(x), int(y)), 15, (255, 255, 255), 3, cv2.LINE_AA)
    ov = img.copy(); cv2.rectangle(ov, (60, 60), (760, 250), (30, 24, 20), -1); img = cv2.addWeighted(ov, .75, img, .25, 0)
    put(img, '1 DAY UNCORRECTED', 100, 80, size=28, weight=600, track=0.14, color=PEACH)
    put(img, f'DOT DRIFTS {km * u:4.1f} KM', 100, 130, name='bebas', size=86, weight=None, color=WHITE)
    bx = 90; ov = img.copy(); cv2.rectangle(ov, (bx - 30, H - 120), (bx + 30 + int(5 * ppk), H - 30), (30, 24, 20), -1); img = cv2.addWeighted(ov, .8, img, .2, 0)
    cv2.line(img, (bx, H - 95), (bx + int(5 * ppk), H - 95), (255, 255, 255), 4); put(img, '5 KM', bx + 2.5 * ppk, H - 82, align='c', size=24, weight=600, color=WHITE)
    return img


def nts2(t, d):
    """The real NTS-2 satellite (US Navy photo, 1977) beside its name; the photo is portrait, so it sits left on a dark fill."""
    im = A.still('usnavy-nts2-satellite-1977.jpg', 2700)
    img = np.zeros((H, W, 3), np.uint8); img[:] = (20, 16, 14)
    s = 1.0 + .05 * ease(t / max(d, .1)); h = int(H * .9 * s); w = int(im.shape[1] * h / im.shape[0])
    ph = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA); x0, y0 = int(W * .32 - w / 2), int(H / 2 - h / 2)
    a0, a1 = max(0, y0), min(H, y0 + h); img[a0:a1, x0:x0 + w] = ph[a0 - y0:a1 - y0]
    u = ramp(t, .3, .8)
    put(img, '1977', W * .58, 330, op=u, name='bebas', size=150, weight=None, color=AMBER)
    put(img, 'NTS-2: THE FIRST GPS TEST SATELLITE', W * .58, 500, op=u, size=34, weight=600, track=0.08, color=WHITE)
    put(img, 'CARRYING A CAESIUM ATOMIC CLOCK', W * .58, 556, op=ramp(t, .8, 1.3), size=30, weight=500, track=0.08, color=GREY)
    return img


def drift_graph(t, d, tm=5.0):
    """NTS-2 (1977): the clock's drift follows Einstein's prediction day by day (about 38 microseconds a day)."""
    img = np.zeros((H, W, 3), np.uint8); img[:] = (22, 18, 16)
    x0, y0, x1, y1 = 300, 860, 1700, 300
    cv2.line(img, (x0, y0), (x1, y0), (200, 200, 205), 2, cv2.LINE_AA); cv2.line(img, (x0, y0), (x0, y1), (200, 200, 205), 2, cv2.LINE_AA)
    for dd in range(0, 21, 5):
        x = x0 + (x1 - x0) * dd / 20; put(img, str(dd), x, y0 + 16, align='c', size=24, weight=500, color=GREY)
    put(img, 'DAYS WITH THE CORRECTION OFF', (x0 + x1) / 2, y0 + 56, align='c', size=24, weight=500, track=0.12, color=GREY)
    for v in range(0, 801, 200):
        y = y0 - (y0 - y1) * v / 800; put(img, f'{v}', x0 - 20, y - 14, align='r', size=22, weight=500, color=GREY)
    put(img, 'CLOCK AHEAD (MICROSECONDS)', x0 + 20, y1 - 30, size=26, weight=600, track=0.1, color=WHITE)
    u = ramp(t, .8, d - 1.0); dn = 20 * u
    pts = [(x0 + (x1 - x0) * k / 20, y0 - (y0 - y1) * 38.2 * k / 800) for k in np.linspace(0, 20, 60)]
    for k in range(0, len(pts) - 1, 2):
        cv2.line(img, tuple(map(int, pts[k])), tuple(map(int, pts[k + 1])), (92, 196, 255)[::-1], 3, cv2.LINE_AA)
    put(img, "EINSTEIN'S PREDICTION", x1 - 10, y0 - (y0 - y1) * 38.2 * 20 / 800 - 60, align='r', size=26, weight=600, track=0.1, color=AMBER)
    rng = np.random.default_rng(3)
    for k in range(0, int(dn) + 1):
        x = x0 + (x1 - x0) * k / 20; y = y0 - (y0 - y1) * (38.2 * k + rng.normal(0, 4)) / 800
        cv2.circle(img, (int(x), int(y)), 9, (255, 255, 255), -1, cv2.LINE_AA)
    put(img, '1977 · TEST SATELLITE NTS-2', x0, 120, size=30, weight=600, track=0.18, color=AMBER)
    put(img, 'CORRECTION OFF FOR 20 DAYS', x0, 165, name='bebas', size=70, weight=None, color=WHITE)
    put(img, 'THE CLOCK DRIFTED EXACTLY AS PREDICTED', x1, y0 - 140, align='r', op=ramp(t, tm, tm + .15), name='bebas', size=56, weight=None, color=PEACH)
    put(img, 'ILLUSTRATION OF THE RESULT', W - 60, H - 80, align='r', size=20, weight=500, track=0.1, color=GREY)
    return img


# ------------------------------------------------------------------ chapter 2 (space station)
def iss(t, d, tg=None, ts=None):
    img = A.clip('nasa-iss-airglow-GSFC_20180124_m12825.mp4', t, start=0.5, zoom=1.08, zoom1=1.12)
    if tg is not None:
        u = ramp(t, tg, tg + .4); v = ramp(t, ts, ts + .4)
        put(img, '+ WEAKER GRAVITY: CLOCK FASTER', 120, 760, op=u, size=34, weight=600, track=0.08, color=ICE)
        put(img, '− SPEED 7.7 KM/S: CLOCK SLOWER', 120, 820, op=v, name='bebas', size=76, weight=None, color=PEACH)
        put(img, 'SPEED WINS', 120, 910, op=ramp(t, ts + 2.5, ts + 3), size=34, weight=700, track=0.2, color=AMBER)
    return img


# ------------------------------------------------------------------ chapter 3 (the Sun)
@functools.lru_cache(4)
def sdo_disc(name='sdo-sun-hmi-visible-4096.jpg', thr=18):
    """SDO full-disc image -> (RGBA, cx, cy, r) in TS.paste_disc format; corona kept as a soft alpha."""
    im = A.still(name, 4096); g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    ys, xs = np.where(g > 60); cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2; r = (xs.max() - xs.min()) / 2
    a = np.clip((g.astype(np.float32) - thr) * 4, 0, 255).astype(np.uint8)
    return np.dstack([im, a]), cx, cy, r


def sun_scale(t, d, t109=3.0):
    """True scale: the Sun (NASA SDO, visible light) with Earth, then 109 Earths across it."""
    img = np.zeros((H, W, 3), np.uint8)
    Rs = 455; cx, cy = W * .40, H * .5; Re = Rs / 109.2
    TS.paste_disc(img, sdo_disc(), cx, cy, Rs)
    ov = TS.Overlay(); a1 = ease(ramp(t, .4, 1.0)); ex, ey = cx + Rs + 230, cy
    ov.circle(ex, ey, Re + 16, (255, 255, 255), .85 * a1, 2); ov.line(ex + Re + 18, ey - 14, ex + 90, ey - 90, (255, 255, 255), .7 * a1, 2)
    n = 109; a2 = (t - t109) / 2.6
    for i in range(n):
        if a2 * n < i: break
        ov.circle(cx - Rs + (2 * i + 1) * (Rs / n), cy, Re * .92, (230, 170, 90), .95, fill=True)
    img = ov.onto(img)
    TS.paste_disc(img, TS.disc('earth'), ex, ey, max(Re, 2.2))
    put(img, 'EARTH', ex + 96, ey - 130, op=a1, name='bebas', size=50, weight=None, color=AMBER)
    put(img, 'TRUE SCALE', ex + 96, ey - 78, op=a1, size=24, weight=500, track=0.14, color=GREY)
    if a2 > 0: put(img, f'{min(n, int(a2 * n) + 1)} EARTHS ACROSS', cx, cy + Rs + 30, align='c', op=ease(min(1, a2 * 3)), name='bebas', size=56, weight=None, color=WHITE)
    put(img, "333,000 × EARTH'S MASS", W - 80, 60, align='r', op=ease(ramp(t, .2, .8)), name='bebas', size=64, weight=None, color=AMBER)
    return img


def sun_surface(t, d):
    im = A.still('sdo-sun-aia304-4096.jpg', 4096)
    img = A.kb(im, t, d, 3.2, 3.6, (.5, .14), (.52, .15))
    u = ramp(t, 1.0, 1.6); x, y = W * .55, H * .34 + 10 * math.sin(t * 1.3)
    ov = img.copy()
    cv2.ellipse(ov, (int(x), int(y)), (16, 30), 0, 0, 360, (255, 255, 255), -1, cv2.LINE_AA); cv2.circle(ov, (int(x), int(y - 42)), 13, (255, 255, 255), -1, cv2.LINE_AA)
    img = cv2.addWeighted(ov, u * .9, img, 1 - u * .9, 0)
    put(img, 'YOU (NOT TO SCALE)', x + 40, y - 50, op=u, size=24, weight=600, track=0.12, color=WHITE)
    return img


def sun_171(t, d):
    im = A.still('sdo-sun-aia171-4096.jpg', 4096)
    return A.kb(im, t, d, 1.05, 1.25, (.5, .5), (.5, .45))


def redshift(t, d, star='sun', tm=None, numbers=None, nsub=None):
    """Light climbing out of gravity gets stretched: wavelength grows, colour shifts redder (exaggerated)."""
    img = stars(3, .5).copy()
    if star == 'sun': TS.paste_disc(img, sdo_disc(), -40, H / 2, 420)
    else: _alpha_paste(img, TS.white_dwarf(130), -260, H / 2 - 260)
    ov = img.copy(); xs = np.arange(380, W - 80, 2)
    lam = 60 + (xs - 380) / (W - 460) * (90 if star == 'sun' else 150)
    ph = np.cumsum(2 * np.pi / lam * 2) - t * 9
    ys = H / 2 + 70 * np.sin(ph)
    reveal = xs < 380 + (W - 460) * ramp(t, .3, 2.5)
    for k in range(len(xs) - 1):
        if not reveal[k]: break
        f = (xs[k] - 380) / (W - 460); col = (int(255 * (1 - .7 * f)), int(230 - 60 * f), int(160 + 95 * f))
        cv2.line(ov, (int(xs[k]), int(ys[k])), (int(xs[k + 1]), int(ys[k + 1])), col, 4, cv2.LINE_AA)
    img = _glow(ov, .5)
    u = ramp(t, tm, tm + .5) if tm is not None else 0.0
    if u > 0: img = (img.astype(np.float32) * (1 - .85 * u)).astype(np.uint8)
    put(img, 'LIGHT CLIMBING OUT OF GRAVITY GETS STRETCHED', W / 2 + 140, 250, align='c', op=ramp(t, .5, 1) * (1 - u), name='bebas', size=66, weight=None, color=WHITE)
    put(img, 'ILLUSTRATION · STRETCH EXAGGERATED', W - 60, H - 90, align='r', op=1 - u, size=20, weight=500, track=0.1, color=WHITE)
    if tm is not None:
        if u > 0:
            TS.paste_disc(img, TS.disc('moon'), W * .28, H / 2, 270 * (.9 + .1 * u))
            if numbers:
                put(img, numbers[0], W * .53, 360, op=u, name='bebas', size=72, weight=None, color=AMBER)
                put(img, numbers[1], W * .53, 460, op=u, name='bebas', size=72, weight=None, color=WHITE)
                put(img, nsub or '', W * .53, 560, op=u, size=28, weight=500, track=0.1, color=GREY)
    return img


def crush(t, d, star='sun'):
    """The star shrinks and crushes into a tiny blinding point (transition)."""
    img = stars(4, .5).copy(); u = ease(ramp(t, .2, d - .6)); r = (440 if star == 'sun' else 300) * (1 - u) ** 2.2 + 6
    if star == 'sun': TS.paste_disc(img, sdo_disc(), W / 2, H / 2, r)
    else: _alpha_paste(img, TS.white_dwarf(max(3, int(r))), W / 2 - 2 * max(3, int(r)), H / 2 - 2 * max(3, int(r)))
    yy, xx = np.ogrid[:H, :W]; fl = math.exp(-((t - (d - .6)) / .25) ** 2) if t > d - 1.2 else 0
    g = np.exp(-((xx - W / 2) ** 2 + (yy - H / 2) ** 2) / (2 * (30 + 200 * fl) ** 2)).astype(np.float32)
    img = np.clip(img + (g * (120 * u + 255 * fl))[..., None], 0, 255).astype(np.uint8)
    return _shade_top(img)                                   # the clocks' text sits above the Sun's top edge


# ------------------------------------------------------------------ chapter 4 (Sirius B)
@functools.lru_cache(1)
def _sirius_sky():
    import sky as RS
    ra, dec = math.radians(101.287), math.radians(-16.716)
    v = np.array([math.cos(dec) * math.cos(ra), math.cos(dec) * math.sin(ra), math.sin(dec)]) @ RS.RG.T
    l, b = math.degrees(math.atan2(v[1], v[0])), math.degrees(math.asin(v[2]))
    fwd = (l + 9, b + 5); img = SF.render(0.0, W, H, 70, fwd=fwd, gain=6.0, glow_gain=0.6)
    f, r, u = SF._basis(fwd); tf = math.tan(math.radians(35))
    x, yv, z = v @ r, v @ u, v @ f
    return img, (W / 2 + x / z / tf * W / 2, H / 2 - yv / z / tf * W / 2)


def sirius_sky(t, d):
    img, (sx, sy) = _sirius_sky(); img = img.copy()
    yy, xx = np.ogrid[:H, :W]; tw = 1 + .12 * math.sin(t * 7.0) + .06 * math.sin(t * 13.0)
    g = (np.exp(-((xx - sx) ** 2 + (yy - sy) ** 2) / (2 * 4.5 ** 2)) * 255 + np.exp(-((xx - sx) ** 2 + (yy - sy) ** 2) / (2 * 26 ** 2)) * 90 * tw).astype(np.float32)
    img = np.clip(img + g[..., None] * np.array([1.0, .95, .85], np.float32), 0, 255).astype(np.uint8)
    img = A.kb(img, t, d, 1.0, 1.05, (.5, .5), (.5, .5))
    yy = np.arange(H)[:, None].astype(np.float32); hz = np.clip((yy - H * .78) / (H * .22), 0, 1) ** 1.5
    img = (img.astype(np.float32) * (1 - hz[..., None]) + hz[..., None] * np.array([40, 30, 22], np.float32)).astype(np.uint8)
    u = ramp(t, 3.7, 4.2); ov = TS.Overlay(); ov.circle(sx, sy, 34 + 6 * (1 - u), (255, 255, 255), u, 2.5); img = ov.onto(img)
    put(img, 'SIRIUS', sx + 50, sy - 40, op=u, name='bebas', size=64, weight=None, color=AMBER)
    put(img, 'BRIGHTEST STAR IN OUR NIGHT SKY', sx + 50, sy + 26, op=u, size=24, weight=500, track=0.1, color=WHITE)
    put(img, 'REAL STAR POSITIONS · YALE BRIGHT STAR CATALOGUE', W - 60, H - 90, align='r', size=20, weight=500, track=0.08, color=GREY)
    return img


def sirius_b(t, d):
    return TS.sirius_b(t + 2.0)


def teaspoon(t, d):
    img = stars(6, .45).copy(); cx, cy = W * .34, H * .55
    ov = np.zeros_like(img)
    cv2.ellipse(ov, (int(cx), int(cy)), (120, 80), 0, 0, 360, (200, 205, 215), -1, cv2.LINE_AA)
    cv2.line(ov, (int(cx + 110), int(cy - 20)), (int(cx + 420), int(cy - 120)), (200, 205, 215), 22, cv2.LINE_AA)
    cv2.ellipse(ov, (int(cx), int(cy - 8)), (96, 56), 0, 0, 360, (255, 245, 230), -1, cv2.LINE_AA)
    img = _glow(cv2.add(img, ov), .7)
    u = ramp(t, .4, 1.0); n = 12 * ease(ramp(t, .5, 2.2))
    put(img, 'ONE TEASPOON OF SIRIUS B', W * .58, 360, op=u, size=34, weight=600, track=0.12, color=PEACH)
    put(img, f'≈ {n:4.1f} TONNES', W * .58, 420, op=u, name='bebas', size=118, weight=None, color=WHITE)
    put(img, 'ABOUT TWO ELEPHANTS', W * .58, 600, op=ramp(t, 2.0, 2.5), size=34, weight=600, track=0.12, color=AMBER)
    put(img, 'ILLUSTRATION', W - 60, H - 90, align='r', size=20, weight=500, track=0.1, color=GREY)
    return img


def wd_glow(t, d):
    img = stars(8, .5).copy(); s = 230 + 10 * t
    _alpha_paste(img, TS.white_dwarf(int(s)), W / 2 - 2 * s, H / 2 + 40 - 2 * s)
    put(img, 'SIRIUS B · OUR DRAWING', W - 60, H - 90, align='r', size=20, weight=500, track=0.1, color=GREY)
    return img


# ------------------------------------------------------------------ chapter 5 (neutron star)
def ns_city(t, d):
    return TS.ns_city(t + 0.4, push=0.1 * ease(t / max(d, .1)))


SPIN = 0.9          # rad per film second (the real star turns 346 times a second; slowed right down to be seen)


def _ns(name, t, far_gain=1.0):
    p = _r(name + '.map')
    if os.path.exists(p): return NM.frame(p, SPIN * t, expo=.8 * (.5 if name == 'ns_off' else 1), far_gain=far_gain)   # no bending: no redshift dimming either
    im = cv2.imread(_r(name + '.ppm'));  return im if im is not None else np.zeros((1080, 960 if name != 'ns_full' else 1920, 3), np.uint8)


@functools.lru_cache(1)
def _top_shade():
    y = np.arange(H, dtype=np.float32)[:, None, None]; return (.2 + .8 * np.clip((y - 140) / 150, 0, 1)).astype(np.float32)


def _shade_top(img):
    """Darken the strip under the clocks so their text stays readable over a bright star."""
    img[:290] = (img[:290].astype(np.float32) * _top_shade()[:290]).astype(np.uint8); return img


def ns_compare(t, d, ton=2.0, tb=None):
    """Light straight vs bent by the star's gravity, both stars whole in their panels. With gravity the far side
    (orange) wraps into view as a ring; at `ton` it lights up and is pointed out: you see more than half."""
    tb = ton - 1.5 if tb is None else tb
    k = ease(ramp(t, ton, ton + .6)); img = stars(5, .5).copy(); sc = .72; cy = 480
    for i, name in enumerate(('ns_off', 'ns_on')):
        pan = _ns(name, t, far_gain=1 + 1.2 * k * (i == 1))
        pan = cv2.resize(pan, (int(960 * sc), int(1080 * sc)), interpolation=cv2.INTER_AREA)
        x0, y0 = i * 960 + (960 - pan.shape[1]) // 2, cy - pan.shape[0] // 2
        reg = img[y0:y0 + pan.shape[0], x0:x0 + pan.shape[1]]
        yy, xx = np.ogrid[:pan.shape[0], :pan.shape[1]]; rr = np.hypot(xx - pan.shape[1] / 2, yy - pan.shape[0] / 2) / (pan.shape[1] / 2)
        m = np.clip((1.0 - rr) / .06, 0, 1)[..., None]                  # soft round edge: no panel box
        img[y0:y0 + pan.shape[0], x0:x0 + pan.shape[1]] = np.maximum(reg, (pan * m).astype(np.uint8))
    img = _shade_top(img)
    cv2.line(img, (W // 2, 160), (W // 2, H - 40), (40, 40, 44), 2)
    put(img, 'IF LIGHT WENT STRAIGHT', W * .25, 900, align='c', op=ramp(t, .3, .8), name='bebas', size=58, weight=None, color=WHITE)
    put(img, 'YOU SEE HALF', W * .25, 965, align='c', op=ramp(t, .3, .8), size=28, weight=600, track=0.12, color=ICE)
    put(img, 'REAL GRAVITY BENDS IT', W * .75, 900, align='c', op=ramp(t, tb, tb + .5), name='bebas', size=58, weight=None, color=WHITE)
    put(img, 'YOU SEE MORE THAN HALF', W * .75, 965, align='c', op=ramp(t, ton, ton + .5), size=28, weight=600, track=0.12, color=AMBER)
    if k > 0:                                                # point at the ring: that's the back of the star
        R = 470 * sc; a = math.radians(-38); px, py = int(1440 + .94 * R * math.cos(a)), int(cy + .94 * R * math.sin(a))
        lx, ly = 1880, 175; col = tuple(int(c * k) for c in (90, 170, 255))
        cv2.line(img, (lx - 150, ly + 22), (px, py), col, 3, cv2.LINE_AA); cv2.circle(img, (px, py), 7, col, -1, cv2.LINE_AA)
        put(img, 'THE BACK OF THE STAR', lx, ly - 18, align='r', op=k, name='bebas', size=40, weight=None, color=AMBER)
    put(img, 'OUR RENDER · NEAR SIDE BLUE, FAR SIDE ORANGE', W / 2, 1040, align='c', size=22, weight=500, track=0.1, color=GREY)
    return img


def ns_full(t, d, t0=0.0):
    img = _shade_top(A.kb(_ns('ns_full', t + t0), t, d, .72, .80, (.5, .47), (.5, .47)))     # dark sky under the star for the text
    put(img, 'SPIN SLOWED DOWN: THE REAL STAR TURNS 346 TIMES A SECOND', W - 60, H - 90, align='r', size=20, weight=500, track=0.06, color=GREY)
    return img


# ------------------------------------------------------------------ chapter 6 (black hole)
def _bh(name, t, start=0.0):
    p = _r(name)
    if not os.path.exists(p): return np.zeros((H, W, 3), np.uint8)
    return A.clip(p, t, start=start)


def capsule(t, d, name='bhA.mp4', start=0.0, dim_from=None, dim_to=None, push=0.0, wake=None):
    """Inside a small capsule: a round window onto the black hole; the window dims while you sleep."""
    sc = 1 + push * ease(t / max(d, .1))
    view = _bh(name, t, start)
    img = np.zeros((H, W, 3), np.uint8); img[:] = (16, 13, 12)
    R = int(330 * sc); cx, cy = W // 2, H // 2 - 10
    mask = np.zeros((H, W), np.uint8); cv2.circle(mask, (cx, cy), R, 255, -1, cv2.LINE_AA)
    k = 1.0
    if dim_from is not None: k = 1 - .85 * ramp(t, dim_from, dim_to)
    if wake is not None: k = min(1.0, k + .85 * ease(ramp(t, wake, wake + .8)))
    v = cv2.resize(view, None, fx=sc * .9, fy=sc * .9); vh, vw = v.shape[:2]
    canvas = np.zeros_like(img); y0, x0 = cy - vh // 2, cx - vw // 2
    a0, b0 = max(0, y0), max(0, x0); a1, b1 = min(H, y0 + vh), min(W, x0 + vw)
    canvas[a0:a1, b0:b1] = v[a0 - y0:a1 - y0, b0 - x0:b1 - x0]
    m = (mask.astype(np.float32) / 255)[..., None]
    img = (img * (1 - m) + canvas * m * k).astype(np.uint8)
    for j, c in enumerate([(70, 66, 64), (40, 38, 36), (110, 104, 100)]):
        cv2.circle(img, (cx, cy), R + 6 + j * 14, c, 14 if j < 2 else 3, cv2.LINE_AA)
    cv2.line(img, (140, int(H * .86)), (W - 140, int(H * .86)), (34, 30, 28), 40)          # a bunk ledge
    put(img, 'BLACK HOLE: OUR RENDER (REAL LIGHT BENDING)', 60, 60, size=22, weight=500, track=0.1, color=GREY)
    return img


def bh_orbit(t, d, name='bhA.mp4', start=0.0, to=1.0):
    img = _bh(name, t, start)
    u = ramp(t, to, to + .6)
    if u > 0:
        ov = img.copy(); cv2.ellipse(ov, (W // 2, H // 2 + 8), (300, 52), 0, 0, 360, (255, 220, 150), 3, cv2.LINE_AA)
        q = 2 * math.pi * ((t * .4) % 1); px, py = W / 2 + 300 * math.cos(q), H / 2 + 8 + 52 * math.sin(q)
        cv2.circle(ov, (int(px), int(py)), 9, (255, 255, 255), -1, cv2.LINE_AA)
        for s in (-1, 1):
            cv2.ellipse(ov, (W // 2, H // 2 - 240), (130, 34), 0, 200 if s > 0 else 20, 330 if s > 0 else 150, (255, 196, 92), 4, cv2.LINE_AA)
        img = cv2.addWeighted(ov, u, img, 1 - u, 0)
        put(img, 'YOUR ORBIT: AS TIGHT AS PHYSICS ALLOWS', W / 2, 880, align='c', op=u, size=30, weight=600, track=0.12, color=PEACH)
    put(img, 'OUR RENDER · REAL LIGHT BENDING', 60, 60, size=22, weight=500, track=0.1, color=GREY)
    return img


def bh_plain(t, d, name='bhB.mp4', start=0.0, quiet=False):
    img = _bh(name, t, start)
    if quiet: return img
    put(img, 'OUR RENDER · REAL LIGHT BENDING', 60, 60, size=22, weight=500, track=0.1, color=GREY)
    return img


def fifty_six(t, d):
    img = np.zeros((H, W, 3), np.uint8)
    img = K.draw_line(img, '56 YEARS', t - .05, size=300, y=420, glow=0.7, stagger=0.05, accent=('56',))
    put(img, 'HAVE PASSED ON EARTH', W / 2, 760, align='c', op=ramp(t, .8, 1.4), size=40, weight=600, track=0.2, color=GREY)
    return img


def eht(t, d):
    im = A.still('eso2208-eht-mwa.tif', 4096); img = A.kb(im, t, d, .58, .64, fit='contain')
    return img


def answer_card(t, d, t1=0.2):
    img = stars(7, .45).copy()
    img = K.draw_line(img, "ONE NIGHT'S SLEEP", t - t1, size=150, y=650, glow=0.6, accent=('SLEEP',))
    put(img, 'ANSWER D', W / 2, 860, align='c', op=ramp(t, t1 + .6, t1 + 1), size=34, weight=700, track=0.3, color=AMBER)
    return img


# ------------------------------------------------------------------ chapter 7 (the Oh-My-God particle)
def particle_hit(t, d, thit=1.5, tball=None):
    img = A.clip('desert-stars-timelapse_pexels-29408930.mp4', t, start=21.5, speed=0.5, zoom=1.0)
    img = (img.astype(np.float32) * .75).astype(np.uint8)
    if t >= thit - .6:
        u = ramp(t, thit - .6, thit); x0, y0, x1, y1 = W * .62, -40, W * .5, H * .30
        ov = np.zeros_like(img); xa, ya = lerp(x0, x1, u), lerp(y0, y1, u)
        cv2.line(ov, (int(x0), int(y0)), (int(xa), int(ya)), (255, 240, 220), 9, cv2.LINE_AA)
        if t > thit:                                   # the air shower: a cascade of particles fanning down from the hit
            k = t - thit; a = math.exp(-k * .5); L = 60 + 700 * (1 - math.exp(-k * 1.3)); rng = np.random.default_rng(5)
            for j in range(90):
                q = math.radians(90 + rng.normal(0, 14)); ln = L * rng.uniform(.4, 1.0)
                cv2.line(ov, (int(x1), int(y1)), (int(x1 + ln * math.cos(q)), int(y1 + ln * math.sin(q))), (int(255 * a), int(235 * a), int(210 * a)), 2, cv2.LINE_AA)
            cv2.circle(ov, (int(x1), int(y1)), int(18 + 30 * a), (255, 255, 255), -1, cv2.LINE_AA)
        img = _glow(cv2.add(img, ov), .9, 22)
    if tball is not None and t >= tball:
        u = ramp(t, tball, tball + .5); bx, by = W * .2, H * .62
        ov = img.copy(); cv2.circle(ov, (int(bx), int(by)), 110, (40, 40, 190), -1, cv2.LINE_AA)
        cv2.ellipse(ov, (int(bx), int(by)), (110, 30), 70, 0, 360, (235, 235, 245), 4, cv2.LINE_AA)
        img = cv2.addWeighted(ov, u, img, 1 - u, 0)
        put(img, '51 JOULES', bx + 160, by - 70, op=u, name='bebas', size=96, weight=None, color=AMBER)
        put(img, 'A CRICKET BALL AT 90 KM/H', bx + 160, by + 30, op=u, size=28, weight=600, track=0.1, color=WHITE)
    put(img, '15 OCTOBER 1991', 60, 60, op=ramp(t, .3, .8), size=26, weight=600, track=0.12, color=PEACH)
    put(img, 'NIGHT SKY: PEXELS (NOT THE REAL SITE) · PARTICLE: ILLUSTRATION', W - 60, H - 90, align='r', size=20, weight=500, track=0.08, color=GREY)
    return img


def ball_to_point(t, d):
    img = np.zeros((H, W, 3), np.uint8); u = ease(ramp(t, .2, d * .6)); r = 260 * (1 - u) ** 3 + 3
    cv2.circle(img, (W // 2, H // 2), int(r), (40, 40, 190), -1, cv2.LINE_AA)
    if r > 20: cv2.ellipse(img, (W // 2, H // 2), (int(r), int(r * .27)), 70, 0, 360, (235, 235, 245), 4, cv2.LINE_AA)
    if u > .8:
        yy, xx = np.ogrid[:H, :W]; g = np.exp(-((xx - W / 2) ** 2 + (yy - H / 2) ** 2) / (2 * 18 ** 2)).astype(np.float32)
        img = np.clip(img + (g * 255 * ramp(u, .8, 1))[..., None], 0, 255).astype(np.uint8)
    img = K.draw_line(img, "THE 'OH-MY-GOD' PARTICLE", t - d * .55, size=110, y=720, glow=0.5, accent=('OH-MY-GOD',))
    put(img, 'ONE PARTICLE, SMALLER THAN AN ATOM', W / 2, 870, align='c', op=ramp(t, d * .6, d * .7), size=28, weight=600, track=0.12, color=GREY)
    return img


@functools.lru_cache(1)
def _void_sky():
    import sky as RS
    ra, dec = math.radians(255.9), math.radians(16.1)
    v = np.array([math.cos(dec) * math.cos(ra), math.cos(dec) * math.sin(ra), math.sin(dec)]) @ RS.RG.T
    l, b = math.degrees(math.atan2(v[1], v[0])), math.degrees(math.asin(v[2]))
    return SF.render(0.0, W, H, 80, fwd=(l, b), gain=2.5, glow_gain=0.4)


def void_sky(t, d):
    img = A.kb(_void_sky(), t, d, 1.0, 1.0 + .03 * max(d, 3.0), (.5, .5), (.44, .53))      # a slow drift across the void
    u = ramp(t, 1.0, 2.5); ov = TS.Overlay()
    ov.line(W * .2, H * .85, lerp(W * .2, W / 2 - 40, u), lerp(H * .85, H / 2 + 30, u), (255, 196, 92), 1.0, 4)
    if u > .9: ov.circle(W / 2, H / 2, 90, (255, 255, 255), .8, 2, dash=[10, 8])
    img = ov.onto(img)
    put(img, 'AMATERASU · 2021', W / 2 + 120, H / 2 - 80, op=ramp(t, 2.5, 3), name='bebas', size=70, weight=None, color=AMBER)
    put(img, 'FROM THE LOCAL VOID: ALMOST EMPTY SPACE', W / 2 + 120, H / 2 + 6, op=ramp(t, 3, 3.5), size=24, weight=600, track=0.06, color=WHITE)
    put(img, 'REAL SKY · YALE BRIGHT STAR CATALOGUE + ESA/GAIA', W - 60, H - 90, align='r', size=20, weight=500, track=0.08, color=GREY)
    return img


def nines(t, d):
    img = np.zeros((H, W, 3), np.uint8); img[:] = (14, 12, 10)
    s = '0.9999999999999999999999951'; n = int(len(s) * ease(ramp(t, .3, d * .7)))
    put(img, s[:max(2, n)], W / 2, 420, align='c', name='bebas', size=110, weight=None, track=0.02, color=WHITE)
    put(img, '× THE SPEED OF LIGHT', W / 2, 560, align='c', op=ramp(t, d * .7, d * .8), size=40, weight=600, track=0.2, color=AMBER)
    return img


@functools.lru_cache(1)
def _flare():
    yy, xx = np.ogrid[:H, :W]; r2 = ((xx - W / 2) ** 2 + (yy - H / 2) ** 2).astype(np.float32)
    return np.exp(-r2 / (2 * 14 ** 2)) * 1.0 + np.exp(-r2 / (2 * 70 ** 2)) * .55 + np.exp(-r2 / (2 * 260 ** 2)) * .22


def ride(t, d, b0=0.0, b1=0.99, fov=100, quiet=False, blaze=None):
    u = ease(ramp(t, .3, d - .3)); g0, g1 = math.log10(1 - b0 + 1e-12), math.log10(1 - b1)
    beta = 1 - 10 ** lerp(g0, g1, u) if b0 > 0 else (b1 * u if b1 < .9 else 1 - 10 ** lerp(0, g1, u))
    img = SF.render(beta, W, H, fov, fwd=(0.0, 0.0), glow_gain=0.35)
    if blaze is not None:                                    # the squeezed universe blazes as one point
        k = ease(ramp(t, blaze, blaze + 1.2)) * (1 + .06 * math.sin(t * 9))
        if k > 0:
            f = _flare() * k; col = np.array([255, 235, 215], np.float32)
            img = np.clip(img.astype(np.float32) + f[..., None] * col, 0, 255).astype(np.uint8)
    if quiet: return img
    put(img, f'SPEED {beta:.6f} × LIGHT' if beta < .9999995 else 'SPEED 0.999999… × LIGHT', 60, H - 100, size=30, weight=600, track=0.1, color=PEACH)
    put(img, 'REAL STARS, SHOWN AS YOU WOULD SEE THEM AT THIS SPEED · OUR RENDER', W - 60, H - 100, align='r', size=20, weight=500, track=0.06, color=GREY)
    return img


def history(t, d):
    """All of written history (~5,000 years) fits twice into the 10,000 years Earth races ahead."""
    img = np.zeros((H, W, 3), np.uint8); img[:] = (20, 16, 14)
    x0, x1, y = 160, W - 160, 640; span = 10000; u1 = ease(ramp(t, .5, 3.0)); u2 = ease(ramp(t, 4.0, 6.5))
    def X(yrs): return x0 + (x1 - x0) * yrs / span
    cv2.line(img, (x0, y), (int(lerp(x0, X(5200), u1)), y), (92, 196, 255)[::-1], 10, cv2.LINE_AA)
    put(img, 'WRITING BEGINS · 3200 BC', x0, y - 110, op=u1, size=26, weight=600, track=0.1, color=GREY)
    put(img, 'PYRAMIDS', X(700), y - 70, op=ramp(t, 1.2, 1.6), size=26, weight=600, track=0.1, color=GREY)
    put(img, 'TODAY', X(5200) - 40, y - 70, op=ramp(t, 2.8, 3.2), size=26, weight=600, track=0.1, color=GREY)
    put(img, 'ALL OF WRITTEN HISTORY', lerp(x0, X(5200), .5), y + 30, align='c', op=ramp(t, 2.5, 3), name='bebas', size=56, weight=None, color=WHITE)
    cv2.line(img, (int(X(5200)), y), (int(lerp(X(5200), x1, u2)), y), (255, 196, 92)[::-1], 10, cv2.LINE_AA)
    put(img, '…AND THE SAME AGAIN', lerp(X(5200), x1, .5), y + 30, align='c', op=ramp(t, 6.2, 6.7), name='bebas', size=56, weight=None, color=AMBER)
    cv2.circle(img, (x0, y), 10, (255, 255, 255), -1, cv2.LINE_AA)
    put(img, '~10,000 YEARS ON EARTH', W / 2, 820, align='c', op=ramp(t, 7.0, 7.5), name='bebas', size=80, weight=None, color=WHITE)
    put(img, '(SOMEWHERE BETWEEN 7,800 AND 13,800: ITS ENERGY WASN’T MEASURED EXACTLY)', W / 2, 920, align='c', op=ramp(t, 8.5, 9), size=24, weight=500, track=0.06, color=GREY)
    return img


def summary(t, d, every=0.55):
    z = _zoom(t, d); img = _zimg(stars(7, .45), z)
    rows = [('1 YEAR', 'SPACE STATION', '0.01 S'), ('1 MONTH', 'THE SUN', '5.5 S'), ('1 WEEK', 'SIRIUS B', '2.7 MIN'),
            ('1 DAY', 'NEUTRON STAR', '10 H'), ('1 NIGHT', 'BLACK HOLE', '56 YEARS'), ('1 STEP', 'THE PARTICLE', '10,000 YEARS')]
    put(img, 'YOU WERE AWAY', *_zp(500, 210, z), align='c', size=26, weight=600, track=0.2, color=ICE)
    put(img, 'EARTH GOT AHEAD BY', *_zp(W - 470, 210, z), align='c', size=26, weight=600, track=0.2, color=PEACH)
    for i, (a, b, c) in enumerate(rows):
        u = eo(ramp(t, .3 + i * every, .7 + i * every)); y = 270 + i * 112
        put(img, a, *_zp(520, y, z), align='r', op=u, name='bebas', size=72, weight=None, color=WHITE)
        put(img, b, *_zp(550, y + 26, z), op=u * .85, size=24, weight=600, track=0.12, color=GREY)
        sz = 60 + i * 10
        put(img, c, *_zp(W - 470, y + 4 - (sz - 60) * .4, z), align='c', op=u, name='bebas', size=sz, weight=None, color=AMBER if i >= 4 else WHITE)
    return img


# ------------------------------------------------------------------ chapter 8 (home)
def rooftop(t, d, start=8.0):
    return A.clip('rooftop-gathering_pexels-32284758.mp4', t, start=start, zoom=1.1, zoom1=1.18, cx=.5, cy=.5)


def earth_core(t, d, tc=None, younger=None, opened=False):
    img = stars(2, .5).copy(); cx, cy, R = W * .36, H * .52, 400
    TS.paste_disc(img, TS.disc('earth'), cx, cy, R)
    u = 1.0 if opened else ease(ramp(t, .5, 1.8)); ang = 90 * u
    ov = img.copy()
    for rr, col in ((1.0, (60, 110, 200)), (.9, (40, 80, 170)), (.55, (40, 150, 240)), (.19, (120, 220, 255))):
        cv2.ellipse(ov, (int(cx), int(cy)), (int(R * rr), int(R * rr)), 0, -ang, 0, col, -1, cv2.LINE_AA)
    img = cv2.addWeighted(ov, 1, img, 0, 0)
    for lab, rr, yo in (('CRUST & MANTLE', .95, -160), ('OUTER CORE', .45, -90), ('INNER CORE', .12, -30)):
        put(img, lab, cx + R * rr * .5 + 10, cy + yo, op=1.0 if opened else ramp(t, 1.6, 2.2), size=20, weight=600, track=0.1, color=WHITE)
    if tc is not None:
        v = ramp(t, tc, tc + .5); sp = 2 * np.pi / 5
        _dial(img, W * .78, 330, 80, sp * t, ICE, v, 'SURFACE')
        _dial(img, W * .78, 700, 80, sp * t * .9997 - .25 * ramp(t, tc, d), PEACH, v, 'CORE', 'TICKS SLOWER')
    if younger is not None:
        w = ramp(t, younger, younger + .5)
        put(img, 'CORE: 2.5 YEARS YOUNGER', W * .78, 900, align='c', op=w, name='bebas', size=60, weight=None, color=AMBER)
    put(img, 'EARTH: NASA · CUTAWAY: ILLUSTRATION', 60, H - 60, size=20, weight=500, track=0.08, color=GREY)
    return img


def three_clocks(t, d):
    img = stars(3, .4).copy(); sp = 2 * np.pi / 6
    for i, (lab, k, col) in enumerate((('YOUR FEET', 1.0, ICE), ('YOUR HEAD', 1.02, PEACH), ("EARTH'S CORE", .97, AMBER))):
        u = ramp(t, .2 + .3 * i, .6 + .3 * i)
        _dial(img, W / 2 + (i - 1) * 520, 460, 140, sp * t * k, col, u, lab)
    img = K.draw_line(img, 'EVERYTHING KEEPS ITS OWN TIME', t - 1.2, size=96, y=780, glow=0.4, accent=('OWN',))
    put(img, 'TICK SPEEDS EXAGGERATED', W - 60, H - 80, align='r', size=20, weight=500, track=0.1, color=GREY)
    return img


def two_clocks(t, d, q=None, bh=None):
    img = stars(3, .4).copy() if bh is None else A.darken(_bh(bh, t, 20.0), .38)
    sep = 300 + 200 * ease(ramp(t, 0, d)); sp = 2 * np.pi / 5
    _dial(img, W / 2 - sep, 430, 170, sp * t * .8, ICE, 1, 'YOU')
    _dial(img, W / 2 + sep, 430, 170, sp * t * 2.5, PEACH, 1, 'EARTH')
    if q is not None: img = K.draw_line(img, 'WOULD YOU STILL GO?', t - q, size=150, y=740, glow=0.6, accent=('STILL',))
    return img


def end_screen(t, d):
    img = stars(9, .4).copy()
    put(img, 'GAHANARKA', W / 2, 92, align='c', op=ramp(t, .2, .7), name='bebas', size=64, weight=None, track=0.42, color=ICE)
    put(img, 'SPACE, MADE REAL', W / 2, 176, align='c', op=ramp(t, .4, .9), size=26, weight=600, track=0.3, color=GREY)
    for x in (W * .28, W * .72):
        ov = img.copy(); cv2.rectangle(ov, (int(x - 380), 300), (int(x + 380), 728), (60, 50, 44), 2, cv2.LINE_AA); img = cv2.addWeighted(ov, ramp(t, .5, 1), img, 1 - ramp(t, .5, 1), 0)
    put(img, 'WATCH NEXT', W / 2, 820, align='c', op=ramp(t, .8, 1.3), name='bebas', size=70, weight=None, color=WHITE)
    return img


# ------------------------------------------------------------------ sound plug-in: the two clocks
def clock_sfx(ctx):
    """YOU = warm tock, EARTH = glassy tick racing; the race grows with each trip (see claude/long-video-2-sound-plan.md)."""
    S, at, place, sr = ctx.synth, ctx.at, ctx.place, ctx.sr
    def tock(t, g=-6): place(ctx.sfx, S.tock(), t, g, sr)
    def race(t, dur, r0, r1, g=-8, settle=0.0): place(ctx.sfx, S.race(dur, r0, r1, settle=settle), t, g, sr)
    # scene 1: the footfall, then Earth's clock races to 10,000 years while yours ticks
    tock(1.25, -2); place(ctx.sfx, S.impact(2.0), 1.25, -12, sr); race(1.3, at('W0:years') - 1.3, 3, 160, -9, settle=1.0)   # lands with the clock on 'years'
    for k in range(1, 4): tock(1.25 + k, -9)
    # trip results, escalating
    tock(at('L14+1.0'), -8); place(ctx.sfx, S.glass(), at('L14+1.02'), -10, sr)
    tock(at('E19-0.2'), -8); race(at('E19-1.2'), 1.0, 6, 14, -12)
    tock(at('E25-0.2'), -8); race(at('E25-1.4'), 1.2, 8, 40, -11, settle=.3)
    tock(at('E31-0.2'), -8); race(at('E31-2.2'), 2.0, 6, 60, -10, settle=.5)
    for k in range(4): tock(at('L39') + k * 1.1, -6)
    race(at('E39+0.2'), 4.0, 6, 240, -5)
    tock(at('L40-0.05'), 0); place(ctx.sfx, S.impact(2.6), at('L40-0.05'), -8, sr)
    tock(at('W52:second'), -1)
    race(at('L53'), 7.0, 4, 300, -6, settle=1.5)
    for k in range(6): tock(at('L54+0.4') + k * 0.35, -12 + k)
    tock(at('E60+0.3'), -4)
