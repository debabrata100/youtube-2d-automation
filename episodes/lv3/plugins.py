"""Long video 3 (an asteroid hits our Moon): shot functions and the size-bar overlay.

Shot functions: fn(t, d, **args) -> BGR uint8 frame (t = seconds into the shot, d = its length).
The Moon is our globe (moonlib: NASA photos or NASA's CGI Moon Kit wrapped on a sphere). Skies over the rooftop are
the real sky kit (Yale Bright Star Catalogue). Real NASA files that are not on disk yet are drawn as a clearly
labelled placeholder by `real` / `real_still`, so the film always builds and the gaps are obvious in review."""
import os, sys, math, functools, numpy as np, cv2, cairocffi as cairo

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, os.path.join(ROOT, 'scripts', 'realsky'))
from longform import api as A
from longform.api import W, H, put, ramp, ease, lerp
import moonlib as M
import sky as RS, roof as RF, overlays as OV

AMBER = (255, 196, 92); PEACH = (255, 214, 150); ICE = (150, 214, 255); WHITE = (255, 255, 255); GREY = (215, 215, 222)
G1 = (1.0, 0.84, 0.59); W1 = (1, 1, 1); I1 = (0.59, 0.84, 1.0); R1 = (1.0, 0.45, 0.32)
FLASH_SITE = (-24.33, 20.71)                 # 17 Mar 2013 flash, Mare Imbrium (lon, lat)
TYCHO = (-11.36, -43.31); GB = (102.8, 35.9); SPA = (-169.0, -53.0); CE6 = (-153.98, -41.64)


def eo(x): return 1 - (1 - min(max(x, 0.0), 1.0)) ** 3
def eio(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)


def asset_path(name):
    for d in ('assets/nasa/lv3', 'assets/footage/lv3', 'assets/nasa', 'assets/nasa/moon-photos'):
        p = os.path.join(ROOT, d, name)
        if os.path.exists(p): return p
    return None


def draw(img, fn):
    bgra, s, c = OV.surface(img); fn(c); s.flush(); return np.ascontiguousarray(bgra[..., :3])


def txt(c, s, x, y, size, col=W1, a=1.0, align='c', font='Oswald', bold=False):
    if a <= 0: return
    c.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size); xb, _, ew, _, _, _ = c.text_extents(s)
    x0 = x - ew / 2 - xb if align == 'c' else (x - ew - xb if align == 'r' else x)
    c.set_source_rgba(0, 0, 0, .55 * a); c.move_to(x0 + 2, y + 2); c.show_text(s)
    c.set_source_rgba(*col, a); c.move_to(x0, y); c.show_text(s)


def ring(c, x, y, r, a, prog=1.0, col=G1, lw=4):
    if a <= 0: return
    c.new_path(); c.set_source_rgba(*col, .18 * a); c.set_line_width(lw * 3.5)
    c.arc(x, y, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * prog); c.stroke()
    c.new_path(); c.set_source_rgba(*col, a); c.set_line_width(lw)
    c.arc(x, y, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * prog); c.stroke(); c.new_path()


def pill(c, s, x, y, size, col=G1, a=1.0):
    if a <= 0: return
    c.select_font_face('Oswald', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size); xb, _, ew, _, _, _ = c.text_extents(s)
    pw, ph = ew + size * 1.1, size * 1.55
    c.set_source_rgba(0.02, 0.02, 0.04, .72 * a); OV.rounded = None
    c.new_path(); r = ph / 2; x0, y0 = x - pw / 2, y - ph / 2
    c.arc(x0 + r, y0 + r, r, math.pi / 2, 3 * math.pi / 2); c.arc(x0 + pw - r, y0 + r, r, -math.pi / 2, math.pi / 2); c.close_path(); c.fill()
    c.set_source_rgba(*col, .9 * a); c.set_line_width(2)
    c.arc(x0 + r, y0 + r, r, math.pi / 2, 3 * math.pi / 2); c.arc(x0 + pw - r, y0 + r, r, -math.pi / 2, math.pi / 2); c.close_path(); c.stroke()
    c.set_source_rgba(*col, a); c.move_to(x - ew / 2 - xb, y + size * .36); c.show_text(s)


def add_glow(img, x, y, r, col=(255, 250, 235), k=1.0):
    """Additive soft glow (BGR col) centred at (x, y)."""
    if k <= 0 or r <= 0: return img
    R = int(r * 10) + 2; x0, y0 = int(x) - R, int(y) - R
    yy, xx = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32)
    g = np.exp(-(xx * xx + yy * yy) / (2 * r * r)) + 0.35 * np.exp(-(xx * xx + yy * yy) / (2 * (r * 3) ** 2))
    g = (g * k)[..., None] * np.array(col[::-1], np.float32)[None, None]
    a0, a1, b0, b1 = max(0, y0), min(H, y0 + 2 * R + 1), max(0, x0), min(W, x0 + 2 * R + 1)
    if a1 <= a0 or b1 <= b0: return img
    sub = img[a0:a1, b0:b1].astype(np.float32) + g[a0 - y0:a1 - y0, b0 - x0:b1 - x0]
    img[a0:a1, b0:b1] = np.clip(sub, 0, 255).astype(np.uint8); return img


@functools.lru_cache(4)
def stars(seed=3, n=2600):
    rng = np.random.default_rng(seed); img = np.zeros((H, W, 3), np.float32)
    xs, ys = rng.uniform(0, W, n), rng.uniform(0, H, n); m = rng.exponential(1.0, n)
    for x, y, b in zip(xs, ys, m):
        v = min(1.0, 0.08 + 0.22 * b); col = np.array([1.0, 0.96, 0.9]) if b < 2 else np.array([0.9, 0.95, 1.0])
        cv2.circle(img, (int(x), int(y)), 1 if b < 2.6 else 2, (col * v).tolist(), -1, cv2.LINE_AA)
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)


def moon(t, d, R0=380, R1=420, c0=(960, 540), c1=None, lon0=0.0, lat0=0.0, lon1=None, lat1=None, phase=0.0, tilt=0.0, phase1=None,
         flashes=(), marks=(), sparks=0, star=True, gain=1.3, earthshine=0.06, shiver=None, roll=0.0):
    """General Moon shot: zoom R0->R1, pan c0->c1, turn lon0->lon1. flashes: [lon, lat, t0, size, dur].
    marks: [lon, lat, t0, radius_px, text]. sparks: tiny random daily flashes per second."""
    u = eio(t / max(d, 1e-3)); c1 = c1 or c0
    R = lerp(R0, R1, u); cx, cy = lerp(c0[0], c1[0], u), lerp(c0[1], c1[1], u)
    lo = lerp(lon0, lon0 if lon1 is None else lon1, u); la = lerp(lat0, lat0 if lat1 is None else lat1, u)
    if shiver: a, b, amp = shiver; k = amp * math.exp(-max(0, t - a) * 1.4) * (a <= t < b); cx += k * math.sin(t * 61); cy += k * math.cos(t * 47)
    ph = lerp(phase, phase if phase1 is None else phase1, u)
    bg = stars() if star else None
    img = M.render(W, H, cx, cy, R, lo, la, M.sun_phase(ph, tilt), roll=roll, earthshine=earthshine, gain=gain, bg=bg)
    for f in flashes:
        flon, flat, t0, size = f[:4]; dur = f[4] if len(f) > 4 else 1.0
        if t0 <= t < t0 + dur * 3:
            x, y, vis = M.project(flon, flat, cx, cy, R, lo, la, roll)
            if vis:
                k = math.exp(-max(0, t - t0) / dur * 2.2) * min(1, (t - t0) / .06 + .05)
                img = add_glow(img, x, y, size, k=1.6 * k)
    if sparks:
        rng = np.random.default_rng(int(t * 30) // 3)
        for _ in range(rng.poisson(sparks * 0.1)):
            v = rng.normal(size=3); v /= np.linalg.norm(v); v[2] = abs(v[2])
            img = add_glow(img, cx + v[0] * R * .97, cy - v[1] * R * .97, 2.5, k=1.2)
    if marks:
        def fn(c):
            for m in marks:
                mlon, mlat, t0, rad, label = m[:5]
                if t < t0: continue
                x, y, vis = M.project(mlon, mlat, cx, cy, R, lo, la, roll)
                a = ramp(t, t0, t0 + .4); rr = rad * R / 400
                ring(c, x, y, rr, a, prog=eo((t - t0) / .6))
                if label: txt(c, label, x, y - rr - 18, 36, G1, a)
        img = draw(img, fn)
    return img


# ------------------------------------------------------------------ real NASA files (or a clear placeholder)
def _placeholder(t, d, what, base=None):
    img = base if base is not None else (stars() // 3)
    def fn(c):
        c.set_source_rgba(1, .55, .2, .9); c.set_line_width(4); c.set_dash([18, 12]); c.rectangle(120, 160, W - 240, H - 330); c.stroke(); c.set_dash([])
        txt(c, 'PLACEHOLDER', W / 2, H / 2 - 30, 64, (1, .65, .3), 1, bold=True)
        txt(c, what, W / 2, H / 2 + 40, 34, W1, .95)
        txt(c, 'save the NASA file to Downloads and this shot fills itself', W / 2, H / 2 + 92, 24, GREY and (0.85, 0.85, 0.88), .85)
    return draw(img.copy(), fn)


@functools.lru_cache(6)
def _frames(name, maxf=900):
    p = asset_path(name)
    if not p: return None
    cap = cv2.VideoCapture(p); fr = []; fps = cap.get(cv2.CAP_PROP_FPS) or 30
    while len(fr) < maxf:
        ok, f = cap.read()
        if not ok: break
        fr.append(cv2.resize(f, (W, H), interpolation=cv2.INTER_AREA) if f.shape[1] != W else f)
    return fr, fps


def real(t, d, name, what, start=0.0, speed=1.0, zoom=(1.0, 1.0), cx=.5, cy=.5, hold=None, ring_at=None, fallback=None, fargs=None):
    """A NASA video file if present; otherwise the fallback shot (if given) under a PLACEHOLDER frame."""
    F = _frames(name)
    if F is None:
        base = globals()[fallback](t, d, **(fargs or {})) if fallback else None
        return _placeholder(t, d, what, base)
    fr, fps = F; tt = start + (hold if hold is not None and t > hold else t) * speed
    img = fr[min(len(fr) - 1, int(tt * fps))]
    z = lerp(zoom[0], zoom[1], eio(t / max(d, 1e-3)))
    if abs(z - 1) > 1e-3:
        img = cv2.warpAffine(img, np.float32([[z, 0, (1 - z) * W * cx], [0, z, (1 - z) * H * cy]]), (W, H), flags=cv2.INTER_LINEAR)
    if ring_at:
        x, y, r, t0 = ring_at
        img = draw(img.copy(), lambda c: ring(c, x, y, r, ramp(t, t0, t0 + .3), prog=eo((t - t0) / .5)))
    return img


@functools.lru_cache(8)
def _still(name):
    p = asset_path(name)
    if not p: return None
    im = cv2.imread(p, cv2.IMREAD_COLOR); return im


def real_still(t, d, names, what, layout='pair', captions=('BEFORE', 'AFTER'), z=(1.0, 1.08), fallback=None, fargs=None):
    ims = [_still(n) for n in names]
    if any(i is None for i in ims):
        base = globals()[fallback](t, d, **(fargs or {})) if fallback else None
        return _placeholder(t, d, what, base)
    img = np.zeros((H, W, 3), np.uint8); zz = lerp(z[0], z[1], eio(t / d))
    if layout == 'pair':
        side = 760
        for k, im in enumerate(ims[:2]):
            s = cv2.resize(im, (side, side), interpolation=cv2.INTER_AREA)
            s = cv2.warpAffine(s, np.float32([[zz, 0, (1 - zz) * side / 2], [0, zz, (1 - zz) * side / 2]]), (side, side))
            x0 = 160 + k * (side + 80); y0 = 150
            if k == 1 and t < 1.2: s = (s.astype(np.float32) * ramp(t, .2, 1.0)).astype(np.uint8)
            img[y0:y0 + side, x0:x0 + side] = s
        def fn(c):
            for k, cap in enumerate(captions): txt(c, cap, 160 + k * 840 + 380, 140, 40, G1, 1)
            if t > 1.6:
                ring(c, 160 + 840 + 380, 150 + 380, 70, ramp(t, 1.6, 2.0), prog=eo((t - 1.6) / .6))
        img = draw(img, fn)
    else:
        img = A.kb(ims[0], t, d, z[0], z[1])
    return img


# ------------------------------------------------------------------ cold open
def flash_sim(t, d, tflash=0.6):
    """Our stand-in for NASA's monochrome telescope view: the Moon's dark limb, grainy, with a brief flash."""
    img = M.render(W, H, 1500, 540, 1250, 0, 0, M.sun_phase(118, 0), earthshine=0.10, gain=1.2, bg=None)
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    rng = np.random.default_rng(int(t * 10)); g = np.clip(g.astype(np.float32) + rng.normal(0, 7, g.shape), 0, 255).astype(np.uint8)
    img = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)
    x, y, _ = M.project(*FLASH_SITE, 1500, 540, 1250)
    k = math.exp(-max(0, t - tflash) * 1.6) if t >= tflash else 0
    return add_glow(img, x, y, 7, (255, 255, 255), 2.2 * k)


def yr4_plot(t, d, mode='cloud', t_shrink=0.0):
    """Illustration: the Moon's orbit around Earth, where the Moon will be on 22 Dec 2032, and YR4's possible positions.
    mode 'cloud': the 2025 uncertainty cloud crossing the Moon (4%); 'miss': it shrinks to one point 21,200 km away."""
    img = (stars().astype(np.float32) * .5).astype(np.uint8)
    ex, ey = 640, 600; orb = 470
    def fn(c):
        c.set_source_rgba(.6, .75, 1, .35); c.set_line_width(2); c.set_dash([10, 10]); c.arc(ex, ey, orb, 0, 2 * math.pi); c.stroke(); c.set_dash([])
        txt(c, 'EARTH', ex, ey + 70, 26, I1, .9); txt(c, "THE MOON'S ORBIT", ex - 300, ey - 360, 22, I1, .7)
    img = draw(img, fn)
    img = add_glow(img, ex, ey, 14, (120, 170, 255), 1.0); cv2.circle(img, (ex, ey), 26, (230, 160, 70), -1, cv2.LINE_AA)
    mx, my = ex + orb * math.cos(math.radians(-18)), ey + orb * math.sin(math.radians(-18))
    img = M.render(W, H, mx, my, 22, 0, 0, M.sun_phase(60), bg=img, gain=1.4)
    rng = np.random.default_rng(5); N = 900
    along = rng.normal(0, 1, N); across = rng.normal(0, 1, N)
    dirv = np.array([-0.35, -0.94]); perp = np.array([0.94, -0.35])
    s = 1.0 if mode == 'cloud' else max(0.0, 1 - eo((t - t_shrink) / 2.2))
    miss = np.array([mx, my]) + perp * 85
    pts = miss[None] + (along[:, None] * dirv[None] * 260 + across[:, None] * perp[None] * 60) * s
    if mode == 'cloud': pts = np.array([mx, my])[None] + along[:, None] * dirv[None] * 260 + across[:, None] * perp[None] * 60
    ov = img.copy()
    for (x, y) in pts: cv2.circle(ov, (int(x), int(y)), 2, (70, 90, 255), -1, cv2.LINE_AA)
    img = cv2.addWeighted(ov, .85, img, .15, 0)
    if mode == 'miss' and s < 0.05: cv2.circle(img, (int(miss[0]), int(miss[1])), 5, (90, 110, 255), -1, cv2.LINE_AA)
    def fn2(c):
        if mode == 'cloud':
            pill(c, '4% CHANCE OF HITTING THE MOON (JUNE 2025)', 1350, 230, 30, R1, ramp(t, .6, 1.0))
            txt(c, 'RED DOTS: WHERE 2024 YR4 COULD BE ON 22 DEC 2032', 1350, 300, 24, W1, ramp(t, 1.0, 1.4))
        else:
            a = ramp(t, t_shrink + 2.0, t_shrink + 2.4)
            pill(c, 'IT MISSES · NASA, 5 MARCH 2026', 1350, 230, 32, (0.55, 1, 0.6), a)
            txt(c, 'PASSES ABOUT 21,200 KM FROM THE MOON', 1350, 300, 26, W1, a)
            txt(c, 'MEASURED WITH THE WEBB TELESCOPE, FEB 2026', 1350, 345, 22, GREY and (.85, .85, .88), a)
            if a > 0:
                c.set_source_rgba(.55, 1, .6, .8 * a); c.set_line_width(2); c.move_to(mx, my); c.line_to(*miss); c.stroke()
                txt(c, '21,200 KM', (mx + miss[0]) / 2 + 70, (my + miss[1]) / 2, 22, (.55, 1, .6), a, align='l')
        txt(c, 'MOON', mx, my + 50, 22, W1, .85)
    img = draw(img, fn2)
    z = 1.0 + 0.05 * eio(t / max(d, 1e-3))
    return cv2.warpAffine(img, np.float32([[z, 0, (1 - z) * 960], [0, z, (1 - z) * 540]]), (W, H), flags=cv2.INTER_LINEAR)


@functools.lru_cache(8)
def roof_sky(kind='east', w=W, h=H):
    """Real evening sky over the rooftop (Yale BSC), landscape. Returns float sky u8 and the rooftop BGRA."""
    pl = RS.PLACES['kolkata']                           # geometry only; no place is named on screen
    jd, lst = RS.when(pl, 2026, 12, 20, 20.0 if kind != 'dusk' else 18.3)
    az, alt = {'east': (110, 22), 'south': (180, 24), 'west': (250, 10), 'dusk': (245, 8)}[kind]
    cam = RS.Cam(az, alt, 62, w, h, pl.lat, lst)
    img, _ = RS.render_sky(cam, RS.load_catalog()[0], mag_limit=5.6, mw_gain=0.35, glow_city=0.3)
    sky = np.clip(img * 255, 0, 255).astype(np.uint8)
    if kind == 'dusk':
        g = np.linspace(0, 1, h)[:, None, None]
        tint = (np.array([60, 110, 200]) * g ** 2.2 + np.array([60, 30, 25]) * (1 - g)).astype(np.float32)
        sky = np.clip(sky.astype(np.float32) * .55 + tint, 0, 255).astype(np.uint8)
    roof = RF.rooftop(w, int(h * 1.0), int(h * 0.80))
    return sky, roof, cam


def roof(t, d, kind='east', mx=1240, my=330, mR=70, phase=20.0, tilt=10.0, z=(1.0, 1.04), q=None, meteors=0.0, radiant=None,
         flash=None, sirius=False, haze=0.0, newcrater=None, storm=None, years=None, spark=None, pills=None, empty=False, lowmoon=False,
         redstar=None, nextcard=None, noroof=False):
    """The rooftop under the Moon (real sky). Optional: questions, meteor shower, a flash on the Moon, Sirius for comparison,
    heat haze, a new rayed crater, a storm meter, a year counter, a red star at dusk, an empty frame."""
    sky, rf, cam = roof_sky(kind)
    img = sky.copy()
    if not empty:
        img = M.render(W, H, mx, my, mR, 0, 0, M.sun_phase(phase, tilt), earthshine=0.07, gain=1.35, bg=img)
        img = add_glow(img, mx, my, mR * .9, (200, 205, 215), 0.10 if phase < 60 else 0.03)
        if newcrater is not None:
            tc = newcrater
            if t >= tc:
                x, y, _ = M.project(-30, 15, mx, my, mR); k = math.exp(-(t - tc) * 1.3)
                img = add_glow(img, x, y, 6 + 10 * k, (255, 250, 235), 2.0 * k + .25)
                a = ramp(t, tc + .3, tc + 1.6)
                if a > 0:
                    def fr(c):
                        c.set_source_rgba(1, 1, .97, .55 * a); c.set_line_width(1.6)
                        for j in range(16):
                            ang = j / 16 * 2 * math.pi + .2 * math.sin(j * 3.1); L = mR * (.35 + .4 * ((j * 7) % 5) / 5) * a
                            c.move_to(x, y); c.line_to(x + L * math.cos(ang), y + L * math.sin(ang)); c.stroke()
                    img = draw(img, fr)
        if flash is not None:
            tf, dur = flash
            if tf <= t < tf + dur:
                x, y, _ = M.project(20, -15, mx, my, mR)
                k = ramp(t, tf, tf + .15) * (1 - ramp(t, tf + dur - 1.0, tf + dur))
                img = add_glow(img, x, y, 5, (255, 255, 250), 3.0 * k)
        if spark is not None and spark <= t < spark + 1.2:
            x, y, _ = M.project(35, 25, mx, my, mR); img = add_glow(img, x, y, 2.5, k=1.4 * math.exp(-(t - spark) * 3))
    if sirius:
        sx, sy = 520, 360; img = add_glow(img, sx, sy, 3.2, (230, 240, 255), 1.1)
    rate = meteors
    if storm is not None: rate = meteors * (1 + 3 * eo((t - storm) / 3)) if t > storm else meteors
    if rate > 0:
        rx, ry = radiant or (mx, my); ov = np.zeros_like(img)
        rng = np.random.default_rng(11)
        n = int(rate * max(d, 1) * 1.6) + 4
        births = rng.uniform(-0.8, max(d, 1), n); ang = rng.uniform(0, 2 * math.pi, n); r0 = rng.uniform(30, 420, n); spd = rng.uniform(500, 1100, n)
        bright = rng.uniform(.4, 1.0, n)
        for b, a_, r_, s_, br in zip(births, ang, r0, spd, bright):
            age = t - b
            if not (0 <= age < .7): continue
            if storm is not None and b > storm and rng.uniform() > min(1, rate / max(meteors, 1e-3) / 4): pass
            hx, hy = rx + math.cos(a_) * (r_ + s_ * age), ry + math.sin(a_) * (r_ + s_ * age)
            tl = min(age, .25) * s_
            tx, ty = hx - math.cos(a_) * tl, hy - math.sin(a_) * tl
            fade = (1 - age / .7) * br
            cv2.line(ov, (int(tx), int(ty)), (int(hx), int(hy)), (int(235 * fade), int(245 * fade), int(255 * fade)), 2, cv2.LINE_AA)
        blur = cv2.GaussianBlur(ov, (0, 0), 3)
        img = cv2.add(img, cv2.add(ov, blur))
    if redstar is not None:
        x, y, t0 = redstar; img = add_glow(img, x, y, 3.0, (255, 150, 80), 1.3 * ramp(t, t0, t0 + 1.5))
    if not noroof: img = RF.over(img, rf)
    if haze > 0:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        dx = haze * np.sin(yy / 9.0 + t * 7) * np.sin(xx / 37.0 + t * 3); dy = haze * .6 * np.sin(xx / 11.0 + t * 6)
        img = cv2.remap(img, xx + dx, yy + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    zz = lerp(z[0], z[1], eio(t / max(d, 1e-3)))
    if abs(zz - 1) > 1e-3:
        fx, fy = (mx, my)
        img = cv2.warpAffine(img, np.float32([[zz, 0, (1 - zz) * fx], [0, zz, (1 - zz) * fy]]), (W, H), flags=cv2.INTER_LINEAR)
    def fn(c):
        if q:
            for k, (s, tq) in enumerate(q): pill(c, s, W / 2, 170 + k * 90, 40, G1, ramp(t, tq, tq + .35))
        if pills:
            for k, (s, tq) in enumerate(pills): pill(c, s, W / 2, 170 + k * 84, 34, W1, ramp(t, tq, tq + .35))
        if sirius:
            txt(c, 'SIRIUS · BRIGHTEST STAR', 520, 330, 22, (0.85, 0.9, 1), ramp(t, .5, 1.0))
        if storm is not None:
            a = ramp(t, storm, storm + .4); lv = eo((t - storm) / 3)
            txt(c, 'FIREBALLS', 1600, 120, 22, W1, a); c.set_source_rgba(1, 1, 1, .25 * a); c.rectangle(1460, 140, 280, 16); c.fill()
            c.set_source_rgba(*R1, .9 * a); c.rectangle(1460, 140, 280 * lv, 16); c.fill()
        if years is not None:
            t0, label = years; a = ramp(t, t0, t0 + .4); n = int(10 ** (eo((t - t0) / 5) * 4))
            txt(c, f'{n:,} YEARS LATER', 1600, 130, 40, G1, a, bold=True); txt(c, label, 1600, 175, 24, W1, a)
        if nextcard:
            t0 = nextcard; a = ramp(t, t0, t0 + .5)
            txt(c, 'NEXT: HOW OUR SUN DIES', W / 2, 200, 56, G1, a, bold=True)
    return draw(img, fn)


def six_slots(t, d):
    img = moon(t, d, R0=300, R1=330, phase=35, tilt=10)
    def fn(c):
        for k in range(6):
            x = 560 + k * 160; a = ramp(t, .2 + k * .18, .5 + k * .18); yy = 920
            c.set_source_rgba(1, .84, .59, .9 * a); c.set_line_width(3); c.new_path(); c.arc(x, yy, 26, 0, 2 * math.pi); c.stroke(); c.new_path()
            txt(c, str(k + 1), x, yy + 12, 30, G1, a, bold=True)
    return draw(img, fn)


def theia(t, d, start=0.0, quick=False, stage='hit', label_young=False):
    """Illustration of the giant impact: a Mars-sized world strikes the young Earth; debris spreads and gathers into the Moon."""
    T = t + start
    img = (stars(7).astype(np.float32) * .6).astype(np.uint8)
    ex, ey, ER = 900, 560, 300
    tx = lerp(1900, ex + ER * .95, eio(min(T / 3.0, 1))); ty = lerp(200, ey - ER * .35, eio(min(T / 3.0, 1)))
    hit = T >= 3.0; h = max(0.0, T - 3.0)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    def sphere(cx, cy, r, base, hot=0.0, light=(-.6, .4, .7)):
        X = (xx - cx) / r; Y = -(yy - cy) / r; rr = X * X + Y * Y; m = rr < 1; Z = np.sqrt(np.clip(1 - rr, 0, 1))
        L = np.array(light); L = L / np.linalg.norm(L); nd = np.clip(X * L[0] + Y * L[1] + Z * L[2], 0, 1)
        n = (np.sin(X * 3.1 + Y * 1.7 + 1.3) * np.sin(Y * 2.3 - X * 1.1) * .5 + .5) ** 1.5
        col = np.array(base, np.float32)[None, None] * (0.25 + .85 * nd)[..., None] * (0.85 + .3 * n)[..., None]
        lava = np.array([40, 120, 255], np.float32)[None, None] * (hot * (0.4 + .6 * n))[..., None]
        return m, col + lava
    out = img.astype(np.float32)
    hot = min(1.0, h / 1.5) if hit else 0.1
    m, col = sphere(ex, ey, ER, (70, 80, 110), hot); out[m] = col[m]
    if not hit or h < .6:
        r2 = 150 * (1 - min(1, h / .6)) if hit else 150
        if r2 > 4: m2, c2 = sphere(tx, ty, r2, (90, 110, 150), .2); out[m2] = c2[m2]
    out = np.clip(out, 0, 255).astype(np.uint8)
    if hit:
        rng = np.random.default_rng(2); N = 2500
        a = rng.uniform(-.6, 2.2, N); sp = rng.uniform(80, 520, N); ro = rng.uniform(.4, 1.0, N)
        gather = min(1.0, max(0.0, (h - 3.0) / 4.0))
        ov = np.zeros_like(out)
        for ai, si, oi in zip(a, sp, ro):
            rr = ER * 1.02 + si * min(h, 2.5) * .55
            ang = ai + h * .18 * (400 / rr)
            px, py = ex + rr * math.cos(ang), ey - rr * math.sin(ang) * .42
            mxp, myp = ex + ER * 2.2 * math.cos(h * .12), ey - ER * 2.2 * .42 * math.sin(h * .12)
            px, py = lerp(px, mxp, gather * oi), lerp(py, myp, gather * oi)
            br = 1 - .6 * gather
            cv2.circle(ov, (int(px), int(py)), 2, (int(60 * br), int(150 * br), int(255 * br)), -1, cv2.LINE_AA)
        out = cv2.add(out, cv2.add(ov, cv2.GaussianBlur(ov, (0, 0), 4)))
        if h < 1.2: out = add_glow(out, ex + ER * .8, ey - ER * .3, 60, (255, 200, 140), 2.5 * (1 - h / 1.2))
        if gather > .6:
            k = (gather - .6) / .4; mxp, myp = ex + ER * 2.2 * math.cos(h * .12), ey - ER * 2.2 * .42 * math.sin(h * .12)
            out = add_glow(out, mxp, myp, 22 * k, (150, 200, 255), 1.0 * k)
    if quick: out = cv2.addWeighted(out, 1.0, np.zeros_like(out), 0, 0)
    return out


def title_card(t, d):
    img = moon(t, d, R0=230, R1=250, c0=(960, 610), phase=40, tilt=15)
    def fn(c):
        txt(c, 'WHAT HAPPENS WHEN', W / 2, 205, 64, W1, ramp(t, .1, .5), font='Bebas Neue')
        txt(c, 'AN ASTEROID HITS OUR MOON', W / 2, 300, 96, G1, ramp(t, .35, .8), font='Bebas Neue')
    return draw(img, fn)


# ------------------------------------------------------------------ rocks: impacts, sizes, comparisons
def impact(t, d, timp=1.6, scale=1.0, speed=1.0, R=900, view=(10, 15), angle=-35, label=None, ejecta=True, crater_r=None, trail=False):
    """Close view of the Moon's night side: a rock comes in (no glowing trail: no air), flashes, throws ejecta."""
    cx, cy = 960 + R * .55, 540 + R * .55
    img = moon(t, d, R0=R, R1=R * 1.02, c0=(cx, cy), lon0=view[0], lat0=view[1], phase=95, tilt=-10, earthshine=0.22, gain=1.4)
    ix, iy, _ = M.project(view[0] - 12, view[1] + 8, cx, cy, R * 1.01, view[0], view[1])
    a = math.radians(angle)
    if t < timp:
        u = t / timp; dist = (1 - u) ** 1.3 * 1600 * speed
        rx, ry = ix - math.cos(a) * dist, iy + math.sin(a) * dist
        rr_ = max(4, int(9 * scale))
        for k in range(1, 6):    # speed blur (not a glowing trail: there is no air)
            cv2.circle(img, (int(rx - math.cos(a) * k * rr_ * .9), int(ry + math.sin(a) * k * rr_ * .9)), rr_, (60 - 8 * k, 60 - 8 * k, 64 - 8 * k), -1, cv2.LINE_AA)
        cv2.circle(img, (int(rx), int(ry)), rr_, (150, 150, 158), -1, cv2.LINE_AA)
        cv2.circle(img, (int(rx + rr_ * .3), int(ry - rr_ * .3)), max(1, rr_ // 2), (205, 205, 212), -1, cv2.LINE_AA)
        if trail: cv2.line(img, (int(rx), int(ry)), (int(rx - math.cos(a) * 60), int(ry + math.sin(a) * 60)), (90, 90, 95), 2, cv2.LINE_AA)
    else:
        h = t - timp; k = math.exp(-h * 1.8)
        img = add_glow(img, ix, iy, 18 * scale + 70 * scale * min(h, .4), (255, 248, 230), 3.0 * k + .15)
        if ejecta:
            rng = np.random.default_rng(4); n = int(500 * scale); ov = np.zeros_like(img)
            ang = rng.normal(math.pi / 2 - a * .3, .7, n); sp = rng.uniform(60, 420, n) * scale ** .4
            for an, s in zip(ang, sp):
                px, py = ix + math.cos(an) * s * h, iy - math.sin(an) * s * h + 60 * h * h * .3
                c_ = max(0.0, 1 - h / 3.5)
                cv2.circle(ov, (int(px), int(py)), 1, (int(170 * c_ + 40), int(200 * c_ + 40), int(255 * c_ + 40)), -1, cv2.LINE_AA)
            img = cv2.add(img, cv2.add(ov, cv2.GaussianBlur(ov, (0, 0), 2)))
        if crater_r:
            rr = crater_r * eo(h / 1.2)
            ov_ = img.copy(); cv2.ellipse(ov_, (int(ix), int(iy)), (int(rr), int(rr * .45)), 0, 0, 360, (20, 20, 24), -1, cv2.LINE_AA); img = cv2.addWeighted(ov_, .7, img, .3, 0)
            cv2.ellipse(img, (int(ix), int(iy)), (int(rr), int(rr * .45)), 0, 180, 360, (110, 110, 115), 2, cv2.LINE_AA)
    return img


def compare(t, d, kind='building', rock_m=60.0, label='', sub=''):
    """Size comparison card: the rock beside something the viewer knows (silhouettes, our drawing)."""
    img = (stars(9).astype(np.float32) * .45).astype(np.uint8)
    gy = 960
    def fn(c):
        c.save(); c.translate(W * .5 * (1 - .62), gy * (1 - .62)); c.scale(.62, .62)
        c.set_source_rgba(.25, .25, .3, 1); c.rectangle(-2000, gy, W + 4000, H); c.fill()
        a = ramp(t, .2, .7); g = eo((t - .2) / .9)
        if kind == 'beachball':
            s = 300 * g; c.set_source_rgba(.55, .55, .58, a); c.arc(760, gy - s / 2, s / 2, 0, 2 * math.pi); c.fill()
            # a person for scale: 1.7 m tall at 180 px per metre -> too big; use a hand-height marker instead
            c.set_source_rgba(.9, .9, .95, .85 * a); c.set_line_width(3); c.move_to(1080, gy); c.line_to(1080, gy - 300); c.stroke()
            txt(c, '30-40 CM', 1080, gy - 320, 34, W1, a); txt(c, '40 KG', 760, gy + 70, 34, G1, a)
        elif kind == 'building':
            bh = 560 * g; bw = 220
            c.set_source_rgba(.08, .09, .12, a); c.rectangle(1100, gy - bh, bw, bh); c.fill()
            c.set_source_rgba(1, .85, .5, .55 * a)
            for fl in range(20):
                for col_ in range(5):
                    if (fl * 7 + col_ * 3) % 5: c.rectangle(1112 + col_ * 42, gy - bh + 10 + fl * bh / 20, 22, bh / 20 * .5); c.fill()
            r = 280 * g; c.set_source_rgba(.5, .5, .53, a); c.arc(760, gy - r, r, 0, 2 * math.pi); c.fill()
            txt(c, '60 M', 760, gy + 70, 40, G1, a); txt(c, '20 STOREYS', 1210, gy + 70, 34, W1, a)
        elif kind == 'town':
            r = 360 * g; c.set_source_rgba(.5, .5, .53, a); c.arc(700, gy - r * .2, r, math.pi, 2 * math.pi); c.fill()
            rng = np.random.default_rng(3)
            c.set_source_rgba(.06, .07, .1, a)
            for k in range(26):
                x = 1050 + k * 30; hh = rng.uniform(20, 70) * g; c.rectangle(x, gy - hh, 26, hh); c.fill()
            txt(c, '2 KM ROCK', 700, gy + 70, 40, G1, a); txt(c, 'A SMALL TOWN (2 KM)', 1440, gy + 70, 32, W1, a)
        elif kind == 'mountain':
            hh = 600 * g
            c.set_source_rgba(.1, .11, .14, a); c.move_to(980, gy); c.line_to(1330, gy - hh); c.line_to(1380, gy - hh * .93); c.line_to(1800, gy); c.close_path(); c.fill()
            c.set_source_rgba(.95, .95, 1, .8 * a); c.move_to(1290, gy - hh * .88); c.line_to(1330, gy - hh); c.line_to(1380, gy - hh * .93); c.line_to(1360, gy - hh * .86); c.close_path(); c.fill()
            r = hh / 2; c.set_source_rgba(.5, .5, .53, a); c.arc(620, gy - r, r, 0, 2 * math.pi); c.fill()
            txt(c, 'ABOUT 6 KM', 620, gy + 70, 40, G1, a); txt(c, 'KILIMANJARO · 5.9 KM', 1390, gy + 70, 32, W1, a)
        elif kind == 'island':
            pts = [(0, -1), (.35, -.8), (.55, -.35), (.6, .15), (.45, .6), (.15, .95), (-.15, .9), (-.4, .55), (-.5, .05), (-.4, -.45), (-.15, -.85)]
            s = 300 * g; c.set_source_rgba(.25, .5, .3, a); c.move_to(1300 + pts[0][0] * s, 520 + pts[0][1] * s)
            for p in pts[1:]: c.line_to(1300 + p[0] * s, 520 + p[1] * s)
            c.close_path(); c.fill()
            r = 260 * g / 2.25 * 2.6 / 2 * 2; r = 300 * g * 0.58
            c.set_source_rgba(.5, .5, .53, a); c.arc(640, 520, r, 0, 2 * math.pi); c.fill()
            txt(c, 'ABOUT 260 KM', 640, 520 + r + 60, 40, G1, a); txt(c, 'SRI LANKA · ABOUT 225 KM WIDE', 1300, 920, 30, W1, a)
        elif kind == 'planet':
            c.set_source_rgba(.3, .45, .7, a); c.arc(620, 520, 330 * g, 0, 2 * math.pi); c.fill()
            c.set_source_rgba(.75, .4, .25, a); c.arc(1330, 520, 176 * g, 0, 2 * math.pi); c.fill()
            txt(c, 'YOUNG EARTH', 620, 940, 34, W1, a); txt(c, 'THEIA · ABOUT MARS-SIZED', 1330, 940, 34, G1, a)
        c.restore()
        if label: txt(c, label, W / 2, 140, 54, G1, ramp(t, .1, .5), bold=True)
        if sub: txt(c, sub, W / 2, 200, 28, W1, ramp(t, .4, .8))
    if kind in ('island', 'planet'): img = (stars(9).astype(np.float32) * .45).astype(np.uint8)
    return draw(img, fn)


def flashes300(t, d):
    rng = np.random.default_rng(13); n = 320; pts = []
    while len(pts) < n:
        v = rng.normal(size=3); v /= np.linalg.norm(v)
        if v[2] > .15: pts.append(v)
    img = moon(t, d, R0=380, R1=400, phase=0, gain=1.0)
    k = int(n * eo(t / (d * .8)))
    for v in pts[:k]: img = add_glow(img, 960 + v[0] * 390, 540 - v[1] * 390, 2.2, (255, 235, 200), .9)
    def fn(c): txt(c, f'{k} FLASHES', 1580, 160, 48, G1, 1, bold=True); txt(c, 'FILMED BY NASA SINCE 2005', 1580, 205, 24, W1, .9)
    return draw(img, fn)


def shadow_approach(t, d):
    img = moon(t, d, R0=360, R1=380, phase=0, gain=1.15, sparks=6)
    k = eo((t - d * .45) / (d * .55)) if t > d * .45 else 0
    if k > 0:
        ov = img.copy(); cv2.circle(ov, (int(lerp(2300, 1600, k)), int(lerp(-200, 120, k))), int(240 * k), (6, 6, 8), -1, cv2.LINE_AA)
        img = cv2.addWeighted(ov, .9, img, .1, 0)
    return img


def seismo(t, d):
    img = moon(t, d, R0=340, R1=380, c0=(700, 540), phase=110, tilt=-5, shiver=(0.4, 6.0, 9.0), earthshine=.08)
    def fn(c):
        x0, y0, w_ = 1200, 540, 600; c.set_source_rgba(0, 0, 0, .55); c.rectangle(x0 - 20, y0 - 140, w_ + 40, 280); c.fill()
        c.set_source_rgba(.55, 1, .6, .95); c.set_line_width(2); c.move_to(x0, y0)
        for i in range(int(w_ * min(1, t / d * 1.2))):
            tt = i / w_ * 6; amp = 110 * math.exp(-max(0, tt - .6) * .9) * (tt > .6) + 4
            c.line_to(x0 + i, y0 + amp * math.sin(tt * 37 + math.sin(tt * 5)))
        c.stroke(); txt(c, 'MOONQUAKE · ABOUT MAGNITUDE 5', x0 + w_ / 2, y0 - 160, 26, (.55, 1, .6), 1)
        txt(c, '1 KM CRATER', 700, 980, 34, G1, ramp(t, 1, 1.4))
    return draw(img, fn)


@functools.lru_cache(2)
def earth_disc():
    im = cv2.imread(asset_path('earth.png'), cv2.IMREAD_COLOR)
    m = im.max(2) > 14; ys, xs = np.nonzero(m)
    return im[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def earth(t, d, mode='stream', R=330, cx=960, cy=560):
    """Earth (NASA EPIC photo) with Moon rock arriving: 'stream' from the Moon, 'storm' meteors all over, 'sats' satellites hit by dust."""
    img = (stars(5).astype(np.float32) * .55).astype(np.uint8)
    e = earth_disc(); s = cv2.resize(e, (int(R * 2 * 1.04), int(R * 2 * 1.04)), interpolation=cv2.INTER_AREA)
    mask = cv2.cvtColor(s, cv2.COLOR_BGR2GRAY) > 12
    x0, y0 = int(cx - s.shape[1] / 2), int(cy - s.shape[0] / 2)
    sub = img[y0:y0 + s.shape[0], x0:x0 + s.shape[1]]; sub[mask] = s[mask]
    rng = np.random.default_rng(21); ov = np.zeros_like(img)
    if mode == 'stream':
        mx, my = 1700, 180; img = M.render(W, H, mx, my, 70, 0, 0, M.sun_phase(40), bg=img)
        for k in range(int(600 * min(1, t / 3))):
            u = (rng.uniform() + t * .25) % 1; off = rng.normal(0, 28)
            px, py = lerp(mx - 50, cx + R * .6, u) + off, lerp(my + 50, cy - R * .4, u) + off * .5
            cv2.circle(ov, (int(px), int(py)), 1, (150, 190, 255), -1, cv2.LINE_AA)
    elif mode == 'storm':
        for k in range(int(80 + 400 * min(1, t / 4))):
            a = rng.uniform(0, 2 * math.pi); rr = R * math.sqrt(rng.uniform()); age = (t * 2 + rng.uniform()) % 1
            px, py = cx + rr * math.cos(a), cy + rr * math.sin(a)
            cv2.line(ov, (int(px), int(py)), (int(px - 12 * age), int(py - 20 * age)), (190, 220, 255), 1, cv2.LINE_AA)
    elif mode == 'sats':
        for k in range(40):
            a = k / 40 * 2 * math.pi + t * .15; rr = R * (1.25 + .25 * (k % 3))
            px, py = cx + rr * math.cos(a), cy + rr * math.sin(a) * .55
            cv2.rectangle(ov, (int(px) - 4, int(py) - 2), (int(px) + 4, int(py) + 2), (200, 220, 255), -1)
            if rng.uniform() < .3 + .5 * min(1, t / 4): ov = add_glow(ov, px + rng.normal(0, 6), py + rng.normal(0, 6), 2, (255, 220, 160), .8)
        for k in range(int(900 * min(1, t / 3))):
            px, py = rng.uniform(0, W), rng.uniform(0, H); cv2.circle(ov, (int(px), int(py)), 1, (110, 130, 160), -1)
    img = cv2.add(img, cv2.add(ov, cv2.GaussianBlur(ov, (0, 0), 2)))
    return img


def phone_glitch(t, d):
    img = earth(t, d, 'sats', R=260, cx=620, cy=560)
    def fn(c):
        x0, y0, pw, ph = 1220, 160, 400, 780
        c.set_source_rgba(.05, .05, .07, 1); c.rectangle(x0, y0, pw, ph); c.fill()
        c.set_source_rgba(.85, .85, .9, 1); c.set_line_width(6); c.rectangle(x0, y0, pw, ph); c.stroke()
        c.set_source_rgba(.13, .18, .16, 1); c.rectangle(x0 + 20, y0 + 60, pw - 40, ph - 120); c.fill()
        c.set_source_rgba(.5, .6, .55, 1); c.set_line_width(5)
        for k in range(6): c.move_to(x0 + 20, y0 + 120 + k * 100); c.line_to(x0 + pw - 20, y0 + 100 + k * 110); c.stroke()
        jit = 30 * math.sin(t * 23) if t > 1.5 else 0
        c.set_source_rgba(.25, .55, 1, 1); c.arc(x0 + pw / 2 + jit, y0 + ph / 2, 16, 0, 2 * math.pi); c.fill()
        if t > 1.5: txt(c, 'GPS SIGNAL LOST', x0 + pw / 2, y0 + 40, 26, R1, ramp(t, 1.5, 1.8))
        txt(c, 'WEATHER · TV · MAPS', 620, 940, 32, W1, 1)
    return draw(img, fn)


# ------------------------------------------------------------------ rock 3: the monks of 1178
def monks(t, d, split=None):
    sky, _, _ = roof_sky('dusk')
    img = sky.copy(); mx, my, mR = 1250, 640, 46
    img = M.render(W, H, mx, my, mR, 0, 0, M.sun_phase(122, -35), earthshine=0.10, gain=1.8, bg=img)
    if split is not None and t > split:
        h = t - split; x, y = mx + mR * .05, my - mR * .95
        img = add_glow(img, x, y - 10, 8 + 6 * math.sin(h * 9) ** 2, (120, 190, 255), 1.6 * min(1, h / .3))
        rng = np.random.default_rng(int(h * 12))
        for _ in range(14):
            a = rng.uniform(-2.6, -.5); r = rng.uniform(5, 60) * min(1, h)
            img = add_glow(img, x + r * math.cos(a), y + r * math.sin(a), 1.5, (120, 200, 255), .9)
    def fn(c):
        c.set_source_rgba(.01, .01, .02, 1); gy = 860
        c.move_to(0, gy); c.line_to(W, gy - 8); c.line_to(W, H); c.line_to(0, H); c.close_path(); c.fill()
        # a cathedral and town silhouette (our drawing)
        c.rectangle(380, gy - 220, 420, 220); c.fill(); c.rectangle(520, gy - 380, 120, 380); c.fill()
        c.move_to(500, gy - 380); c.line_to(580, gy - 470); c.line_to(660, gy - 380); c.close_path(); c.fill()
        for k in range(4): c.rectangle(380 + k * 105, gy - 250, 30, 30); c.fill()
        for k in range(14): c.rectangle(860 + k * 70, gy - 60 - (k * 37) % 50, 60, 120); c.fill()
        if split is not None and t > split: txt(c, 'WHAT THEY REPORTED', W / 2, 160, 44, G1, ramp(t, split + .3, split + .7), bold=True)
        txt(c, 'CANTERBURY, ENGLAND · 18 JUNE 1178', W / 2, 1000, 26, W1, ramp(t, .3, .8))
    return draw(img, fn)


def gb_limb(t, d):
    """Giordano Bruno lies just over the Moon's north-east edge as seen from Earth."""
    img = moon(t, d, R0=400, R1=440, c0=(800, 560), phase=0, gain=1.2)
    x, y, _ = M.project(90, 35.9, 800, 560, lerp(400, 440, eio(t / d)))
    def fn(c):
        ring(c, x, y, 42, ramp(t, .6, 1.0), prog=eo((t - .6) / .6)); txt(c, 'GIORDANO BRUNO · 22 KM', x + 260, y - 30, 30, G1, ramp(t, .8, 1.2))
        txt(c, 'JUST OVER THE EDGE WE SEE', x + 260, y + 10, 22, W1, ramp(t, 1.0, 1.4))
    return draw(img, fn)


def archives(t, d):
    img = earth(t, d, 'storm', R=300, cx=960, cy=560)
    img = (img.astype(np.float32) * .6).astype(np.uint8)
    regions = [('EUROPE', 600, 300), ('CHINA', 1350, 330), ('JAPAN', 1500, 470), ('KOREA', 1380, 620), ('ARAB WORLD', 560, 640)]
    def fn(c):
        for k, (s, x, y) in enumerate(regions): pill(c, s + ' · NO RECORD', x, y, 30, R1, ramp(t, .2 + k * .35, .5 + k * .35))
        txt(c, 'NOT ONE RECORD OF A STORM', W / 2, 150, 48, G1, ramp(t, 2.2, 2.6), bold=True)
    return draw(img, fn)


def agebar(t, d):
    img = moon(t, d, R0=260, R1=270, c0=(960, 420), phase=10)
    def fn(c):
        x0, x1, y = 360, 1560, 880; c.set_source_rgba(1, 1, 1, .5); c.set_line_width(3); c.move_to(x0, y); c.line_to(x1, y); c.stroke()
        for k, (lab, f) in enumerate([('TODAY', 0), ('1178', .002), ('1 MILLION YEARS', .35), ('10 MILLION YEARS', 1.0)]):
            x = x0 + (x1 - x0) * f; c.move_to(x, y - 12); c.line_to(x, y + 12); c.stroke(); txt(c, lab, x, y + 50, 24, W1, .9)
        a = ramp(t, .5, 1.2); c.set_source_rgba(*G1, .6 * a); c.rectangle(x0 + (x1 - x0) * .35, y - 22, (x1 - x0) * .65 * eo((t - .5) / 1.2), 44); c.fill()
        txt(c, "THE CRATER'S AGE", x0 + (x1 - x0) * .67, y - 40, 30, G1, a)
    return draw(img, fn)


# ------------------------------------------------------------------ rock 4: Tycho
def tycho_zoom(t, d, z0=1.0, z1=3.2, rays=False, chip=False):
    R = 400 * lerp(z0, z1, eio(t / d))
    x0, y0, _ = M.project(*TYCHO, 0, 0, 1)
    cx = 960 - x0 * (R - 400 * z0) / 1 * 1.0; cy = 540 - y0 * (R - 400 * z0)
    img = M.render(W, H, cx, cy, R, 0, 0, M.sun_phase(0), gain=1.25, bg=stars())
    tx, ty, _ = M.project(*TYCHO, cx, cy, R)
    def fn(c):
        if rays and t > .6:
            a = ramp(t, .6, 1.4); c.set_source_rgba(1, 1, .95, .45 * a); c.set_line_width(2)
            for j in range(22):
                ang = j / 22 * 2 * math.pi + .13 * math.sin(j * 2.7); L = R * (.25 + .5 * ((j * 5) % 7) / 7) * eo((t - .6) / 1.6)
                c.move_to(tx, ty); c.line_to(tx + L * math.cos(ang), ty + L * math.sin(ang)); c.stroke()
        ring(c, tx, ty, 26 * R / 400 + 14, ramp(t, .3, .7), prog=eo((t - .3) / .6))
        txt(c, 'TYCHO', tx, ty - 26 * R / 400 - 32, 34, G1, ramp(t, .5, .9), bold=True)
        if chip:
            a = ramp(t, 2.0, 2.4); bx, by, bw = 1460, 140, 380
            c.set_source_rgba(.75, .85, .95, .25 * a); c.rectangle(bx, by, bw, bw * .65); c.fill()
            c.set_source_rgba(1, 1, 1, .9 * a); c.set_line_width(2)
            for j in range(9):
                ang = j / 9 * 2 * math.pi; c.move_to(bx + bw / 2, by + bw * .32); c.line_to(bx + bw / 2 + 120 * math.cos(ang) * (.6 + .4 * (j % 2)), by + bw * .32 + 90 * math.sin(ang) * (.6 + .4 * (j % 3) / 2)); c.stroke()
            c.arc(bx + bw / 2, by + bw * .32, 8, 0, 2 * math.pi); c.fill()
            txt(c, 'LIKE A STONE CHIP IN A WINDSCREEN', bx + bw / 2, by + bw * .65 + 36, 22, W1, a)
    return draw(img, fn)


def dino(t, d):
    """Our drawing: dinosaurs under the full Moon, 108 million years ago, as the Tycho flash appears."""
    sky, _, _ = roof_sky('east')
    img = (sky.astype(np.float32) * .8).astype(np.uint8)
    mx, my, mR = 1300, 300, 80
    img = M.render(W, H, mx, my, mR, 0, 0, M.sun_phase(0), gain=1.35, bg=img)
    tf = d * .35
    if t > tf:
        x, y, _ = M.project(*TYCHO, mx, my, mR); k = math.exp(-(t - tf) * 1.1); img = add_glow(img, x, y, 4 + 8 * k, (255, 250, 235), 2.4 * k + .1)
    def fn(c):
        c.set_source_rgba(.01, .012, .02, 1); gy = 880
        c.move_to(0, gy); c.curve_to(500, gy - 40, 1200, gy + 30, W, gy - 20); c.line_to(W, H); c.line_to(0, H); c.close_path(); c.fill()
        def sauropod(x, y, s):
            c.move_to(x, y); c.curve_to(x + 60 * s, y - 70 * s, x + 220 * s, y - 80 * s, x + 280 * s, y - 20 * s)
            c.curve_to(x + 340 * s, y - 60 * s, x + 360 * s, y - 250 * s, x + 420 * s, y - 280 * s)
            c.line_to(x + 450 * s, y - 270 * s); c.curve_to(x + 400 * s, y - 230 * s, x + 380 * s, y - 60 * s, x + 300 * s, y + 10 * s)
            c.line_to(x + 290 * s, y + 90 * s); c.line_to(x + 255 * s, y + 90 * s); c.line_to(x + 250 * s, y + 20 * s)
            c.line_to(x + 90 * s, y + 20 * s); c.line_to(x + 80 * s, y + 90 * s); c.line_to(x + 45 * s, y + 90 * s); c.line_to(x + 40 * s, y + 10 * s)
            c.curve_to(x - 80 * s, y + 10 * s, x - 200 * s, y + 40 * s, x - 300 * s, y + 60 * s); c.close_path(); c.fill()
        sauropod(300, gy - 60, 1.0); sauropod(1050, gy - 40, .55)
        for k in range(9):
            fx = 80 + k * 230; c.move_to(fx, gy + 10)
            for j in range(5): c.line_to(fx + (j - 2) * 30, gy - 90 - (j % 2) * 30); c.line_to(fx + (j - 2) * 30 + 8, gy)
            c.fill()
        txt(c, '108 MILLION YEARS AGO', W / 2, 1000, 30, G1, ramp(t, .3, .8))
    return draw(img, fn)


# ------------------------------------------------------------------ rock 5: the far side
def far_turn(t, d):
    """The Moon turns to show the side we never see: a short turn on each face, crossfaded (our map is
    weakest right at the limb, so the turn never shows it face-on)."""
    u = eio(t / d); k = eio((u - .35) / .3)
    a = moon(t, d, R0=380, R1=380, lon0=0, lon1=50, phase=0, gain=1.25) if k < 1 else None
    b = moon(t, d, R0=380, R1=380, lon0=130, lon1=180, phase=0, gain=1.25) if k > 0 else None
    if a is None: return b
    if b is None: return a
    return cv2.addWeighted(a, 1 - k, b, k, 0)


def far_side(t, d, basin=False, wedge=False, ce6=False):
    img = moon(t, d, R0=400, R1=420, lon0=180, lat0=-10, phase=0, gain=1.2)
    R = lerp(400, 420, eio(t / d)); cx, cy = 960, 540
    def fn(c):
        if basin:
            a = ramp(t, .4, 1.0); x, y, _ = M.project(*SPA, cx, cy, R, 180, -10)
            c.save(); c.translate(x, y); c.scale(1.0, .78); c.set_source_rgba(*G1, .9 * a); c.set_line_width(4); c.set_dash([14, 8])
            c.arc(0, 0, R * .62 * eo((t - .4) / 1.0), 0, 2 * math.pi); c.stroke(); c.restore(); c.set_dash([])
            txt(c, 'SOUTH POLE–AITKEN BASIN', x, y - R * .55, 30, G1, a)
        if wedge:
            a = ramp(t, .3, .8); c.set_source_rgba(*R1, .35 * a); c.move_to(cx, cy); c.arc(cx, cy, R, math.pi * .25, math.pi * .75); c.close_path(); c.fill()
            txt(c, 'A SCAR A QUARTER OF ITS SIZE', W / 2, 140, 44, G1, a, bold=True)
        if ce6:
            a = ramp(t, .5, .9); x, y, _ = M.project(*CE6, cx, cy, R, 180, -10)
            c.set_source_rgba(1, .3, .3, a); c.arc(x, y, 8, 0, 2 * math.pi); c.fill()
            txt(c, "CHANG'E-6 · 2024", x + 30, y - 10, 28, W1, a, align='l')
            txt(c, 'SAMPLES DATE THE HIT: ~4.25 BILLION YEARS (2025)', W / 2, 1000, 28, G1, ramp(t, 4.0, 4.5))
    return draw(img, fn)


def far_impact(t, d):
    return impact(t, d, timp=1.2, scale=2.6, R=1100, view=(180, -30), angle=-20, crater_r=150)


# ------------------------------------------------------------------ ending
def crater_flashes(t, d):
    rng = np.random.default_rng(31); pts = []
    while len(pts) < 160:
        v = rng.normal(size=3); v /= np.linalg.norm(v)
        if v[2] > .2: pts.append(v)
    img = moon(t, d, R0=400, R1=430, phase=0, gain=1.15)
    for k, v in enumerate(pts):
        t0 = k / len(pts) * d * .9
        if t >= t0: img = add_glow(img, 960 + v[0] * 415, 540 - v[1] * 415, 3, (255, 240, 210), 1.3 * math.exp(-(t - t0) * 2.5) + .05)
    return img


def moon_glow_behind(t, d):
    img = moon(t, d, R0=360, R1=380, phase=0, gain=1.1, star=True)
    k = math.sin(min(1, t / d) * math.pi)
    rim = np.zeros_like(img); cv2.circle(rim, (960, 540), 390, (120, 170, 255), 40, cv2.LINE_AA)
    rim = cv2.GaussianBlur(rim, (0, 0), 40)
    return cv2.add(img, (rim.astype(np.float32) * 1.6 * k).astype(np.uint8))


def end_screen(t, d):
    img = (stars().astype(np.float32) * .6).astype(np.uint8)
    def fn(c):
        for (x, y, w_, h_, lab) in [(260, 300, 760, 428, 'WATCH NEXT'), (1240, 380, 280, 280, 'SUBSCRIBE')]:
            c.set_source_rgba(1, 1, 1, .12); c.rectangle(x, y, w_, h_); c.fill()
            c.set_source_rgba(*G1, .7); c.set_line_width(2); c.rectangle(x, y, w_, h_); c.stroke()
            txt(c, lab, x + w_ / 2, y + h_ + 50, 30, G1, .9)
        txt(c, 'GAHANARKA · SPACE, MADE REAL', W / 2, 160, 40, W1, .9)
    return draw(img, fn)


def black(t, d): return np.zeros((H, W, 3), np.uint8)


# ------------------------------------------------------------------ overlay: the size bar along the bottom
SIZES = [('30 CM', 0.3, 'REAL'), ('60 M', 60, 'WHAT IF'), ('2 KM', 2e3, 'THEN'), ('~6 KM', 6e3, 'REAL'), ('~260 KM', 2.6e5, 'REAL'), ('6,800 KM', 6.8e6, 'THEORY')]
_ROCK_T = None
# Line numbers the rock counter follows. v2 values by default; a spec can override them with a top-level "rocks" entry.
ROCKS = dict(on='L1+0.5', off='E51+0.8', steps=[7, 14, 23, 33, 41, 48], q3='L22', run6='L47',
             togo=[('E22', 'L23-0.1', '4 TO GO · EACH ONE BIGGER'), ('E39', 'L40', '2 TO GO')])


def setup(F):
    global _ROCK_T
    if F.S.get('rocks'): ROCKS.update(F.S['rocks']); _ROCK_T = None


def _rock_times():
    global _ROCK_T
    if _ROCK_T is None:
        R = ROCKS
        _ROCK_T = dict(on=A.at(R['on']), off=A.at(R['off']), title=(A.at('title-0.2'), A.at(f"L{R['steps'][0]}-0.3")),
                       steps=[A.at(f'L{i}') for i in R['steps']], q3=A.at(R['q3']), run6=A.at(R['run6']),
                       togo=[(A.at(a), A.at(b), n) for a, b, n in R['togo']])
    return _ROCK_T


def size_bar(img, t):
    T = _rock_times()
    if not (T['on'] <= t < T['off']) or T['title'][0] <= t < T['title'][1]: return img
    a = ramp(t, T['on'], T['on'] + .5) * (1 - ramp(t, T['off'] - .5, T['off']))
    cur = sum(1 for s in T['steps'] if t >= s) - 1
    if t < T['steps'][0]: cur = 0
    pulse, togo = 0.0, ''
    for e, l_, n_ in T['togo']:
        if e <= t < l_: pulse = ramp(t, e, e + .3) * (1 - ramp(t, l_ - .25, l_)); togo = n_
    def fn(c):
        x0, x1, y = 610, 1310, 64
        if pulse > 0:
            c.save(); c.translate(960, 64 + 26 * pulse); c.scale(1 + .35 * pulse, 1 + .35 * pulse); c.translate(-960, -64)
        c.set_source_rgba(0, 0, 0, .35 * a + .3 * pulse); c.rectangle(x0 - 40, y - 46, x1 - x0 + 80, 66); c.fill()
        c.set_source_rgba(1, 1, 1, .35 * a); c.set_line_width(2); c.move_to(x0, y); c.line_to(x1, y); c.stroke()
        for k, (lab, m, tag) in enumerate(SIZES):
            x = x0 + (x1 - x0) * k / 5
            done = k < cur or (k == cur); col = G1 if k == cur else ((.85, .85, .9) if done else (.45, .45, .5))
            if k == 2 and T['q3'] <= t < T['steps'][2]: lab, col = '?', (.85, .85, .9)
            if k == 5 and T['run6'] <= t < T['steps'][5]:
                x = x0 + (x1 - x0) * (1 + .25 * eo((t - T['run6']) / 2)); lab = 'OFF THE SCALE'
            r = 7 + 3 * k
            c.new_path(); c.set_source_rgba(*col, a * (1 if done else .5)); c.arc(x, y, min(r, 18) * (1.25 if k == cur else 1), 0, 2 * math.pi)
            c.fill() if done else c.stroke()
            c.new_path()
            if done or k == cur: txt(c, lab, x, y - 26, 20, col, a)
        if 0 <= cur < 6:
            txt(c, SIZES[cur][2], x1 + 52, y + 7, 20, G1, a * .9, align='l')
        if pulse > 0:
            c.restore(); txt(c, togo, 960, 172, 40, G1, pulse, font='Bebas Neue')
    return draw(img, fn)


# ------------------------------------------------------------------ v2 shots (16 Dec 2026): loaded into this namespace
exec(open(os.path.join(HERE, 'v2.py')).read())
exec(open(os.path.join(HERE, 'v2b.py')).read())
exec(open(os.path.join(HERE, 'v3open.py')).read())
exec(open(os.path.join(HERE, 'v3dino.py')).read())
if os.path.exists(os.path.join(HERE, 'v3new.py')): exec(open(os.path.join(HERE, 'v3new.py')).read())
if os.path.exists(os.path.join(HERE, 'v3fabric.py')): exec(open(os.path.join(HERE, 'v3fabric.py')).read())
if os.path.exists(os.path.join(HERE, 'v3tide.py')): exec(open(os.path.join(HERE, 'v3tide.py')).read())
if os.path.exists(os.path.join(HERE, 'v3theia.py')): exec(open(os.path.join(HERE, 'v3theia.py')).read())
if os.path.exists(os.path.join(HERE, 'v3q3d.py')): exec(open(os.path.join(HERE, 'v3q3d.py')).read())
