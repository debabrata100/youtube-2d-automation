"""Long video 1, full scratch cut (1920x1080 @30): every shot after the cold open, timed by the sound mix's line timings.

  python3 scripts/lv1/cut.py TIMING.json OUT.mp4 [--from S] [--to S] [--half]

Picture = cold-open frames (rendered by coldopen.py) + the shots below + persistent graphics (distance counter, night-sky
meter, question checklist, step cards, verdict chips, credits/labels). One clock: the timing JSON from radio_cut.py, so the
same script re-times itself to the paid narration.
"""
import os, sys, json, math, glob, functools, subprocess, numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ROOT, 'scripts', 'realsky'))
import kinetic as K
import coldopen as CO
import layers as LY
from overlays import ramp, ease, lerp

W, H, FPS = 1920, 1080, 30
A = os.environ.get('LV1_ASSETS', '/tmp/lv1assets')
FLIGHTS = os.environ.get('LV1_FLIGHTS', '/tmp/lv1flights')
COLD = os.environ.get('LV1_COLD', '/tmp/cold-frames')
AMBER = (92, 196, 255)   # BGR

# ------------------------------------------------------------------ media helpers
@functools.lru_cache(16)
def still(name, maxdim=5200):
    p = f'{A}/{name}' if not name.startswith('/') else name
    im = cv2.imread(p, cv2.IMREAD_COLOR)
    if im is None: raise FileNotFoundError(p)
    s = maxdim / max(im.shape[:2])
    if s < 1: im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    return im

def kb(im, u, d, z0, z1, c0=(.5, .5), c1=(.5, .5), fit='cover'):
    """Ken Burns on a still: zoom z (1 = cover the frame) eased across the shot, centre in image fractions."""
    v = ease(min(1, max(0, u / d))) if d > 0 else 1
    z = z0 * (z1 / z0) ** v; cx = lerp(c0[0], c1[0], v) * im.shape[1]; cy = lerp(c0[1], c1[1], v) * im.shape[0]
    base = max(W / im.shape[1], H / im.shape[0]) if fit == 'cover' else min(W / im.shape[1], H / im.shape[0])
    k = z * base
    M = np.float32([[k, 0, W / 2 - k * cx], [0, k, H / 2 - k * cy]])
    return cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)

_caps = {}
def clip(name, t, start=0.0, speed=1.0, zoom=1.0, cx=.5, cy=.5, zoom1=None):
    """Frame of a clip at t seconds into the shot; fills 16:9 (vertical clips are cropped), optional slow zoom."""
    p = f'{A}/{name}'
    if name not in _caps: _caps[name] = [cv2.VideoCapture(p), -1, None]
    cap = _caps[name]; fps = cap[0].get(cv2.CAP_PROP_FPS) or 30; n = int(cap[0].get(cv2.CAP_PROP_FRAME_COUNT) or 1)
    fi = min(n - 1, max(0, int((start + t * speed) * fps)))
    if fi != cap[1] + 1: cap[0].set(cv2.CAP_PROP_POS_FRAMES, fi)
    if fi != cap[1]:
        ok, fr = cap[0].read()
        if ok: cap[2] = fr
        cap[1] = fi
    fr = cap[2]
    if fr is None: return np.zeros((H, W, 3), np.uint8)
    z = zoom if zoom1 is None else zoom
    return kb(fr, 0, 0, z, z, (cx, cy), (cx, cy)) if zoom1 is None else fr_zoom(fr, t, zoom, zoom1, cx, cy)

def fr_zoom(fr, t, z0, z1, cx, cy, d=4.0): return kb(fr, t, d, z0, z1, (cx, cy), (cx, cy))

def darken(img, k): return (img.astype(np.float32) * k).astype(np.uint8)
def blend(a, b, u): return a if u <= 0 else (b if u >= 1 else cv2.addWeighted(a, 1 - u, b, u, 0))

# ------------------------------------------------------------------ text sprites (fast overlays)
@functools.lru_cache(512)
def sprite(text, name='oswald', size=40, weight=500, track=0.1, color=(255, 255, 255), accent=None):
    """Settled text rendered once as RGBA with its dark halo baked in; returns (rgba float32, x0, y0) cropped."""
    cols = K.colorize(text, (accent,) if accent else ()) if accent else [color] * len(text)
    lay, _, _ = K.text_layer(text, name, size, 99, weight=weight, track=track, colors=cols, canvas=(W * 2, H), y=H // 2)
    a = lay[..., 3] / 255
    halo = cv2.GaussianBlur(cv2.dilate(a, np.ones((7, 7), np.uint8)), (0, 0), 5) * 0.75
    alpha = np.maximum(a, halo); rgb = lay[..., :3] * (a / np.maximum(alpha, 1e-6))[..., None]
    ys, xs = np.where(alpha > 0.01)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    out = np.dstack([rgb[y0:y1, x0:x1][..., ::-1], alpha[y0:y1, x0:x1]]).astype(np.float32)
    return out, x0 - W, y0 - H // 2

_DEFER = None   # when a list: put()/earth_at() calls are recorded and replayed after a 2.5D tilt (text stays upright)
def put(img, text, x, y, align='l', op=1.0, **kw):
    """Paste a cached text sprite; (x, y) = left/centre/right of the text, at the font's top line."""
    if _DEFER is not None: _DEFER.append(('put', text, x, y, align, op, kw)); return img
    if op <= 0.01: return img
    s, dx, dy = sprite(text, **kw); h, w = s.shape[:2]
    X = int(x if align == 'l' else (x - w / 2 if align == 'c' else x - w)); Y = int(y + dy)
    a0, b0 = max(0, Y), max(0, X); a1, b1 = min(H, Y + h), min(W, X + w)
    if a1 <= a0 or b1 <= b0: return img
    ss = s[a0 - Y:a1 - Y, b0 - X:b1 - X]; al = ss[..., 3:4] * op
    roi = img[a0:a1, b0:b1].astype(np.float32); img[a0:a1, b0:b1] = (roi * (1 - al) + ss[..., :3] * al).astype(np.uint8)
    return img

# ------------------------------------------------------------------ timing
T = None; L = None
def ls(i): return L[i]['start']
def le(i): return L[i]['end']

def word_t(i, word):
    from full_lines import LINES
    txt = LINES[i][1]; k = max(0, txt.find(word))
    if 'cofs' in L[i]: return ls(i) + L[i]['cofs'][min(k, len(L[i]['cofs']) - 1)]     # exact, from the narration's alignment
    return ls(i) + (le(i) - ls(i)) * k / len(txt)

# ------------------------------------------------------------------ persistent graphics state
def stage_value(t):
    """(distance to the centre in ly, night-sky brightness 0..1) at time t; animated across the step cards."""
    keys = [(0, 27000, .05), (ls(9) + .3, 27000, .05), (ls(9) + 2.8, 22000, .08), (ls(16) + .3, 22000, .08), (ls(16) + 2.8, 13000, .22),
            (ls(23) + .3, 13000, .22), (ls(23) + 2.8, 3000, .78), (ls(29) + .3, 3000, .78), (ls(29) + 2.0, 1400, .86), (ls(29) + 4.0, 500, .93), (ls(31) - .3, 0, 1.0),
            (ls(38) + .2, 0, 1.0), (ls(38) + 8.2, 27000, .05)]
    ts = [k[0] for k in keys]
    d = float(np.interp(t, ts, [k[1] for k in keys])); b = float(np.interp(t, ts, [k[2] for k in keys]))
    return d, b

def counter(img, t, op):
    d, _ = stage_value(t)
    put(img, 'DISTANCE TO THE CENTRE', 64, 52, op=op * .9, size=24, weight=500, track=0.16, color=(230, 230, 236))
    num = f'{int(round(d / 100.0) * 100):,} LY' if d > 0.5 else '0 LY'
    return put(img, num, 64, 96, op=op, name='bebas', size=76, weight=None, track=0.04)

def meter(img, t, op):
    if op <= 0.01: return img
    _, b = stage_value(t)
    x1, y = W - 64, 64; w = 300; x0 = x1 - w
    put(img, 'NIGHT SKY', x1, 52, align='r', op=op * .9, size=24, weight=500, track=0.16, color=(230, 230, 236))
    ov = img.copy()
    cv2.rectangle(ov, (x0, y + 36), (x1, y + 50), (40, 34, 30), -1, cv2.LINE_AA)
    g = np.linspace(0, 1, w)[None, :, None]; bar = (np.array([60, 45, 30]) * (1 - g) + np.array([215, 240, 255]) * g).astype(np.uint8)
    fill = int(w * b); ov[y + 36:y + 50, x0:x0 + fill] = np.repeat(bar[:, :fill], 14, axis=0)
    cv2.rectangle(ov, (x0, y + 36), (x1, y + 50), (200, 200, 205), 1, cv2.LINE_AA)
    img[:] = cv2.addWeighted(ov, op, img, 1 - op, 0)
    lab = 'DARK' if b < .15 else ('FILLING UP' if b < .5 else ('NO DARK NIGHT' if b < .95 else 'BLAZING'))
    return put(img, lab, x1, y + 64, align='r', op=op * .85, size=22, weight=500, track=0.14, color=(92, 196, 255)[::-1] if False else (255, 214, 150))

QS = ['NIGHT STILL DARK?', 'WE SURVIVE?', 'SWALLOWED?']
def answers(t):
    a = [None, None, None]
    if t >= le(27) - .3: a[0] = 'NO'
    if t >= le(37) - .3: a[2] = 'NO'
    if t >= le(39) - .4: a[1] = 'MAYBE'
    return a

def checklist_windows():
    """(start, end, highlight index) when the checklist is on screen."""
    return [(word_t(4, 'three'), T['title'] - 1.2, None), (ls(12) - .2, le(12) + 1.6, 0), (ls(27) + .8, le(27) + 2.2, 0),
            (ls(37) - .1, le(37) + 2.0, 2), (ls(39) - .3, le(39) + 2.2, 1)]

def checklist(img, t):
    for a0, a1, hl in checklist_windows():
        if a0 - .4 <= t <= a1 + .4: break
    else: return img
    op = ramp(t, a0, a0 + .35) * (1 - ramp(t, a1, a1 + .35))
    if op <= 0: return img
    ans = answers(t); x0, y0 = 64, 300
    for i, q in enumerate(QS):
        oi = op * ramp(t, a0 + .1 * i, a0 + .1 * i + .3); dx = int((1 - ease(ramp(t, a0 + .1 * i, a0 + .1 * i + .4))) * -300)
        if oi <= 0: continue
        y = y0 + i * 96; hl_i = (hl == i)
        ov = img.copy(); cv2.rectangle(ov, (x0 - 24 + dx, y - 14), (x0 + 520 + dx, y + 66), (0, 0, 0), -1)
        img[:] = cv2.addWeighted(ov, .45 * oi, img, 1 - .45 * oi, 0)
        col = (92, 196, 255) if hl_i else (255, 255, 255)
        ov = img.copy(); cv2.rectangle(ov, (x0 + dx, y + 6), (x0 + 44 + dx, y + 50), col, 4, cv2.LINE_AA)
        if ans[i]:   # tick
            k = ramp(t, {0: le(27), 1: le(39), 2: le(37)}[i] - .3, {0: le(27), 1: le(39), 2: le(37)}[i])
            if k > 0:
                p1, p2, p3 = (x0 + 8 + dx, y + 28), (x0 + 20 + dx, y + 42), (x0 + 40 + dx, y + 12)
                cv2.line(ov, p1, p2, (92, 196, 255), 6, cv2.LINE_AA); cv2.line(ov, p2, p3, (92, 196, 255), 6, cv2.LINE_AA)
        img[:] = cv2.addWeighted(ov, oi, img, 1 - oi, 0)
        put(img, q, x0 + 70 + dx, y + 4, op=oi, name='bebas', size=50, weight=None, track=0.04, color=(255, 214, 150) if hl_i else (255, 255, 255))
        if ans[i]: put(img, ans[i], x0 + 500 + dx, y + 4, align='r', op=oi, name='bebas', size=50, weight=None, track=0.04, color=(255, 196, 92))
    return img

STEPS = {9: (1, 'THE NEXT SPIRAL ARM', '22,000 LIGHT-YEARS TO THE CENTRE'), 16: (2, 'HALFWAY IN', '13,000 LIGHT-YEARS TO GO'),
         23: (3, 'THE BULGE', '3,000 LIGHT-YEARS FROM THE CENTRE'), 29: (4, 'THE VERY CENTRE', 'SAGITTARIUS A*')}
def step_cards(img, t):
    for i, (n, ttl, sub) in STEPS.items():
        t0 = ls(i) - .05
        if t0 <= t < t0 + 3.6:
            return K.step_card(img, n, ttl, sub, t - t0, out_t=(t - t0 - 3.1) if t > t0 + 3.1 else None)
    return img

def verdicts():
    return [(le(15) - 1.0, ls(16) - .3, 'STEP 1   ·   NIGHT: STILL DARK   ·   DANGER: EXPLODING STARS'),
            (le(22) - .4, ls(23) - .3, 'STEP 2   ·   SAFER THAN HOME?'),
            (le(28) - .2, ls(29) - .3, 'STEP 3   ·   NO DARK NIGHT   ·   NEW DANGER: THE CROWD')]
def verdict(img, t):
    for a0, a1, s in verdicts():
        if a0 <= t < a1:
            op = ramp(t, a0, a0 + .4) * (1 - ramp(t, a1 - .4, a1))
            return K.draw_line(img, s, t - a0, name='oswald', size=40, y=962, weight=500, track=0.08, stagger=0.008, dur=0.4, rise=0.2, opacity=op, glow=0, accent=('STEP 1', 'STEP 2', 'STEP 3'))
    return img

def label(img, s, op=1.0, right=True):
    if not s: return img
    return put(img, s, W - 48 if right else 48, H - 58, align='r' if right else 'l', op=op * .85, size=22, weight=400, track=0.08, color=(222, 222, 230))

# ------------------------------------------------------------------ galaxy map scenes (step 2)
LY_PER_PX = 27000 / 1390.0
def mapframe(t, k=0.27, centre=None, rot=0.0):
    img, sun, gc = CO.map_view(t, rot_deg=rot, k=k, centre=centre)
    return img, sun, gc

def ring(img, c, r_px, col, th, op, dash=False, frac=1.0):
    ov = img.copy(); ang = int(360 * frac)
    if dash:
        for a in range(0, ang, 8): cv2.ellipse(ov, (int(c[0]), int(c[1])), (int(r_px), int(r_px)), -90, a, a + 4, col, th, cv2.LINE_AA)
    else: cv2.ellipse(ov, (int(c[0]), int(c[1])), (int(r_px), int(r_px)), -90, 0, ang, col, th, cv2.LINE_AA)
    img[:] = cv2.addWeighted(ov, op, img, 1 - op, 0); return img

def annulus(img, c, r0, r1, col, op):
    ov = img.copy(); m = np.zeros(img.shape[:2], np.uint8)
    cv2.circle(m, (int(c[0]), int(c[1])), int(r1), 255, -1, cv2.LINE_AA); cv2.circle(m, (int(c[0]), int(c[1])), int(r0), 0, -1, cv2.LINE_AA)
    ov[m > 0] = (ov[m > 0] * 0.45 + np.array(col) * 0.55).astype(np.uint8)
    img[:] = cv2.addWeighted(ov, op, img, 1 - op, 0); return img

def earth_at(img, x, y, d=40, glow=True):
    if _DEFER is not None: _DEFER.append(('earth', x, y, d, glow)); return img
    e = CO.earth_sprite(d); bgra = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
    if glow:
        ov = img.copy(); cv2.circle(ov, (int(x), int(y)), int(d * .9), (255, 214, 150), -1, cv2.LINE_AA); img[:] = cv2.addWeighted(ov, .25, img, .75, 0)
        bgra = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
    import overlays as O
    O.paste_bgra(bgra, e, x, y, 1.0); img[:] = bgra[..., :3]; return img

def flashes(img, t, seed, rate, rmin, rmax, c, k, big=False):
    rng = np.random.default_rng(seed); ov = np.zeros_like(img)
    n = int(rate * 6)
    for j in range(n):
        tj = rng.uniform(0, 6); r = rng.uniform(rmin, rmax) / LY_PER_PX * k; th = rng.uniform(0, 2 * np.pi); ang = rng.uniform(0, np.pi)
        age = t - tj
        if 0 <= age < (1.0 if big else .6):
            x, y = c[0] + r * math.cos(th), c[1] + r * math.sin(th)
            a = 1 - age / (1.0 if big else .6)
            cv2.circle(ov, (int(x), int(y)), 9 if big else 5, (255, 255, 255), -1, cv2.LINE_AA)
            if big:
                dx, dy = math.cos(ang) * 260 * a, math.sin(ang) * 260 * a
                cv2.line(ov, (int(x - dx), int(y - dy)), (int(x + dx), int(y + dy)), (255, 240, 200), 3, cv2.LINE_AA)
                cv2.circle(ov, (int(x), int(y)), int(20 + 140 * (1 - a)), (255, 230, 180), 2, cv2.LINE_AA)
            ov = (ov.astype(np.float32) * 1).astype(np.uint8)
    glow = cv2.GaussianBlur(ov, (0, 0), 5)
    return cv2.add(cv2.add(img, glow), ov)

# ------------------------------------------------------------------ other graphics
_bg = {}
def starfield(seed=3):
    """A calm dark star field for graphics scenes (from the real-sky layer, darkened)."""
    if seed not in _bg:
        r = cv2.resize(LAY['real'], (W, H), interpolation=cv2.INTER_AREA); _bg[seed] = darken(r, .55)
    return _bg[seed]

def flyby(t, d):
    """A star passes a planetary system; the planet's orbit is tugged and it is flung out (11 s, two halves)."""
    img = darken(kb(starfield(), t, d, 1.0, 1.08), .55).copy()
    cx, cy = W * .5, H * .52; R = 260
    u = t / d
    sx = lerp(-200, W + 200, ease(min(1, u * 1.15))); sy = cy - 330 + 260 * math.sin(math.pi * min(1, u * 1.15))
    # host star
    ov = np.zeros_like(img); cv2.circle(ov, (int(cx), int(cy)), 40, (170, 230, 255), -1, cv2.LINE_AA); img = cv2.add(img, cv2.GaussianBlur(ov, (0, 0), 18))
    cv2.circle(img, (int(cx), int(cy)), 14, (235, 250, 255), -1, cv2.LINE_AA)
    # intruder
    ov = np.zeros_like(img); cv2.circle(ov, (int(sx), int(sy)), 34, (120, 170, 255), -1, cv2.LINE_AA); img = cv2.add(img, cv2.GaussianBlur(ov, (0, 0), 14))
    cv2.circle(img, (int(sx), int(sy)), 16, (210, 230, 255), -1, cv2.LINE_AA)
    # orbit + planet
    kick = ease(ramp(u, .30, .48))
    pts = []
    for a in np.linspace(0, 2 * np.pi, 180):
        rr = R * (1 + 0.6 * kick * (1 + math.cos(a - 0.6)))
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a) * .55))
    ov = img.copy(); cv2.polylines(ov, [np.int32(pts)], True, (210, 220, 235), 3, cv2.LINE_AA); img = cv2.addWeighted(ov, .8 * (1 - ramp(u, .48, .62)), img, 1 - .8 * (1 - ramp(u, .48, .62)), 0)
    if u < .46:
        a = 2 * np.pi * u * 2.2; px, py = cx + R * math.cos(a), cy + R * math.sin(a) * .55
    else:
        a0 = 2 * np.pi * .46 * 2.2; p0 = np.array([cx + R * math.cos(a0), cy + R * math.sin(a0) * .55]); v = np.array([-math.sin(a0), math.cos(a0) * .55]) * 1.0
        s_ = (u - .46) / .54; p = p0 + v * 700 * s_ + np.array([2200, -700]) * s_ ** 1.4; px, py = p
    img = earth_at(img, px, py, 46, glow=True)
    put(img, 'A STAR PASSES CLOSE', W * .5, 120, align='c', op=ramp(u, .05, .12) * (1 - ramp(u, .40, .46)), name='bebas', size=64, weight=None)
    put(img, 'THE PLANET IS FLUNG OUT', W * .5, 120, align='c', op=ramp(u, .50, .58), name='bebas', size=64, weight=None, color=(255, 214, 150))
    return img

@functools.lru_cache(maxsize=64)
def sun_sprite(ci):
    """One Sun drawn in a ci x ci cell (BGR uint8). Big cells: a limb-darkened disc with a soft corona.
    Tiny cells fill more of the cell, so a crowd of millions reads as one golden glow, not a dull mesh."""
    k = 4; n = ci * k; y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    rr = .36 if ci >= 10 else lerp(.48, .36, (ci - 3) / 7)
    r = np.hypot(x - n / 2 + .5, y - n / 2 + .5) / (n * rr)
    disc = (r < 1).astype(np.float32); limb = np.clip(1 - r * r, 0, 1) ** .35
    glow = np.exp(-np.maximum(r - 1, 0) * 4) * (r >= 1) * .4
    v = disc * (.7 + .3 * limb) + glow
    col = np.stack([v * 30 + disc * limb * 60, v * 150 + disc * limb * 60, v * 255], 2)
    return cv2.resize(np.clip(col, 0, 255).astype(np.uint8), (ci, ci), interpolation=cv2.INTER_AREA)

@functools.lru_cache(maxsize=4)
def big_sun(r):
    """A single large Sun (illustration) of radius r px with granulation texture, on a transparent square (BGR, alpha)."""
    n = int(r * 2.6); y, x = np.mgrid[0:n, 0:n].astype(np.float32); d = np.hypot(x - n / 2, y - n / 2) / r
    rng = np.random.default_rng(7); g = cv2.GaussianBlur(rng.random((n, n)).astype(np.float32), (0, 0), max(1, r / 70)); g = (g - g.mean()) / (g.std() + 1e-6)
    limb = np.clip(1 - d * d, 0, 1) ** .45; disc = np.clip((1 - d) * r / 1.5, 0, 1)
    v = disc * (.55 + .45 * limb) * (1 + .07 * g)
    col = np.stack([v * 30 + disc * limb * 90, v * 150 + disc * limb * 75, v * 255], 2)
    glow = np.exp(-np.maximum(d - 1, 0) * 5) * (d >= 1) * np.clip((1.28 - d) / .2, 0, 1)
    col += np.stack([glow * 20, glow * 110, glow * 255], 2) * .6
    a = np.clip(disc + glow * .7, 0, 1)
    return np.clip(col, 0, 255).astype(np.uint8), a

NSUN = 4_300_000
@functools.lru_cache(maxsize=1)
def dark_sky(): return darken(starfield(), .26)

def crowd(t, t_grow, t_full, base=None):
    """The counted Suns at time t, centred on a dark sky; returns (BGR image, count)."""
    img = (dark_sky() if base is None else base).copy(); u = ease(ramp(t, t_grow, t_full))
    N = max(1, int(round(NSUN ** u)))
    if N == 1:
        sp, a = big_sun(130); h = sp.shape[0]; X, Y = int(W / 2 - h / 2), int(H / 2 - h / 2)
        img[Y:Y + h, X:X + h] = (img[Y:Y + h, X:X + h] * (1 - a[..., None]) + sp * a[..., None]).astype(np.uint8)
        return img, N
    cols = int(math.ceil(math.sqrt(N * 16 / 9))); rows = int(math.ceil(N / cols))
    c = lerp(260, W * 1.02, u) / cols; ci = int(min(64, max(3, round(c))))
    blk = np.tile(sun_sprite(ci), (rows, cols, 1)); last = N - (rows - 1) * cols
    if last < cols: blk[(rows - 1) * ci:, last * ci:] = 0
    sx = c / ci; vw = min(blk.shape[1], int(W / sx) + 2); vh = min(blk.shape[0], int(H / sx) + 2)
    ox, oy = (blk.shape[1] - vw) // 2, (blk.shape[0] - vh) // 2
    out = cv2.resize(blk[oy:oy + vh, ox:ox + vw], (max(1, int(round(vw * sx))), max(1, int(round(vh * sx)))), interpolation=cv2.INTER_AREA if sx < 1 else cv2.INTER_LINEAR)
    h, w = out.shape[:2]; X, Y = int(W / 2 - w / 2), int(H / 2 - h / 2)
    a0, b0 = max(0, Y), max(0, X); a1, b1 = min(H, Y + h), min(W, X + w)
    img[a0:a1, b0:b1] = cv2.add(img[a0:a1, b0:b1], out[a0 - Y:a1 - Y, b0 - X:b1 - X])
    return img, N

def suns_mass(t, d, t_grow, t_full):
    """'4.3 million times heavier than the Sun': one Sun multiplies into 4.3 million (the counter climbs), then the whole
    crowd falls into a single point: the black hole. t_grow/t_full: shot-relative times of 'four' and 'Sun.'"""
    tc = t_full + .15
    if t < tc: img, N = crowd(t, t_grow, t_full)
    else:
        full, N = crowd(t_full, t_grow, t_full, base=np.zeros((H, W, 3), np.uint8))
        u = ramp(t, tc, d - .3); k = max(.002, 1 - ease(u) ** 1.7)
        M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, k)
        sh = cv2.warpAffine(full, M, (W, H), flags=cv2.INTER_AREA)
        yy, xx = np.ogrid[0:H, 0:W]; Rb = lerp(1110, 520, ease(ramp(u, 0, .25))) * k   # the field rounds into a ball as it falls
        rad = np.clip((Rb - np.hypot(xx - W / 2, yy - H / 2)) / (.35 * Rb + 1), 0, 1).astype(np.float32) ** 1.5
        sh = (sh * rad[..., None]).astype(np.uint8)
        img = cv2.add(dark_sky(), cv2.convertScaleAbs(sh, alpha=1 + 1.5 * u))
        v = ease(ramp(u, .6, 1.0))
        if v > 0:                                                         # the point becomes a black hole: black disc, hot ring
            r = int(4 + 66 * v); ov = img.copy()
            cv2.circle(ov, (W // 2, H // 2), r + 9, (70, 160, 255), 7, cv2.LINE_AA); cv2.circle(ov, (W // 2, H // 2), r, (0, 0, 0), -1, cv2.LINE_AA)
            img = cv2.addWeighted(ov, min(1, v * 2), img, 1 - min(1, v * 2), 0)
        fl = math.exp(-((t - (d - .5)) / .1) ** 2) * .15
        if fl > .02: img = cv2.addWeighted(img, 1, np.full_like(img, 255), fl, 0)
    op = ramp(t, t_grow - .1, t_grow + .2) * (1 - ramp(t, tc, tc + .35))
    if op > .01:                                                          # the counter, on a dark band so it stays readable
        band = img[770:1000].astype(np.float32); g = np.linspace(.12, .3, 230)[:, None, None]
        img[770:1000] = (band * (1 - op * (1 - g))).astype(np.uint8)
        put(img, f'{N:,} ×  THE SUN', W / 2, 820, align='c', op=op, name='bebas', size=110, weight=None, color=(255, 214, 150))
        put(img, 'IN MASS', W / 2, 945, align='c', op=op * ramp(t, t_grow + .3, t_grow + .6), size=36, weight=500, track=0.25)
    return img

LAGP = 'eso1403a-4k.png' if os.path.exists(f'{A}/eso1403a-4k.png') else '/mnt/user-data/uploads/youtube-2d-automation/assets/lv1/eso1403a-4k.png'
@functools.lru_cache(maxsize=1)
def lagoon_layer():
    """The Lagoon Nebula photo with soft edges, for 'screen' blending into a sky (black stays transparent)."""
    im = still(LAGP, 4100); h, w = im.shape[:2]; tw = 1700; im = cv2.resize(im, (tw, int(h * tw / w)), interpolation=cv2.INTER_AREA)
    h, w = im.shape[:2]; yy, xx = np.ogrid[0:h, 0:w]
    m = np.clip(1.25 - 1.6 * np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2)), 0, 1) ** 1.4
    f = im.astype(np.float32) / 255; f = np.clip((f - .06) / .94, 0, 1) * m[..., None]       # lift the black point so the sky shows through
    return f

def lagoon_sky(t, d):
    """'...a glowing cloud a hundred light-years wide hangs across your sky': the Lagoon over our rooftop (illustration)."""
    s = lerp(1.0, 1.05, ease(min(1, t / d)))
    sky = CO.warp(LAY['real'], s, 960, 520).astype(np.float32) / 255 * .45
    neb = lagoon_layer(); h, w = neb.shape[:2]; z = lerp(1.0, 1.06, t / d)
    M = cv2.getRotationMatrix2D((w / 2, h / 2), -18, z); M[0, 2] += 1060 - w / 2; M[1, 2] += 400 - h / 2
    nb = np.clip(cv2.warpAffine(neb, M, (W, H), flags=cv2.INTER_LINEAR) * 1.3, 0, 1) * min(1, .25 + t / .6)
    img = ((1 - (1 - sky) * (1 - nb)) * 255).astype(np.uint8)                       # screen blend
    return LY.over(img, cv2.warpAffine(LAY['roof'], CO.crop2x(LAY['roof'], s, 960, 520), (W, H), flags=cv2.INTER_LINEAR))

def flare_clock(t, d):
    """'five or six times a day, every day': a 24-hour dial sweeps once; each big flare flashes the black hole and marks the dial."""
    img = dark_sky().copy(); cx, cy, R = W // 2, 470, 300
    u = ease(ramp(t, .15, d - .45)) if d > .7 else 1.0; ang = -90 + 360 * u
    flares = [0.09, 0.27, 0.41, 0.58, 0.77, 0.9]
    ov = img.copy(); cv2.circle(ov, (cx, cy), R, (200, 200, 210), 2, cv2.LINE_AA)
    for k in range(24):
        a = math.radians(-90 + 15 * k); r0 = R - (22 if k % 6 == 0 else 12)
        cv2.line(ov, (int(cx + r0 * math.cos(a)), int(cy + r0 * math.sin(a))), (int(cx + R * math.cos(a)), int(cy + R * math.sin(a))), (200, 200, 210), 2, cv2.LINE_AA)
    img = cv2.addWeighted(ov, ramp(t, 0, .25), img, 1 - ramp(t, 0, .25), 0)
    glow = 0.0; n = 0
    for f in flares:
        if u >= f:
            n += 1; a = math.radians(-90 + 360 * f)
            cv2.circle(img, (int(cx + R * math.cos(a)), int(cy + R * math.sin(a))), 11, (90, 190, 255), -1, cv2.LINE_AA)
            glow = max(glow, math.exp(-((u - f) / .045)))
    a = math.radians(ang); cv2.line(img, (cx, cy), (int(cx + (R - 30) * math.cos(a)), int(cy + (R - 30) * math.sin(a))), (255, 255, 255), 3, cv2.LINE_AA)
    if glow > .02:                                                           # the flare: a bright bloom around the black hole
        ov = np.zeros_like(img); cv2.circle(ov, (cx, cy), int(70 + 110 * glow), (120, 200, 255), -1, cv2.LINE_AA)
        img = cv2.add(img, cv2.GaussianBlur(ov, (0, 0), 40) // 1 * 1)
    cv2.circle(img, (cx, cy), 58, (60, 150, 255), 6, cv2.LINE_AA); cv2.circle(img, (cx, cy), 52, (0, 0, 0), -1, cv2.LINE_AA)
    put(img, '24 HOURS', cx, cy - R - 70, align='c', op=ramp(t, 0, .3), size=32, weight=500, track=0.25)
    put(img, f'BIG FLARES TODAY: {n}', cx, cy + R + 40, align='c', op=ramp(t, .1, .3), name='bebas', size=64, weight=None, color=(255, 214, 150))
    put(img, 'EVERY DAY', cx, cy + R + 125, align='c', op=ramp(t, d - .9, d - .6), size=36, weight=500, track=0.25)
    return img

def sixty_ly(t, d, t_sn):
    """'Within about sixty light-years, one supernova could...': a 60-light-year danger zone around the Sun; a giant star
    inside it explodes and its blast wave rolls toward us. t_sn: shot-relative time of 'one supernova'."""
    img = dark_sky().copy(); cx, cy, R = W // 2, H // 2 + 20, 330
    g = ease(ramp(t, .1, .9)); ov = img.copy()
    n = 72
    for k in range(int(n * g)):                                                      # the ring draws on, dashed
        a0, a1 = 2 * math.pi * k / n - math.pi / 2, 2 * math.pi * (k + .55) / n - math.pi / 2
        cv2.line(ov, (int(cx + R * math.cos(a0)), int(cy + R * math.sin(a0))), (int(cx + R * math.cos(a1)), int(cy + R * math.sin(a1))), (120, 140, 255), 3, cv2.LINE_AA)
    img = cv2.addWeighted(ov, .9, img, .1, 0)
    danger = ramp(t, t_sn - .2, t_sn + .4)
    if danger > 0:
        ov = img.copy(); cv2.circle(ov, (cx, cy), R, (40, 40, 150), -1, cv2.LINE_AA); img = cv2.addWeighted(ov, .22 * danger, img, 1 - .22 * danger, 0)
    for (x, y, r) in [(cx + 215, cy - 135, 7), (cx - 520, cy - 250, 6), (cx + 600, cy + 170, 6), (cx - 380, cy + 300, 5), (cx + 420, cy - 380, 5)]:
        ov = np.zeros_like(img); cv2.circle(ov, (x, y), r * 3, (255, 220, 190), -1, cv2.LINE_AA); img = cv2.add(img, cv2.GaussianBlur(ov, (0, 0), r * 1.5))
        cv2.circle(img, (x, y), r, (255, 245, 235), -1, cv2.LINE_AA)
    ov = np.zeros_like(img); cv2.circle(ov, (cx, cy), 26, (120, 220, 255), -1, cv2.LINE_AA); img = cv2.add(img, cv2.GaussianBlur(ov, (0, 0), 14))
    cv2.circle(img, (cx, cy), 12, (200, 245, 255), -1, cv2.LINE_AA)
    put(img, 'THE SUN · US', cx, cy + 40, align='c', op=ramp(t, .1, .4), size=28, weight=500, track=0.2)
    put(img, '60 LIGHT-YEARS', cx, cy - R - 62, align='c', op=ramp(t, .5, .9), name='bebas', size=64, weight=None)
    sx, sy = cx + 215, cy - 135; te = t - t_sn
    if te > 0:                                                                       # the supernova and its blast wave
        fl = math.exp(-te / .5); ov = np.zeros_like(img)
        cv2.circle(ov, (sx, sy), int(40 + 160 * fl), (255, 240, 220), -1, cv2.LINE_AA); img = cv2.add(img, cv2.GaussianBlur(ov, (0, 0), 30))
        rr = int(te * 260); ov = img.copy(); cv2.circle(ov, (sx, sy), rr, (150, 200, 255), 4, cv2.LINE_AA)
        o = max(0.0, 1 - te / 2.2); img = cv2.addWeighted(ov, o, img, 1 - o, 0)
        put(img, 'SUPERNOVA', sx + 40, sy - 90, align='l', op=ramp(te, 0, .25), name='bebas', size=58, weight=None, color=(150, 200, 255))
    return img

@functools.lru_cache(maxsize=4)
def lagoon_stars(x0, y0, x1, y1):
    """Brightest point-like stars in the Lagoon photo inside a source rectangle (pixels): 'future supernovae'."""
    im = still(LAGP, 4100); g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
    d = cv2.GaussianBlur(g, (0, 0), 6) - cv2.GaussianBlur(g, (0, 0), 36)          # big, bright stars win over faint ones
    m = np.full_like(d, -1e9); m[y0:y1, x0:x1] = d[y0:y1, x0:x1]; pts = []
    while len(pts) < 4:
        y, x = np.unravel_index(np.argmax(m), m.shape); pts.append((int(x), int(y))); cv2.circle(m, (int(x), int(y)), 180, -1e9, -1)
    return tuple(pts)

def lagoon_future(t, d, t_f, z0=1.6, z1=2.3, c0=(.42, .47), c1=(.36, .40)):
    """The Lagoon close-up; on 'future explosions' rings pulse around its brightest young stars."""
    im = still(LAGP, 4100); img = kb(im, t, d, z0, z1, c0, c1)
    if t < t_f: return img
    v = ease(min(1, max(0, t / d))); z = z0 * (z1 / z0) ** v; k = z * max(W / im.shape[1], H / im.shape[0])
    ccx, ccy = lerp(c0[0], c1[0], v) * im.shape[1], lerp(c0[1], c1[1], v) * im.shape[0]
    k1 = z1 * max(W / im.shape[1], H / im.shape[0]); ex, ey = c1[0] * im.shape[1], c1[1] * im.shape[0]   # the field still in view at the end
    rect = (int(ex - (W / 2 - 220) / k1), int(ey - (H / 2 - 200) / k1), int(ex + (W / 2 - 220) / k1), int(ey + (H / 2 - 330) / k1))
    shown = 0; te = t - t_f
    for (px, py) in lagoon_stars(*rect):
        x, y = W / 2 + k * (px - ccx), H / 2 + k * (py - ccy)
        a = ramp(te, .15 * shown, .15 * shown + .3); r = int(34 + 8 * math.sin(6 * te + shown)); ov = img.copy()
        cv2.circle(ov, (int(x), int(y)), r, (90, 190, 255), 3, cv2.LINE_AA); img = cv2.addWeighted(ov, a, img, 1 - a, 0)
        shown += 1
    put(img, 'FUTURE SUPERNOVAE', W / 2, 790, align='c', op=ramp(te, .2, .5), name='bebas', size=84, weight=None, color=(150, 210, 255))
    put(img, 'BIG YOUNG STARS LIVE FAST AND EXPLODE · MARKS ARE ILLUSTRATIVE', W / 2, 895, align='c', op=ramp(te, .4, .7), size=28, weight=500, track=0.12)
    return img

NOW = 0.0
def tilt_h(theta_deg, s=1.12, yshift=40):
    """Homography that lays the (W x H) map plane back like a disc seen from above at an angle."""
    th = math.radians(theta_deg); D = 1.5 * W
    def proj(x, y):
        X, Y = x - W / 2, y - H / 2; Z = -Y * math.sin(th); Yp = Y * math.cos(th)
        return (W / 2 + s * D * X / (D + Z), H / 2 + yshift + s * D * Yp / (D + Z))
    src = np.float32([[0, 0], [W, 0], [W, H], [0, H]]); dst = np.float32([proj(*p) for p in src])
    return cv2.getPerspectiveTransform(src, dst)

@functools.lru_cache(maxsize=1)
def fg_stars():
    rng = np.random.default_rng(11); return [(rng.uniform(-600, W + 600, 70), rng.uniform(0, H, 70), rng.uniform(.5, 1, 70)) for _ in range(3)]

def tilted(fn, t, d):
    """2.5D galaxy map: the flat map is drawn, laid back as a tilted disc (gently breathing with the story's clock),
    then labels and Earth are replayed upright at their projected places, and three layers of near stars drift in front."""
    global _DEFER
    _DEFER = []; img = fn(t, d); calls, _DEFER = _DEFER, None
    th = 36 + 5 * math.sin(2 * math.pi * NOW / 24); Hm = tilt_h(th)
    out = cv2.warpPerspective(img, Hm, (W, H), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0))
    out = np.maximum(out, dark_sky())
    for k, (xs, ys, bs) in enumerate(fg_stars()):                       # near stars: parallax, larger and faster per layer
        sp = (k + 1) * 14; r = k + 1; ov = np.zeros_like(out)
        for x, y, b in zip(xs, ys, bs):
            xx = (x - NOW * sp) % (W + 1200) - 600
            if 0 <= xx < W: cv2.circle(ov, (int(xx), int(y)), r, (int(235 * b), int(240 * b), int(255 * b)), -1, cv2.LINE_AA)
        out = cv2.add(out, cv2.GaussianBlur(ov, (0, 0), .6 + .5 * k) if k else ov)
    def P(x, y): q = cv2.perspectiveTransform(np.float32([[[x, y]]]), Hm)[0, 0]; return float(q[0]), float(q[1])
    for c in calls:
        if c[0] == 'put':
            _, text, x, y, align, op, kw = c; X, Y = P(x, y); put(out, text, X, Y, align, op, **kw)
        else:
            _, x, y, dd, glow = c; X, Y = P(x, y); X2, _ = P(x + 100, y); earth_at(out, X, Y, dd * abs(X2 - X) / 100, glow)
    return out

def earth_arrives(img, t, d):
    """Step 4: Earth glides into the crowded core with the camera ('Ten million stars crowd into a ball...')."""
    if t <= 0: return img
    import hero as HR
    u = min(1.0, t / max(d, .1)); e = u * u * (3 - 2 * u)
    dd = int(300 + 240 * e); dd -= dd % 4
    cx = W * (1.12 - .78 * e); cy = H * (.56 - .12 * e)
    return HR.paste(img.copy(), HR.earth_lit(dd, .8, -.2, round(-6 * e * 2) / 2), cx, cy)

def scalebars(t, d, part='a'):
    """'Our nearest star is 4 light-years away' (part a, Hubble photo of the centre) -> 'Here, less than a week of light'
    (part b, inside the crowd at the very centre): the 4.2 light-year bar shrinks to 6 light-days."""
    if part == 'a': img = darken(kb(still('5174x4469.jpg', 4200), t, d, 1.15, 1.32, (.5, .5), (.51, .49)), .55)
    else: img = darken(kb(flight('step4', FD_CACHE['step4'] - .4), t, d, 1.0, 1.18), .36)
    x0, x1 = 260, W - 260
    op1 = ramp(t, .1, .4) if part == 'a' else 1.0
    put(img, 'FROM THE SUN TO OUR NEAREST STAR: 4.2 LIGHT-YEARS', W / 2, 330, align='c', op=op1, size=40, weight=500, track=0.06)
    g1 = ease(ramp(t, .25, 1.5)) if part == 'a' else 1.0
    ov = img.copy(); cv2.line(ov, (x0, 420), (int(lerp(x0, x1, g1)), 420), (255, 255, 255), 6, cv2.LINE_AA)
    img = cv2.addWeighted(ov, op1, img, 1 - op1, 0)
    if part == 'b':
        k = ease(ramp(t, .5, 2.0)); wbar = lerp(x1 - x0, (x1 - x0) * 6 / (4.2 * 365.25), k); o2 = ramp(t, .15, .35)
        ov = img.copy(); cv2.line(ov, (x0, 640), (int(x0 + max(6, wbar)), 640), (92, 196, 255), 10, cv2.LINE_AA)
        img = cv2.addWeighted(ov, o2, img, 1 - o2, 0)
        put(img, 'AT THE CENTRE: ABOUT 6 LIGHT-DAYS', W / 2, 700, align='c', op=ramp(t, 1.8, 2.1), name='bebas', size=72, weight=None, color=(255, 214, 150))
    return img

def bh_distance(t, d):
    """'No. Even three light-years away...': the black hole (real EHT image, small) and Earth, 3 light-years apart."""
    img = dark_sky().copy(); z = 1.0 + .05 * t / d
    bh = still('eso2208-eht-mwa.tif', 3000); s = int(240 * z); bhs = cv2.resize(bh, (s, int(s * bh.shape[0] / bh.shape[1])), interpolation=cv2.INTER_AREA)
    bx, by = int(W / 2 - 560 * z), H // 2; h, w = bhs.shape[:2]
    yy, xx = np.ogrid[0:h, 0:w]; rm = np.clip(1.6 - 2.2 * np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2)), 0, 1)
    bhs = (bhs * rm[..., None]).astype(np.uint8)
    img[by - h // 2:by - h // 2 + h, bx - w // 2:bx - w // 2 + w] = np.maximum(img[by - h // 2:by - h // 2 + h, bx - w // 2:bx - w // 2 + w], bhs)
    ex = int(W / 2 + 560 * z); img = earth_at(img, ex, by, int(70 * z))
    g = ease(ramp(t, .3, 1.6)); xa, xb = bx + w // 2 + 20, ex - int(80 * z); xe = int(lerp(xa, xb, g)); ov = img.copy()
    for xx in range(xa, xe, 34): cv2.line(ov, (xx, by), (min(xx + 18, xe), by), (230, 230, 230), 4, cv2.LINE_AA)
    img = cv2.addWeighted(ov, ramp(t, .3, .5), img, 1 - ramp(t, .3, .5), 0)
    put(img, '3 LIGHT-YEARS', W / 2, by - 95, align='c', op=ramp(t, 1.0, 1.4), name='bebas', size=72, weight=None)
    put(img, 'SAGITTARIUS A*', bx, by + h // 2 + 20, align='c', op=ramp(t, .2, .5), size=30, weight=500, track=0.15)
    put(img, 'EARTH', ex, by + int(100 * z), align='c', op=ramp(t, .2, .5), size=30, weight=500, track=0.15)
    return img

def gravity(t, d):
    img = starfield().copy(); u = t / d
    ex, ey = W * .5, H * .55
    img = earth_at(img, ex, ey, 150)
    # Sun's pull (right): big arrow
    a1 = ease(ramp(u, .05, .25)); ov = img.copy()
    cv2.arrowedLine(ov, (int(ex + 110), int(ey)), (int(ex + 110 + 520 * a1), int(ey)), (120, 210, 255), 18, cv2.LINE_AA, tipLength=.12)
    img = cv2.addWeighted(ov, ramp(u, .05, .1), img, 1 - ramp(u, .05, .1), 0)
    put(img, "OUR SUN'S PULL", ex + 400, ey - 120, align='c', op=ramp(u, .15, .22), name='bebas', size=56, weight=None, color=(150, 220, 255))
    # black hole pull (left): tiny arrow
    a2 = ease(ramp(u, .4, .55)); ov = img.copy()
    if a2 > 0: cv2.arrowedLine(ov, (int(ex - 110), int(ey)), (int(ex - 110 - 8 * a2 - 2), int(ey)), (255, 255, 255), 4, cv2.LINE_AA, tipLength=1)
    img = cv2.addWeighted(ov, ramp(u, .4, .45), img, 1 - ramp(u, .4, .45), 0)
    put(img, 'BLACK HOLE, 3 LIGHT-YEARS AWAY', ex - 400, ey - 120, align='c', op=ramp(u, .45, .52), name='bebas', size=50, weight=None)
    put(img, 'ABOUT 1/8,400 AS STRONG', ex - 400, ey + 80, align='c', op=ramp(u, .58, .66), name='bebas', size=60, weight=None, color=(255, 196, 92))
    return img

def s2streak(t, d):
    img = starfield().copy(); u = t / d
    ex, ey = W * .5, H * .55
    img = earth_at(img, ex, ey, 520, glow=False)
    cyc = 1.7; tt = (t - .5) % 3.0
    if 0 <= tt <= cyc and t > .5:
        x = lerp(ex - 380, ex + 380, tt / cyc)
        ov = np.zeros_like(img); cv2.line(ov, (int(x - 120), int(ey - 300)), (int(x), int(ey - 300)), (200, 220, 255), 10, cv2.LINE_AA)
        cv2.circle(ov, (int(x), int(ey - 300)), 18, (230, 240, 255), -1, cv2.LINE_AA)
        img = cv2.add(img, cv2.GaussianBlur(ov, (0, 0), 5)); img = cv2.add(img, ov)
        put(img, f'{tt:.1f} s', ex, ey + 300, align='c', op=1, name='bebas', size=80, weight=None, color=(255, 214, 150))
    put(img, 'S2 AT 7,650 KM/S: ACROSS THE EARTH IN 1.7 SECONDS', W / 2, 110, align='c', op=ramp(u, .05, .15), name='bebas', size=56, weight=None)
    return img

def rooftop(t, d, s0=1.0, s1=1.04, cx=960, cy=520, layer='real', dark=1.0):
    s = lerp(s0, s1, ease(min(1, t / d)))
    img = CO.warp(LAY[layer], s, cx, cy)
    img = LY.over(img, cv2.warpAffine(LAY['roof'], CO.crop2x(LAY['roof'], s, cx, cy), (W, H), flags=cv2.INTER_LINEAR))
    return darken(img, dark) if dark != 1 else img

def city_blaze(t, d):
    """City lights at night with an illustrated blazing sky above (ILLUSTRATION)."""
    c = clip('city-night-aerial_pexels-9709108.mp4', t, start=2.0)
    sky = CO.warp(LAY['centre'], 1.1, 960, 420)
    m = np.clip((np.arange(H)[:, None] - H * .26) / (H * .16), 0, 1)
    m = (1 - m)[..., None].astype(np.float32)
    out = c.astype(np.float32) * (1 - m * .9) + sky.astype(np.float32) * m * .95
    return np.clip(out, 0, 255).astype(np.uint8)

def moon_compare(t, d):
    last = flight('dustfade', 99)
    m = cv2.imread(os.path.join(ROOT, 'assets/nasa/moon-photos/moon.png'), cv2.IMREAD_UNCHANGED)
    img = last.copy()
    if m is not None:
        import overlays as O
        dd = int(150 * (1 + .05 * t)); mm = cv2.resize(m, (dd, int(dd * m.shape[0] / m.shape[1])), interpolation=cv2.INTER_AREA)
        bgra = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA); O.paste_bgra(bgra, mm, W * .82, H * .25, ramp(t, 0, .4)); img = bgra[..., :3].copy()
        put(img, 'THE FULL MOON', W * .82, H * .25 + dd * .6 + 10, align='c', op=ramp(t, .2, .5), name='bebas', size=44, weight=None)
    put(img, 'BRIGHTER THAN THE FULL MOON', W / 2, 820, align='c', op=ramp(t, .4, .8), name='bebas', size=80, weight=None, color=(255, 214, 150))
    return img

# ------------------------------------------------------------------ galaxy flights (pre-rendered)
_fl = {}
def flight(name, t):
    """Frame of a pre-rendered galaxy flight (streamed, not held in memory); t past the end holds the last frame."""
    if name not in _fl:
        cap = cv2.VideoCapture(f'{FLIGHTS}/{name}.mp4'); _fl[name] = [cap, -1, None, int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 1)]
    st = _fl[name]; fi = min(st[3] - 1, max(0, int(t * FPS)))
    if fi != st[1]:
        if fi != st[1] + 1: st[0].set(cv2.CAP_PROP_POS_FRAMES, fi)
        ok, f = st[0].read()
        if ok: st[2] = f
        st[1] = fi
    f = st[2]
    if f is None: return np.zeros((H, W, 3), np.uint8)
    return f if f.shape[1] == W else cv2.resize(f, (W, H), interpolation=cv2.INTER_LINEAR)

# ------------------------------------------------------------------ shot list
def hide_label(f):
    """NASA's Webb clip burns in its own serif 'NIRCam Data' label on black; our own source line replaces it."""
    f = f.copy(); f[20:140, 40:760] = 0; return f

FD_CACHE = {}
def flight_durations():
    """Length each galaxy flight must be rendered at (seconds), from the line timings: shot length + crossfade."""
    return dict(step1=(le(11) + .6) - ls(9) + .3, step2=ls(17) - ls(16) + .3, step3=ls(24) - ls(23) + .3,
                dustfade=(le(26) + 1.2) - ls(26) + .3, step4=ls(31) - ls(29) + .3, home=(ls(40) - .2) - ls(38) + .3)

def shots():
    S = []; FD = flight_durations(); FD_CACHE.update(FD)
    def add(a, b, fn, lab=None, cr=None, xf=.3, hud=True): S.append(dict(a=a, b=b, fn=fn, lab=lab, cr=cr, xf=xf, hud=hud))
    ILL = 'ILLUSTRATION'
    # STEP 1
    s1 = ls(9)
    t1m, t1f = s1 + 3.3, ls(10) - .2                                         # card on the flight -> where we're going (map) -> the Lagoon
    add(s1, t1m, lambda t, d: flight('step1', t), ILL)
    add(t1m, t1f, lambda t, d: tilted(lambda t, d: map_step1(t, d), t, d), None, 'Milky Way illustration: NASA/JPL-Caltech/R. Hurt')
    th = word_t(11, 'hangs') - .15
    add(t1f, th, lambda t, d: flight('step1', t + (t1f - s1)), ILL, 'Lagoon Nebula: ESO/VPHAS+ team (CC BY 4.0, placed in a 3D model)')
    add(th, le(11) + 1.4, lambda t, d: lagoon_sky(t, d), 'ILLUSTRATION · THE LAGOON NEBULA IN OUR SKY', 'Lagoon Nebula: ESO/VPHAS+ team (CC BY 4.0)')
    a = S[-1]['b']; add(a, ls(12), lambda t, d: kb(still('eso1403a-4k.png' if os.path.exists(f'{A}/eso1403a-4k.png') else '/mnt/user-data/uploads/youtube-2d-automation/assets/lv1/eso1403a-4k.png', 4100), t, d, 1.0, 1.35, (.5, .5), (.6, .62)), 'REAL PHOTO', 'Lagoon Nebula: ESO/VPHAS+ team (CC BY 4.0, zoomed)')
    add(ls(12), ls(13), lambda t, d: clip('binoculars-blue-hour_pexels-9127873.mp4', t, start=1.0, zoom=1.0, cy=.64), None, 'Pexels')
    add(ls(13), word_t(13, 'giant stars explode'), lambda t, d: clip('20378_GRB_Sequence_1080.mp4', t, start=0.0, speed=1.2), None, "Animation: NASA's Goddard Space Flight Center Conceptual Image Lab")
    add(word_t(13, 'giant stars explode'), ls(14), lambda t, d: clip('SN_HQ_Full_1080_V001.mp4', t, start=2.0, speed=1.6), None, "Animation: NASA's Goddard Space Flight Center Conceptual Image Lab")
    add(ls(14) - .1, word_t(14, 'could'), lambda t, d: sixty_ly(t, d, word_t(14, 'one supernova') - ls(14) + .1), 'ILLUSTRATION · NOT TO SCALE', None)
    add(word_t(14, 'could'), word_t(14, 'ozone'), lambda t, d: clip('SN_HQ_Full_1080_V001.mp4', t, start=21.0, speed=1.0, zoom=1.15), None, "Animation: NASA's Goddard Space Flight Center Conceptual Image Lab")
    add(word_t(14, 'ozone'), ls(15), lambda t, d: ozone(t, d), 'REAL PHOTO', 'Earth from the ISS: NASA (ISS066-E-86970)')
    add(ls(15), word_t(15, 'In here'), lambda t, d: clip('group-stargazing-tower_pexels-3779849.mp4', t, start=.5, zoom=1.0, cy=.55), None, 'Pexels')
    LAGP = '/mnt/user-data/uploads/youtube-2d-automation/assets/lv1/eso1403a-4k.png'
    add(word_t(15, 'In here'), le(15) + .5, lambda t, d: lagoon_future(t, d, word_t(15, 'future') - word_t(15, 'In here')), 'REAL PHOTO', 'Lagoon Nebula: ESO/VPHAS+ team (CC BY 4.0, zoomed)')
    add(le(15) + .5, ls(16), lambda t, d: kb(still(LAGP, 4100), t, d, 2.6, 3.4, (.62, .58), (.66, .55)), 'REAL PHOTO', 'Lagoon Nebula: ESO/VPHAS+ team (CC BY 4.0, zoomed)')
    # STEP 2
    s2 = ls(16)
    add(s2, ls(17), lambda t, d: flight('step2', t), ILL)
    add(ls(17) - .1, word_t(17, 'starts') + .25, lambda t, d: clip('boy-looking-up_pexels-7476131.mp4', t, start=1.0, zoom=1.04, zoom1=1.12, cy=.5), None, 'Pexels')
    add(word_t(17, 'starts') + .25, word_t(17, 'So surely'), lambda t, d: sky_filling(t, d), ILL)
    add(word_t(17, 'So surely'), ls(18), lambda t, d: tilted(lambda t, d: map_danger(t, d), t, d), None, 'Milky Way illustration: NASA/JPL-Caltech/R. Hurt')
    add(ls(18), word_t(18, 'and put us'), lambda t, d: kb(still('MilkyWayZONES_Final.jpg'), t, d, 1.0, 1.1, (.5, .5), (.42, .52), fit='contain'), None, "Infographic: NASA's Goddard Space Flight Center (2026)", hud=False)
    add(word_t(18, 'and put us'), ls(19), lambda t, d: tilted(lambda t, d: map_safe_ring(t + 1.2, d + 1.2), t, d), None, 'Milky Way illustration: NASA/JPL-Caltech/R. Hurt')
    add(ls(19), word_t(19, 'replayed'), lambda t, d: clip('20378_GRB_Sequence_1080.mp4', t, start=17.0, speed=1.0), None, "Animation: NASA's Goddard Space Flight Center Conceptual Image Lab")
    add(word_t(19, 'replayed'), ls(20), lambda t, d: tilted(lambda t, d: map_history(t, d), t, d), None, 'Milky Way illustration: NASA/JPL-Caltech/R. Hurt')
    add(ls(20), word_t(20, 'and we sit'), lambda t, d: tilted(lambda t, d: map_new_zone(t, d), t, d), None, 'Milky Way illustration: NASA/JPL-Caltech/R. Hurt · zone: Spinelli et al. 2021')
    add(word_t(20, 'and we sit'), ls(21), lambda t, d: tilted(lambda t, d: map_new_zone(t + 6, d + 6, edge=True), t, d), None, 'Milky Way illustration: NASA/JPL-Caltech/R. Hurt · zone: Spinelli et al. 2021')
    D21 = ls(22) - ls(21); g0, g1 = word_t(21, 'deadly') - .1, word_t(21, 'two to five') - .15     # the map, a real burst, the map again
    add(ls(21), g0, lambda t, d: tilted(lambda t, d: map_beams(t, D21), t, d), None, 'Milky Way illustration: NASA/JPL-Caltech/R. Hurt')
    add(g0, g1, lambda t, d: clip('20378_GRB_Sequence_1080.mp4', t, start=10.3, speed=1.3), 'ANIMATION', "Gamma-ray burst: NASA's Goddard Space Flight Center Conceptual Image Lab")
    add(g1, ls(22), lambda t, d: tilted(lambda t, d: map_beams(t + (g1 - ls(21)), D21), t, d), None, 'Milky Way illustration: NASA/JPL-Caltech/R. Hurt')
    add(ls(22), le(22) + .4, lambda t, d: tilted(lambda t, d: map_halfway(t, d), t, d), None, 'Milky Way illustration: NASA/JPL-Caltech/R. Hurt')
    add(le(22) + .4, ls(23), lambda t, d: clip('star-trails-moonrise_pexels-18184370.mp4', t, start=14.0, speed=1.0, cy=.32), None, 'Pexels')
    # STEP 3
    s3 = ls(23)
    add(s3, ls(24), lambda t, d: flight('step3', t), ILL)
    add(ls(24), ls(24) + 2.0, lambda t, d: rooftop(t, d, 1.02, 1.12, cx=930, cy=470), 'OUR REAL SKY · toward the centre')
    add(ls(24) + 2.0, ls(25) + .2, lambda t, d: kb(eso1242c('vis'), t, d, 1.0, 1.15), 'REAL PHOTO · VISIBLE LIGHT', 'ESO/VVV Survey/D. Minniti/Serge Brunier (CC BY 4.0, zoomed)')
    add(ls(25) + .2, word_t(25, 'and they find'), lambda t, d: wipe_ir(t, d), 'REAL PHOTO · INFRARED', 'ESO/VVV Survey/D. Minniti/Serge Brunier (CC BY 4.0, zoomed)')
    add(word_t(25, 'and they find'), ls(26), lambda t, d: CO.kenburns(CO.still('eso1242a.tif', ''), t, d + 1, 2.0, 6.0, (.5, .38), (.507, .344)), 'REAL PHOTO · INFRARED', 'ESO/VVV Survey/D. Minniti (CC BY 4.0, zoomed)')
    add(ls(26), le(26) + 1.2, lambda t, d: flight('dustfade', t), 'ILLUSTRATION · IF THE DUST WERE GONE')
    add(le(26) + 1.2, ls(27), lambda t, d: moon_compare(t, d), 'ILLUSTRATION · IF THE DUST WERE GONE')
    add(ls(27), word_t(27, 'Question'), lambda t, d: rooftop(t, d, 1.0, 1.05, layer='centre'), ILL)
    add(word_t(27, 'Question'), ls(28), lambda t, d: city_blaze(t, d), ILL, 'City: Pexels')
    add(ls(28), word_t(28, 'and a close pass'), lambda t, d: flight('step3', FD['step3'] - 2.4 + t * 0.35), ILL)
    add(word_t(28, 'and a close pass'), ls(29), lambda t, d: flyby(t, d), ILL)
    # STEP 4
    s4 = ls(29)
    te0 = word_t(30, 'Ten') - .3 - s4
    add(s4, ls(31), lambda t, d: earth_arrives(flight('step4', t), t - te0, d - te0), 'ILLUSTRATION · EARTH AT THE CENTRE', 'Earth: NASA')
    add(ls(31), word_t(31, 'Here,') - .1, lambda t, d: scalebars(t, d, 'a'), 'REAL PHOTO (HUBBLE, INFRARED)', 'Hubble: NASA, ESA, Hubble Heritage Team (STScI/AURA); T. Do, A. Ghez (UCLA)')
    add(word_t(31, 'Here,') - .1, ls(32), lambda t, d: scalebars(t, d, 'b'), ILL)
    add(ls(32), word_t(32, 'a black hole'), lambda t, d: kb(eht(), t, d, 1.0, 1.25), 'REAL IMAGE (EHT, 2022)', 'EHT Collaboration (CC BY 4.0, ESO release eso2208)')
    add(word_t(32, 'a black hole'), word_t(32, 'four') - .25, lambda t, d: CO.clip_frame('BH_AccretionDisk_Sim_360_wide_16x9_1080.mp4', t, '', start=4.0), 'SIMULATION', "Visualisation: NASA's Goddard Space Flight Center / Jeremy Schnittman")
    tg = word_t(32, 'four') - .25
    add(tg, ls(33) - .2, lambda t, d: suns_mass(t, d, 0.35, word_t(32, 'Sun.') + .25 - tg), ILL, None, hud=False)
    add(ls(33) - .2, ls(34), lambda t, d: darken(CO.clip_frame('BH_AccretionDisk_Sim_360_wide_16x9_1080.mp4', t, '', start=11.0), 1 - .65 * ramp(t, d - 1.9, d - 1.0)), 'SIMULATION', "Visualisation: NASA's Goddard Space Flight Center / Jeremy Schnittman")
    add(ls(34) - .1, word_t(34, 'it would') - .1, lambda t, d: bh_distance(t, d), 'ILLUSTRATION · NOT TO SCALE', 'Black hole: EHT Collaboration (CC BY 4.0) · Earth: NASA')
    add(word_t(34, 'it would') - .1, ls(35), lambda t, d: gravity(t, d), None)
    add(ls(35), word_t(35, 'at seven'), lambda t, d: clip('eso1825g.mp4', t, start=2.0, speed=1.0), 'ANIMATION', 'ESO/L. Calçada/spaceengine.org (CC BY 4.0)')
    add(word_t(35, 'at seven'), word_t(35, 'fast enough'), lambda t, d: clip('eso1825d.mp4', t, start=0.0, speed=1.0, zoom=1.0), 'REAL TELESCOPE IMAGES (VLT/GRAVITY)', 'ESO/GRAVITY Collaboration (CC BY 4.0)')
    add(word_t(35, 'fast enough'), ls(36), lambda t, d: s2streak(t, d), None, 'Earth: NASA')
    add(ls(36), word_t(36, 'Webb sees'), lambda t, d: CO.clip_frame('JWST_SAG_A_STAR_FINAL_WIDE.mp4', t, '', start=98.0), 'ANIMATION', "Visualisation of Sgr A* flares: NASA's Goddard Space Flight Center")
    add(word_t(36, 'Webb sees'), word_t(36, 'five') + .4, lambda t, d: CO.clip_frame('JWST_SAG_A_STAR_FINAL_WIDE.mp4', t, '', start=36.0), 'REAL WEBB DATA (NIRCAM)', "NASA, ESA, CSA, Webb / NASA's Goddard Space Flight Center", hud=False)
    add(word_t(36, 'five') + .4, ls(37), lambda t, d: flare_clock(t, d), 'ILLUSTRATION', 'Flare rate: Yusef-Zadeh et al. 2025 (Webb)')
    add(ls(37), ls(38), lambda t, d: darken(CO.clip_frame('BH_AccretionDisk_Sim_360_wide_16x9_1080.mp4', t, '', start=6.0), .8), 'SIMULATION', "Visualisation: NASA's Goddard Space Flight Center / Jeremy Schnittman")
    # HOME
    h = ls(38)
    m0, m1 = word_t(38, 'Maybe') - .15, le(38) + .5
    add(h, m0, lambda t, d: flight('home', t), ILL)
    add(m0, m1, lambda t, d: clip('telescope-person_pexels-9121273.mp4', t, start=1.0, zoom=1.0, zoom1=1.06), None, 'Pexels')
    add(m1, word_t(39, 'The real danger'), lambda t, d: flight('home', t + (m1 - h)), ILL)
    add(word_t(39, 'The real danger'), le(39) + .3, lambda t, d: kb(still('5174x4469.jpg', 4200), t, d, 1.3, 1.9, (.5, .5), (.52, .47)), 'REAL PHOTO (HUBBLE, INFRARED)', 'Hubble: NASA, ESA, Hubble Heritage Team (STScI/AURA); T. Do, A. Ghez (UCLA)')
    add(le(39) + .3, ls(40) - .2, lambda t, d: flight('home', FD['home'] - .3 - d + t), ILL)
    add(ls(40) - .2, ls(41) + 1.0, lambda t, d: rooftop(t, d, 1.0, 1.06, cy=560), 'OUR REAL SKY', None)
    add(ls(41) + 1.0, word_t(41, 'and beyond'), lambda t, d: andromeda_sky(t, d), 'OUR REAL SKY · December evenings', 'Stars: Yale Bright Star Catalogue · Milky Way: ESA/Gaia/DPAC')
    add(word_t(41, 'and beyond'), le(41) + .2, lambda t, d: kb(still('Hubble_M31Mosaic_2025_10552x2468_STScI-01JGY92V0Z2HJTVH605N4WH9XQ.jpg', 7000), t, d, 1.7, 2.6, (.5, .47), (.47, .48)), 'REAL PHOTO (HUBBLE)', 'Andromeda: NASA, ESA, B. Williams (University of Washington)')
    add(le(41) + .2, ls(42), lambda t, d: kb(still('weic2209a.tif', 4600), t, d, 1.0, 1.4, (.5, .5), (.55, .45)), "REAL PHOTO (WEBB)", 'Webb: NASA, ESA, CSA, STScI')
    add(ls(42), word_t(42, 'discovered'), lambda t, d: kb(still('potw1045a.tif', 4000), t, d, 1.0, 1.15, (.5, .5), (.5, .4)), 'REAL PHOTO', 'ESO/Yuri Beletsky (CC BY 4.0)')
    add(word_t(42, 'discovered'), ls(43), lambda t, d: clip('telescope-silhouette-twilight_pexels-9121282.mp4', t, start=0.0), None, 'Pexels')
    add(ls(43), word_t(43, 'We got'), lambda t, d: clip('city-dusk-to-night-timelapse_pexels-10161903.mp4', t, start=5.0, speed=1.0), None, 'Pexels')
    e0 = word_t(43, 'We got'); e1 = word_t(43, 'dark enough') - .2
    add(e0, e1, lambda t, d: clip('stargazing-milky-way_pexels-38929837.mp4', t, start=3.0, zoom=1.0, zoom1=1.07, cy=.55), None, 'Pexels')
    add(e1, T['total'], lambda t, d: darken(rooftop(t, d, 1.0, 1.08, cy=500), 1 - ramp(t, d - 2.2, d)), 'OUR REAL SKY', None)
    return S

def sky_filling(t, d):
    """Our rooftop sky with the illustrated extra stars fading in: "the night sky starts to fill up"."""
    s_ = lerp(1.0, 1.05, ease(min(1, t / d)))
    a = CO.warp(LAY['real'], s_, 960, 520); b = CO.warp(LAY['centre'], s_, 960, 520)
    img = cv2.addWeighted(a, 1, b, .75 * ease(ramp(t, .2, d * .7)), 0)
    return LY.over(img, cv2.warpAffine(LAY['roof'], CO.crop2x(LAY['roof'], s_, 960, 520), (W, H), flags=cv2.INTER_LINEAR))

_and = {}
def andromeda_sky(t, d):
    if 'img' not in _and:
        _and['img'] = cv2.imread('/tmp/lv1cache/andromeda-sky.png'); _and['pos'] = json.load(open('/tmp/lv1cache/andromeda-sky.json'))
    im = _and['img']; px, py = _and['pos']['x'], _and['pos']['y']
    u = ease(min(1, t / d)); z = lerp(1.0, 2.2, u); cx = lerp(im.shape[1] / 2, px, u); cy = lerp(im.shape[0] / 2, py, u)
    k = z * W / im.shape[1]; M = np.float32([[k, 0, W / 2 - k * cx], [0, k, H / 2 - k * cy]])
    img = cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_LINEAR)
    sx, sy = W / 2 + k * (px - cx), H / 2 + k * (py - cy)
    ov = np.zeros_like(img); cv2.ellipse(ov, (int(sx), int(sy)), (int(14 * k), int(5 * k)), -35, 0, 360, (215, 225, 240), -1, cv2.LINE_AA)
    img = cv2.add(img, cv2.GaussianBlur(ov, (0, 0), 4 + 3 * k))                   # the faint smudge you can see by eye
    a = ramp(t, .3, .7); pr = 46 + 6 * math.sin(t * 5)
    img = ring(img, (sx, sy), pr, (92, 196, 255), 3, a)
    put(img, 'ANDROMEDA', sx + pr + 18, sy - 18, op=a, name='bebas', size=54, weight=None, color=(255, 214, 150))
    return put(img, '2.5 MILLION LIGHT-YEARS AWAY', sx + pr + 18, sy + 34, op=ramp(t, .8, 1.2), size=26, weight=500, track=0.1)

# ------------------------------------------------------------------ map scene functions
def map_danger(t, d):
    img, sun, gc = mapframe(t, k=0.24 + .02 * t / d, rot=t * .3)
    pulse = .6 + .4 * math.sin(t * 6)
    ov = np.zeros_like(img); cv2.circle(ov, (int(gc[0]), int(gc[1])), 170, (40, 60, 255), -1, cv2.LINE_AA)
    img = cv2.add(img, (cv2.GaussianBlur(ov, (0, 0), 60) * pulse * .8).astype(np.uint8))
    half = (lerp(sun[0], gc[0], .5), lerp(sun[1], gc[1], .5)); img = earth_at(img, half[0], half[1], 34)
    return put(img, 'DEADLY?', gc[0], gc[1] - 260, align='c', op=ramp(t, .2, .5), name='bebas', size=90, weight=None, color=(120, 140, 255))

def map_safe_ring(t, d):
    img, sun, gc = mapframe(t, k=0.24, rot=t * .3)
    k = 0.24; r0, r1 = 22800 / LY_PER_PX * k, 29350 / LY_PER_PX * k
    u = ease(ramp(t, .3, 2.0)); img = annulus(img, gc, r0, r1, (90, 220, 120), .55 * u)
    img = ring(img, gc, (r0 + r1) / 2, (120, 255, 150), 3, u, frac=u)
    img = earth_at(img, sun[0], sun[1], 34)
    put(img, "2004: THE GALAXY'S 'SAFE RING'", W / 2, 110, align='c', op=ramp(t, .6, 1.0), name='bebas', size=64, weight=None, color=(150, 255, 170))
    return put(img, 'WE ARE IN IT', sun[0], sun[1] + 50, align='c', op=ramp(t, 2.0, 2.4), name='bebas', size=50, weight=None)

def map_history(t, d):
    img, sun, gc = mapframe(t, k=0.22 + 0.05 * ease(min(1, t / d)), rot=t * .5)
    img = flashes(img, t, 5, 26, 2000, 45000, gc, .24)
    img = flashes(img, t, 9, 3, 30000, 48000, gc, .24, big=True)
    yrs = int(lerp(500, 0, min(1, t / d)))
    put(img, f'{yrs} MILLION YEARS AGO' if yrs > 0 else 'TODAY', W / 2, 110, align='c', op=ramp(t, .1, .4), name='bebas', size=70, weight=None)
    return put(img, 'EVERY SUPERNOVA AND GAMMA-RAY BURST, REPLAYED', W / 2, 190, align='c', op=ramp(t, .3, .6), size=34, weight=500, track=0.08)

def map_new_zone(t, d, edge=False):
    img, sun, gc = mapframe(t, k=0.24, rot=t * .3)
    k = 0.24; o0, o1 = 22800 / LY_PER_PX * k, 29350 / LY_PER_PX * k
    fade_old = 1 - ramp(t, .2, 1.2)
    if fade_old > 0: img = annulus(img, gc, o0, o1, (90, 220, 120), .4 * fade_old)
    r0, r1 = 6520 / LY_PER_PX * k, 26090 / LY_PER_PX * k
    u = ease(ramp(t, .8, 2.4)); img = annulus(img, gc, r0, r1, (90, 220, 120), .5 * u); img = ring(img, gc, r1, (120, 255, 150), 3, u, frac=u)
    img = earth_at(img, sun[0], sun[1], 34)
    put(img, '2021: THE SAFEST ZONE', W / 2, 110, align='c', op=ramp(t, 1.0, 1.4), name='bebas', size=70, weight=None, color=(150, 255, 170))
    if edge: put(img, 'WE SIT AT ITS OUTER EDGE', sun[0], sun[1] + 50, align='c', op=ramp(t, 6.2, 6.6), name='bebas', size=52, weight=None, color=(255, 214, 150))
    return img

def map_beams(t, d):
    k = 0.22 + 0.03 * ease(min(1, t / d))
    img, sun, gc = mapframe(t, k=k, rot=t * .3)
    r1 = 26090 / LY_PER_PX * k
    img = annulus(img, gc, 6520 / LY_PER_PX * k, r1, (90, 220, 120), .35)
    n_total = 5; gap = d / (n_total + .5)
    rng = np.random.default_rng(4); ov = np.zeros_like(img); n = 0
    for j in range(n_total):
        th = rng.uniform(0, 2 * np.pi); r = rng.uniform(1.12, 1.45) * r1; ang = rng.uniform(0, np.pi)
        x, y = gc[0] + r * math.cos(th), gc[1] + r * math.sin(th)
        age = t - (.3 + j * gap)
        if age < 0: continue
        n += 1; a = max(0.0, 1 - age / 1.4)
        cv2.circle(ov, (int(x), int(y)), 8, (255, 255, 255), -1, cv2.LINE_AA)
        if a > 0:
            dx, dy = math.cos(ang) * 420 * a, math.sin(ang) * 420 * a
            cv2.line(ov, (int(x - dx), int(y - dy)), (int(x + dx), int(y + dy)), (255, 240, 200), 4, cv2.LINE_AA)
            cv2.circle(ov, (int(x), int(y)), int(20 + 230 * (1 - a)), (255, 225, 170), 3, cv2.LINE_AA)
        else:
            cv2.circle(ov, (int(x), int(y)), 22, (120, 160, 255), 2, cv2.LINE_AA)            # scar where a burst hit
    img = cv2.add(cv2.add(img, cv2.GaussianBlur(ov, (0, 0), 6)), ov)
    put(img, 'THE OUTSKIRTS', W / 2, 110, align='c', op=ramp(t, .1, .4), name='bebas', size=70, weight=None)
    if n >= 2: put(img, f'BLASTED {min(n, 5)}×', W / 2, 190, align='c', op=1.0, name='bebas', size=84, weight=None, color=(120, 200, 255))
    return img

def map_step1(t, d):
    """Step 1 orientation: Earth slides 5,000 light-years in from the Sun's place toward the next spiral arm."""
    k = 0.26 + .03 * ease(min(1, t / d)); img, sun, gc = mapframe(t, k=k, rot=t * .3)
    u = ease(ramp(t, .25, d - .4)); f = 5000 / 26000
    x, y = lerp(sun[0], gc[0], f * u), lerp(sun[1], gc[1], f * u); ov = img.copy()
    cv2.line(ov, (int(sun[0]), int(sun[1])), (int(x), int(y)), (150, 214, 255), 3, cv2.LINE_AA)
    img = cv2.addWeighted(ov, .8, img, .2, 0)
    img = ring(img, sun, 16, (255, 255, 255), 2, ramp(t, 0, .3) * (1 - .6 * u))
    img = earth_at(img, x, y, 36)
    put(img, 'HOME', sun[0], sun[1] + 30, align='c', op=ramp(t, 0, .3) * (1 - u), size=26, weight=500, track=0.2)
    put(img, '5,000 LIGHT-YEARS IN', x, y - 90, align='c', op=ramp(t, .6, 1.0), name='bebas', size=60, weight=None, color=(255, 214, 150))
    return img

def map_halfway(t, d):
    img, sun, gc = mapframe(t, k=0.24 + .04 * ease(min(1, t / d)), rot=t * .3)
    k = 0.24 + .04 * ease(min(1, t / d)); img = annulus(img, gc, 6520 / LY_PER_PX * k, 26090 / LY_PER_PX * k, (90, 220, 120), .35)
    u = ease(ramp(t, .2, 1.6)); x, y = lerp(sun[0], gc[0], .5 * u), lerp(sun[1], gc[1], .5 * u)
    img = earth_at(img, x, y, 40)
    return put(img, 'HALFWAY IN: SAFER?', x, y + 50, align='c', op=ramp(t, 1.2, 1.6), name='bebas', size=56, weight=None, color=(150, 255, 170))

def ozone(t, d):
    img = kb(still('iss066e086970_lrg.jpg'), t, d, 1.0, 1.12, (.5, .55), (.5, .5))
    put(img, 'THE OZONE LAYER', W / 2, 140, align='c', op=ramp(t, .2, .5), name='bebas', size=72, weight=None)
    if t > d * .55:   # the supernova's radiation: a flash and the thin layer dimming
        k = ramp(t, d * .55, d * .8); ov = np.full_like(img, (200, 220, 255)); img = cv2.addWeighted(img, 1 - .35 * math.sin(math.pi * min(1, k)), ov, .35 * math.sin(math.pi * min(1, k)), 0)
    return img

_e = {}
def eso1242c(part):
    if part not in _e:
        im = still('eso1242c.tif', 6000); h = im.shape[0]
        _e['ir'], _e['vis'] = (im[:h // 2], im[h // 2:]) if im.shape[0] > im.shape[1] else (im[:, :im.shape[1] // 2], im[:, im.shape[1] // 2:])
    return _e[part]

def wipe_ir(t, d):
    a = kb(eso1242c('vis'), t + 2, d + 4, 1.0, 1.15); b = kb(eso1242c('ir'), t + 2, d + 4, 1.0, 1.15)
    x = int(W * ease(ramp(t, .1, 1.2))); out = a.copy(); out[:, :x] = b[:, :x]
    if 0 < x < W: cv2.line(out, (x, 0), (x, H), (92, 196, 255), 4, cv2.LINE_AA)
    return out

@functools.lru_cache(1)
def eht():
    im = still('eso2208-eht-mwa.tif', 3000); pad = np.zeros((max(im.shape[0], int(im.shape[1] * 9 / 16)), max(im.shape[1], int(im.shape[0] * 16 / 9)), 3), np.uint8)
    y0, x0 = (pad.shape[0] - im.shape[0]) // 2, (pad.shape[1] - im.shape[1]) // 2; pad[y0:y0 + im.shape[0], x0:x0 + im.shape[1]] = im; return pad

# ------------------------------------------------------------------ per-frame composition
LAY = None
# ------------------------------------------------------------------ one colour grade for the whole film
@functools.lru_cache(maxsize=1)
def grade_tables():
    x = np.arange(256, dtype=np.float32) / 255
    s = x + .06 * np.sin(2 * np.pi * x) * (1 - x) * 0 + (x - .5) * .0                       # base
    s = np.clip(.5 + (x - .5) * 1.07 + .035 * np.sin(np.pi * (x - .5) * 2) * 0, 0, 1)        # gentle contrast
    s = np.clip(s ** 1.03, 0, 1)
    b = np.clip(s + .028 * (1 - x) ** 3, 0, 1)                                              # deep-blue shadows
    g = np.clip(s + .008 * (1 - x) ** 3, 0, 1)
    r = np.clip(s + .02 * x ** 2 * (1 - x) * 4 * .5, 0, 1)                                  # warm highlights
    lut = np.stack([b, g, r], 1)[None] * 255
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    v = 1 - .2 * np.clip((np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2)) - .55) / .9, 0, 1) ** 1.6
    vig = np.repeat(v[..., None], 3, 2)
    rng = np.random.default_rng(5); grains = [rng.normal(0, 3.2, (H // 2, W // 2)).astype(np.float32) for _ in range(6)]
    grains = [np.repeat(cv2.resize(g_, (W, H), interpolation=cv2.INTER_LINEAR)[..., None], 3, 2) for g_ in grains]
    return lut.astype(np.uint8), vig, grains

def grade(img, t):
    """Same look on every shot: gentle contrast, deep-blue shadows, warm highlights, soft highlight glow, vignette, fine grain."""
    lut, vig, grains = grade_tables()
    out = cv2.LUT(img, lut)
    sm = cv2.resize(out, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    hi = cv2.subtract(sm, np.full_like(sm, 170)); hi = cv2.GaussianBlur(hi, (0, 0), 5)
    out = cv2.addWeighted(out, 1.0, cv2.resize(hi, (W, H), interpolation=cv2.INTER_LINEAR), .45, 0)
    f = out.astype(np.float32) * vig + grains[int(t * FPS) % len(grains)]
    return np.clip(f, 0, 255).astype(np.uint8)

def cold_inserts():
    """Shots laid over the pre-rendered cold open: (start, end, fn(t, d), credit)."""
    a = word_t(3, 'quiet') - .1
    return [(a, a + 1.7, lambda t, d: clip('rooftop-gathering_pexels-32284758.mp4', t, start=1.5, zoom=1.3, zoom1=1.42, cx=.42, cy=.56), 'Pexels')]

def frame(t, S):
    global NOW; NOW = t
    if t < ls(9) - 0.0:
        f = int(t * FPS); p = f'{COLD}/f_{f:05d}.jpg'
        img = cv2.imread(p) if os.path.exists(p) else np.zeros((H, W, 3), np.uint8)
        cr = None
        for (a, b, fn, c) in cold_inserts():
            if a <= t < b:
                u = min(ramp(t, a, a + .25), 1 - ramp(t, b - .25, b)); img = blend(img, fn(t - a, b - a), u); cr = c
        img = overlays(grade(img, t), t, None, None, cold=True)
        return label(img, cr, 1.0, right=False) if cr else img
    cur = [s for s in S if s['a'] <= t < s['b']]
    if not cur: cur = [S[-1]]
    s = cur[0]; img = s['fn'](t - s['a'], s['b'] - s['a'])
    nxt = [n for n in S if n['a'] > s['a'] and abs(n['a'] - s['b']) < 1e-6]
    if nxt and t > s['b'] - s['xf']:   # crossfade into the next shot
        n = nxt[0]; u = (t - (s['b'] - s['xf'])) / s['xf']
        img = blend(img, n['fn'](0, n['b'] - n['a']), ease(u * .5))
    return overlays(grade(img, t), t, s['lab'], s['cr'], hud=s.get('hud', True))

def overlays(img, t, lab, cr, cold=False, hud=True):
    img = np.ascontiguousarray(img)
    if not cold:
        # counter + meter: from the Step 1 card to the end of the flight home (hidden during full-screen title cards)
        op = ramp(t, ls(9) + .2, ls(9) + .8) * (1 - ramp(t, ls(40) - .6, ls(40))) * (1.0 if hud else 0.0)
        if op > 0: counter(img, t, op); meter(img, t, op)
        img = step_cards(img, t)
        img = verdict(img, t)
        if ls(33) - .1 <= t < ls(34) - .1:
            img = K.question(img, 'WOULD IT SWALLOW US?', t - ls(33), y=880, accent=('SWALLOW',))
        if False:                                                         # replaced by the counter inside suns_mass()
            put(img, '4,300,000 × THE SUN', W / 2, 860, align='c', op=ramp(t, ls(32) + 2.4, ls(32) + 2.8) * (1 - ramp(t, ls(33) - .7, ls(33) - .3)), name='bebas', size=96, weight=None, color=(255, 214, 150))
        if ls(36) + .2 <= t < word_t(36, 'Webb sees') - .1:                     # say what the animation shows
            o = ramp(t, ls(36) + .2, ls(36) + .5) * (1 - ramp(t, word_t(36, 'Webb sees') - .4, word_t(36, 'Webb sees') - .1))
            put(img, 'A FLARE', W / 2, 800, align='c', op=o, name='bebas', size=100, weight=None, color=(255, 214, 150))
            put(img, "HOT GAS AROUND THE BLACK HOLE ERUPTS · ARTIST'S VIEW", W / 2, 925, align='c', op=o, size=34, weight=500, track=0.12)
        if word_t(36, 'Webb sees') + .3 <= t < word_t(36, 'five') + .3:
            put(img, '5–6 BIG FLARES A DAY', W / 2, 860, align='c', op=ramp(t, word_t(36, 'Webb sees') + .3, word_t(36, 'Webb sees') + .6), name='bebas', size=96, weight=None, color=(255, 214, 150))
        if ls(30) + 1.4 <= t < ls(31) - .2:
            put(img, '10 MILLION STARS · A BALL 6 LIGHT-YEARS WIDE', W / 2, 880, align='c', op=ramp(t, ls(30) + 1.4, ls(30) + 1.8) * (1 - ramp(t, ls(31) - .6, ls(31) - .2)), name='bebas', size=64, weight=None)
        img = label(img, lab, 1.0)
        if cr: img = put(img, cr, 48, H - 58, op=.8, size=20, weight=400, track=0.04, color=(205, 205, 212))
    img = checklist(img, t)
    if cold and t < ls(1) - .1:                                             # 'night would never come': the clock runs, the sky stays ablaze
        o = ramp(t, .15, .45) * (1 - ramp(t, ls(1) - .5, ls(1) - .1)); u = ramp(t, .3, ls(1) - .4); u = u ** 1.6
        mins = int(20 * 60 + u * 8 * 60) // 5 * 5; hh, mm = (mins // 60) % 24, mins % 60
        stamp = f'{(hh - 1) % 12 + 1}:{mm:02d} {"PM" if hh >= 12 else "AM"}'
        put(img, stamp, W - 70, 60, align='r', op=o, name='bebas', size=84, weight=None, color=(255, 236, 205))
        put(img, 'AND STILL NO NIGHT' if u > .55 else 'TONIGHT', W - 72, 158, align='r', op=o, size=26, weight=500, track=0.24, color=(150, 214, 255) if u > .55 else (220, 220, 228))
    tt = T['title']
    if cold and tt + .6 <= t < ls(9) - .2:                                    # brand sting inside the title card: no extra seconds
        o = ramp(t, tt + .6, tt + 1.1) * (1 - ramp(t, ls(9) - .7, ls(9) - .2)); sw = ramp(t, tt + .6, tt + 1.8)
        ov = img.copy(); cv2.line(ov, (int(W / 2 - 330), 772), (int(W / 2 - 330 + 180 * sw), 772), (150, 214, 255), 2, cv2.LINE_AA)
        cv2.line(ov, (int(W / 2 + 330), 772), (int(W / 2 + 330 - 180 * sw), 772), (150, 214, 255), 2, cv2.LINE_AA)
        img = cv2.addWeighted(ov, o, img, 1 - o, 0)
        put(img, 'GAHANARKA', W / 2, 752, align='c', op=o, name='bebas', size=46, weight=None, track=0.42, color=(150, 214, 255))
    return img

def main():
    global T, L, LAY
    T = json.load(open(sys.argv[1])); L = {x['i']: x for x in T['lines']}; out = sys.argv[2]
    a = float(sys.argv[sys.argv.index('--from') + 1]) if '--from' in sys.argv else 0.0
    b = float(sys.argv[sys.argv.index('--to') + 1]) if '--to' in sys.argv else T['total']
    stills = '--stills' in sys.argv
    if '--flight-durations' in sys.argv: print(json.dumps({k: round(v, 2) for k, v in flight_durations().items()})); return
    if '--flight-durations' in sys.argv: print(json.dumps({k: round(v, 2) for k, v in flight_durations().items()})); return
    LAY = dict(real=LY.real_sky(), centre=LY.centre_sky(), roof=LY.rooftop_wide())
    S = shots()
    if stills:
        os.makedirs(out, exist_ok=True)
        for v in sys.argv[sys.argv.index('--stills') + 1].split(','):
            cv2.imwrite(f'{out}/s_{float(v):07.2f}.jpg', frame(float(v), S), [cv2.IMWRITE_JPEG_QUALITY, 90])
        return
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    n0, n1 = int(round(a * FPS)), int(round(b * FPS))
    for f in range(n0, n1):
        ff.stdin.write(frame(f / FPS, S).tobytes())
        if (f - n0) % 150 == 0: print('frame', f, '/', n1, flush=True)
    ff.stdin.close(); ff.wait(); print('wrote', out)

if __name__ == '__main__':
    main()
