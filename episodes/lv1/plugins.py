"""Long video 1 ("What If Earth Moved to the Center of the Milky Way?"): the video's own shot functions.

Everything generic (stills, clips, flights, text, devices, grade, timing) comes from the toolkit (scripts/longform);
this file only holds pictures that belong to this story: the 2.5D galaxy maps, the 4.3-million-Suns counter, the
flare clock, the 60-light-year zone, the rooftop skies, ... Each shot function is fn(t, d, **args) -> BGR frame,
t = seconds into the shot, d = shot length; episodes/lv1/spec.json says which one runs when.
"""
import os, sys, json, math, functools, numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, os.path.join(ROOT, 'scripts', 'lv1'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'realsky'))
from longform import api
from longform.api import (W, H, FPS, LAY, FD, still, kb, clip, fr_zoom, darken, blend, flight, put, ls, le, word_t,
                          ramp, ease, lerp)
import coldopen as CO          # long video 1 cold open: galaxy map renderer, Earth sprite, clip/still helpers
import layers as LY            # long video 1 picture layers: real sky, illustrated centre sky, rooftop silhouette

LY_PER_PX = 27000 / 1390.0
NSUN = 4_300_000
LAGP = 'eso1403a-4k.png'       # Lagoon Nebula (ESO/VPHAS+, CC BY 4.0), 4K
_bg = {}; _and = {}; _e = {}


def setup(film):
    """Called once when the film loads: the static picture layers (cached on disk by layers.py)."""
    LAY.update(real=LY.real_sky(), centre=LY.centre_sky(), roof=LY.rooftop_wide())


# ------------------------------------------------------------------ small wrappers used by the spec
def co_clip(t, d, name, start=0.0, dark=None):
    """A clip through the cold open's reader (it removes NASA's burned-in labels), optionally darkened."""
    f = CO.clip_frame(name, t, '', start=start)
    return darken(f, dark) if dark is not None else f


def co_kenburns(t, d, name, extra, z0, z1, c0, c1):
    return CO.kenburns(CO.still(name, ''), t, d + extra, z0, z1, c0, c1)


def step4_arrival(t, d, te0):
    """Step 4 flight with Earth gliding in from te0 (shot-relative)."""
    return earth_arrives(flight('step4', t), t - te0, d - te0)


# ------------------------------------------------------------------ shot functions (ported from scripts/lv1/cut.py)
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
    if api.DEFER is not None: api.DEFER.append(('earth', x, y, d, glow)); return img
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
    api.set_defer([]); img = fn(t, d); calls = api.set_defer(None)
    th = 36 + 5 * math.sin(2 * math.pi * api.NOW / 24); Hm = tilt_h(th)
    out = cv2.warpPerspective(img, Hm, (W, H), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0))
    out = np.maximum(out, dark_sky())
    for k, (xs, ys, bs) in enumerate(fg_stars()):                       # near stars: parallax, larger and faster per layer
        sp = (k + 1) * 14; r = k + 1; ov = np.zeros_like(out)
        for x, y, b in zip(xs, ys, bs):
            xx = (x - api.NOW * sp) % (W + 1200) - 600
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
    else: img = darken(kb(flight('step4', FD['step4'] - .4), t, d, 1.0, 1.18), .36)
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

def sky_filling(t, d):
    """Our rooftop sky with the illustrated extra stars fading in: "the night sky starts to fill up"."""
    s_ = lerp(1.0, 1.05, ease(min(1, t / d)))
    a = CO.warp(LAY['real'], s_, 960, 520); b = CO.warp(LAY['centre'], s_, 960, 520)
    img = cv2.addWeighted(a, 1, b, .75 * ease(ramp(t, .2, d * .7)), 0)
    return LY.over(img, cv2.warpAffine(LAY['roof'], CO.crop2x(LAY['roof'], s_, 960, 520), (W, H), flags=cv2.INTER_LINEAR))

def andromeda_sky(t, d):
    if 'img' not in _and:
        _and['img'] = cv2.imread(f'{LY.CACHE}/andromeda-sky.png'); _and['pos'] = json.load(open(f'{LY.CACHE}/andromeda-sky.json'))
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


def eso1242c_kb(t, d, part, z0, z1):
    return kb(eso1242c(part), t, d, z0, z1)


def eht_kb(t, d, z0, z1):
    return kb(eht(), t, d, z0, z1)


# ------------------------------------------------------------------ story-specific sound
FLARES = [0.09, 0.27, 0.41, 0.58, 0.77, 0.9]     # where the big flares fall on the 24-hour dial (flare_clock)


def flare_clock_sfx(ctx):
    """The 24-hour flare clock (3:48): a clock ticks under the dial, and a soft crack lands as the hand passes each flare."""
    c0 = ctx.at('W36:five+0.4'); c1 = ctx.at('L37')
    tick = ctx.fade(ctx.load(rpath_sfx('clock-ticking'), c1 - c0 + .3, 0.5), .1, .4)
    ctx.place(ctx.sfx, tick, c0, -17)
    d = c1 - c0; uu = np.linspace(0, 1, 2001); ee = uu * uu * (3 - 2 * uu)
    for f in FLARES:
        tf = c0 + .15 + float(np.interp(f, ee, uu)) * (d - .6); ctx.place(ctx.sfx, ctx.samples['crack'][:int(1.2 * ctx.sr)], tf, -24)


def rpath_sfx(name): return os.path.join(ROOT, 'assets', 'sfx', f'{name}.mp3')
