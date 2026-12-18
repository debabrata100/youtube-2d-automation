"""Andromeda vs our Sun, on the spacetime cloth (wordless Short, ~32 s). Illustration based on our own restricted
N-body simulation (galaxy_sim.py). World units: 1 unit = 4 kpc; the centre of mass sits at the origin.
Run: python3 scene.py still T [T ...] | frames A B [dir]"""
import sys as _s, os as _o; _s.path.insert(0, _o.path.join(_o.path.dirname(_o.path.abspath(__file__)), '..'))  # shared engine.py
import sys, os, math, functools
import numpy as np, cv2
import cairocffi as cairo
from engine import *
from timeline import sim_t, D, FPS

KPC = 0.25
S = np.load('snaps.npy', mmap_mode='r'); CEN = np.load('cen.npy'); _m = np.load('meta.npz')
OWN, KIND, R0 = _m['owner'], _m['kind'], _m['R0']
SUN = int(np.load('sun_idx.npy')[0])
M1, M2 = 100., 150.
NF = len(CEN)
rng = np.random.default_rng(3)
BR = rng.uniform(.35, 1.0, len(OWN)) ** 1.6           # per-star brightness
HUE = rng.random(len(OWN))

T_BH0, T_BH = 22.0, 26.0        # black holes: spiral from T_BH0, merge at T_BH
T_ANS = 27.0


def fidx(t):
    f = t * FPS; i = int(np.clip(math.floor(f), 0, NF - 1)); j = min(i + 1, NF - 1)
    return i, j, f - math.floor(f)


def _lerpf(arr, t):
    i, j, u = fidx(t)
    return np.asarray(arr[i], np.float64) * (1 - u) + np.asarray(arr[j], np.float64) * u


def compress_sep(sep):
    """Far separations are shrunk for the picture (labelled on screen); below 100 kpc nothing changes."""
    return np.where(sep < 100, sep, 100 + 40 * (1 - np.exp(-(np.maximum(sep, 100) - 100) / 80)))


@functools.lru_cache(64)
def centres(tq):
    t = tq / 1000.0
    c = _lerpf(CEN, t)
    com = (c[0] * M1 + c[1] * M2) / (M1 + M2)
    sep = np.linalg.norm((c[1] - c[0])[:2]) + 1e-9
    k = float(compress_sep(sep)) / sep
    rel = c - com
    return rel * k, rel     # rendered (kpc, rel. COM) and true


def cen_r(t): return centres(int(round(t * 1000)))


def bh_positions(t):
    """Rendered world xy of the two black holes; after the galaxies merge they spiral in (chirp) and merge at T_BH."""
    rc, _ = cen_r(t)
    p = rc[:, :2] * KPC
    if t < T_BH0: return p, False
    mid = (p[0] * M1 + p[1] * M2) / (M1 + M2) * (1 - eio((t - T_BH0) / 1.5))
    if t >= T_BH: return np.array([mid, mid]), True
    tau = T_BH - t
    a = .95 * (tau / (T_BH - T_BH0)) ** .25
    ph = 2 * math.pi * 1.6 * ((T_BH - T_BH0) ** .625 - tau ** .625) / .625
    u = eio((t - T_BH0) / 1.0)
    q = np.array([math.cos(ph), math.sin(ph)]) * a
    p0 = lerp(p[0], mid - q * .6, u); p1 = lerp(p[1], mid + q * .4, u)
    return np.array([p0, p1]), False


def world_masses(t):
    rc, _ = cen_r(t)
    p = rc[:, :2] * KPC
    ms = [(p[0][0], p[0][1], 30.0, 3.6), (p[1][0], p[1][1], 45.0, 4.4)]
    bh, merged = bh_positions(t)
    if merged: ms.append((bh[0][0], bh[0][1], .55, .12))
    else: ms += [(bh[0][0], bh[0][1], .18, .12), (bh[1][0], bh[1][1], .37, .12)]
    return ms


def ripples(t):
    rs = []
    if T_BH0 + .6 < t:
        bh, _ = bh_positions(min(t, T_BH))
        mid = (bh[0] * M1 + bh[1] * M2) / (M1 + M2)
        for k in range(14):                                   # the chirp: closer and stronger pulses
            te = T_BH - 3.2 * (1 - (k / 14)) ** 1.6
            if te < T_BH0 + .6: continue
            age = t - te
            if 0 < age < 4.5: rs.append((mid[0], mid[1], age, .12 + .48 * (k / 14) ** 2))
        if t > T_BH and t - T_BH < 9: rs.append((mid[0], mid[1], t - T_BH, 1.8))
    return rs[-14:]


# ---------------------------------------------------------------- stars
def star_world(t, ms, rp):
    i, j, u = fidx(t)
    P = np.asarray(S[i], np.float64) * (1 - u) + np.asarray(S[j], np.float64) * u
    rc, tc = cen_r(t)
    shift = rc - tc                                       # far-distance compression, per galaxy (zero once close)
    c = _lerpf(CEN, t); com = (c[0] * M1 + c[1] * M2) / (M1 + M2)
    P = P - com + shift[OWN]
    x = P[:, 0] * KPC; y = P[:, 1] * KPC
    zc = surf(np.stack([x, y], 1), ms, rp)
    zrel = (P[:, 2] - (c - com + shift)[OWN, 2]) * KPC
    h = .10 + .30 * np.abs(zrel)
    return x, y, zc + h


ARM_PITCH = math.radians(13)


def arm_weight(t, x, y):
    """Spiral arms as a rotating density-wave pattern in each galaxy's frame; fades out as the tides take over."""
    k = 1 - eio((t - 8.6) / 2.4)
    if k <= .01: return np.ones(len(OWN))
    rc, _ = cen_r(t); out = np.ones(len(OWN))
    # trailing arms: the outer part of an arm lags the spin (MW spins +theta here, Andromeda -theta)
    for g, (omega, ph0, wind) in enumerate(((.35, .4, -1.0), (-.28, 2.0, 1.0))):
        m = OWN == g
        dx = x[m] / KPC - rc[g, 0]; dy = y[m] / KPC - rc[g, 1]
        R = np.hypot(dx, dy) + .5; th = np.arctan2(dy, dx)
        arm = np.cos(2 * (th - ph0 - omega * t - wind * np.log(R) / math.tan(ARM_PITCH)))
        w = .15 + 2.2 * np.clip(arm, 0, 1) ** 3
        w = np.where(KIND[m] == 1, 1.0, w)
        out[m] = lerp(1.0, w, k)
    return out


def star_cols(t):
    mw = np.stack([lerp(.95, 1.0, HUE), lerp(.80, .92, HUE), lerp(.62, .95, HUE)], 1)        # warm white
    an = np.stack([lerp(.55, .75, HUE), lerp(.65, .80, HUE), np.full_like(HUE, 1.0)], 1)       # blue-violet
    col = np.where(OWN[:, None] == 0, mw, an)
    bul = KIND == 1
    col[bul] = col[bul] * np.array([1.0, .80, .55]) * .35
    return col * BR[:, None]


# ---------------------------------------------------------------- camera
PI = math.pi
KEYS = [  # t, az offset from the MW->M31 line (+pi = behind the Milky Way), el, D, target, f
    (0.0,  PI + .11, .95, 36.0, 'mw40', 1400),
    (3.0,  PI + .08, .92, 34.0, 'mw35', 1440),
    (6.0,  PI + .14, .86, 40.0, 'mw45', 1400),
    (8.0,  PI + .28, .80, 36.0, 'mid', 1450),
    (10.2, PI + .55, .76, 30.0, 'com', 1450),
    (14.0, PI + 1.0, .86, 44.0, 'com', 1450),
    (18.0, PI + 1.45, .84, 32.0, 'com', 1450),
    (22.0, PI + 1.75, 1.00, 22.0, 'com', 1450),
    (24.5, PI + 1.95, 1.15, 15.0, 'com', 1500),
    (25.6, PI + 2.00, 1.12, 17.0, 'com', 1500),
    (27.0, PI + 2.20, .98, 27.0, 'sun', 1450),
    (30.0, PI + 2.35, .88, 24.0, 'sun', 1450),
    (D,    PI + 2.45, .86, 23.0, 'sun', 1450),
]


@functools.lru_cache(1)
def _ang9():
    rc, _ = cen_r(9.0); d = rc[1] - rc[0]; return math.atan2(d[1], d[0])


def line_ang(t):
    rc, _ = cen_r(min(t, 9.0)); d = rc[1] - rc[0]; return math.atan2(d[1], d[0])


def _tgt(k, t):
    v = k[4]
    rc, _ = cen_r(t)
    if v == 'mw35':
        p = rc[0, :2] * KPC; q = rc[1, :2] * KPC; a = p + (q - p) * .35
        return np.array([a[0], a[1], -8.0])
    if v == 'mw45':
        p = rc[0, :2] * KPC; q = rc[1, :2] * KPC; a = p + (q - p) * .45
        return np.array([a[0], a[1], -8.0])
    if v == 'mw40':
        p = rc[0, :2] * KPC; q = rc[1, :2] * KPC; a = p + (q - p) * .40
        return np.array([a[0], a[1], -8.0])
    if v == 'mw+':
        p = rc[0, :2] * KPC; q = rc[1, :2] * KPC
        a = p + (q - p) / np.linalg.norm(q - p) * 9.0
        return np.array([a[0], a[1], -6.0])
    if v == 'com': return np.array([0.0, 0.0, -6.0])
    if v == 'mid':
        p = rc[0, :2] * KPC; q = rc[1, :2] * KPC; m = (p + q) / 2; return np.array([m[0], m[1], -4.0])
    if v == 'sun':
        x, y, z = sun_pos(t); return np.array([x * .55, y * .55, z * .55 - 1.5])


def camera(t):
    for i in range(len(KEYS) - 1):
        a, b = KEYS[i], KEYS[i + 1]
        if a[0] <= t <= b[0]:
            u = eio((t - a[0]) / (b[0] - a[0]))
            az = lerp(a[1], b[1], u) + line_ang(t); el = lerp(a[2], b[2], u)
            Dd = math.exp(lerp(math.log(a[3]), math.log(b[3]), u))
            tg = lerp(_tgt(a, t), _tgt(b, t), u); f = lerp(a[5], b[5], u)
            return Cam(az, el, Dd, tg, f, cy=.56)
    k = KEYS[-1]; return Cam(k[1] + line_ang(t), k[2], k[3], _tgt(k, t), k[5], cy=.56)


def sun_pos(t):
    ms = world_masses(t); rp = ripples(t)
    i, j, u = fidx(t)
    P = np.asarray(S[i][SUN], np.float64) * (1 - u) + np.asarray(S[j][SUN], np.float64) * u
    rc, tc = cen_r(t); c = _lerpf(CEN, t); com = (c[0] * M1 + c[1] * M2) / (M1 + M2)
    P = P - com + (rc - tc)[0]
    x, y = P[0] * KPC, P[1] * KPC
    z = float(surf([(x, y)], ms, rp)[0]) + .15
    return x, y, z


def glow(img, cam, P, R, col, k=1.0, size=1.0, dep=None):
    sx, sy, z = cam.proj(P)
    if z < .2: return
    if dep is not None and 0 <= sx < W and 0 <= sy < H and z > dep[int(sy), int(sx)] + max(R, .1) * 1.5:
        return
    rp = max(3.0, cam.f * R / z) * size
    s = int(min(1400, rp * 9))
    x0, x1, y0, y1 = int(max(0, sx - s)), int(min(W, sx + s)), int(max(0, sy - s)), int(min(H, sy + s))
    if x1 <= x0 or y1 <= y0: return
    ys, xs = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    rpx = np.sqrt((xs - sx) ** 2 + (ys - sy) ** 2); r = rpx / rp
    g = (np.exp(-r * r * .9) * .7 + .3 / (1 + r ** 2.2)) * k * np.clip(1 - rpx / s, 0, 1) ** 2
    img[y0:y1, x0:x1] += g[..., None] * np.array(col, np.float32)



def surface_curve(img, dep, cam, X, Y, ms, rp, col, width=2, lift=.06, blur=1.0):
    Z = surf(np.stack([X, Y], 1), ms, rp) + lift
    sx, sy, z = cam.proj(np.stack([X, Y, Z], 1))
    xi = np.clip(np.nan_to_num(sx).astype(int), 0, W - 1); yi = np.clip(np.nan_to_num(sy).astype(int), 0, H - 1)
    ok = (z > .2) & (z < dep[yi, xi] + .3) & (sx > -200) & (sx < W + 200) & (sy > -200) & (sy < H + 200)
    layer = np.zeros((H, W), np.float32)
    for i in range(len(X) - 1):
        if ok[i] and ok[i + 1]:
            cv2.line(layer, (int(sx[i] * 4), int(sy[i] * 4)), (int(sx[i + 1] * 4), int(sy[i + 1] * 4)), 1.0, width, cv2.LINE_AA, 2)
    g = cv2.GaussianBlur(layer, (0, 0), blur) + cv2.GaussianBlur(layer, (0, 0), blur * 6) * 1.5
    img += g[..., None] * np.array(col, np.float32)


def ripple_fronts(img, dep, cam, t, ms, rp):
    for (x0, y0, age, amp) in rp:
        R = 4.2 * age + .5 - .7
        if R <= .2: continue
        a = np.linspace(0, 2 * math.pi, 360)
        k = min(1.0, amp) * math.exp(-age * .45) * (1.6 if amp > 1 else .7)
        surface_curve(img, dep, cam, x0 + R * np.cos(a), y0 + R * np.sin(a), ms, rp, np.array([.45, .75, 1.0]) * k, width=3)


# ---------------------------------------------------------------- halos (faint dark-matter / gas haze)
N_HALO = 9000


@functools.lru_cache(1)
def _halo_seed():
    r = np.random.default_rng(9)
    own = r.integers(0, 2, N_HALO)
    rr = 4 + 30 * r.random(N_HALO) ** 1.2                 # kpc-ish in compressed view units ×4
    a = r.uniform(0, 2 * math.pi, N_HALO)
    return own, rr, a, r.uniform(.3, 1, N_HALO)


def halo_parts(t, ms, rp):
    k = 1 - eio((t - 7.0) / 2.0)
    if k <= .01: return None
    own, rr, a, b = _halo_seed()
    rc, _ = cen_r(t)
    p = rc[own, :2] * KPC
    x = p[:, 0] + rr * np.cos(a + .02 * t); y = p[:, 1] + rr * np.sin(a + .02 * t)
    z = surf(np.stack([x, y], 1), ms, rp) + .3
    pulse = .55 + .45 * eio((t - 2.8) / 1.2) * (1 - eio((t - 6.5) / 1.0))
    col = np.where(own[:, None] == 0, np.array([.55, .35, .85]), np.array([.40, .35, .95])) * (b * k * pulse * .035)[:, None]
    return x, y, z, col


# ---------------------------------------------------------------- text
FONT = 'Oswald'


def _txt(c, st, x, y, size, rgb=(1, 1, 1), a=1.0, bold=True, halo=True):
    if a <= .01: return 0
    c.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)
    xb, yb, w, h, xa, ya = c.text_extents(st)
    xx = x - w / 2 - xb
    if halo:
        c.move_to(xx, y); c.text_path(st)
        c.set_source_rgba(0, 0, 0, .55 * a); c.set_line_width(size * .16); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
    c.move_to(xx, y); c.set_source_rgba(*rgb, a); c.show_text(st)
    return w


CHOICES = ['INTO THE CENTRE', 'FARTHER OUT', 'STAYS PUT']
ANSWER = 1


def _pill(c, x, y, w, h, fill, edge, a):
    r = h / 2
    c.new_path(); c.arc(x - w / 2 + r, y, r, math.pi / 2, 3 * math.pi / 2); c.arc(x + w / 2 - r, y, r, -math.pi / 2, math.pi / 2); c.close_path()
    c.set_source_rgba(*fill, a); c.fill_preserve(); c.set_source_rgba(*edge, a); c.set_line_width(2.5); c.stroke()


def counter_text(t):
    if t < 3.0: return 'TODAY'
    g = sim_t(t)
    if t > T_BH0: g = max(g, 6.0)
    return f'+{g:.1f} BILLION YEARS' if g >= 1 else f'+{int(g * 1000)} MILLION YEARS'


LABELS = [  # t0, t1, title, sub
    (3.3, 7.0, 'MOST OF EACH DENT IS INVISIBLE', 'DARK MATTER \u00b7 IT MEETS FIRST'),
    (8.6, 12.2, 'FIRST PASS', 'TIDES RIP OUT LONG TAILS OF STARS'),
    (12.6, 15.8, 'STARS ALMOST NEVER CRASH', 'THE GAPS BETWEEN THEM ARE HUGE'),
    (16.2, 18.2, 'GRAVITY PULLS THEM BACK', ''),
    (18.6, 21.8, 'TWO GALAXIES BECOME ONE', 'LIKELY, SAYS NEW GAIA DATA (DEC 2026)'),
    (22.2, 26.6, 'THE TWO BLACK HOLES MERGE', 'A RIPPLE RUNS THROUGH SPACETIME ITSELF'),
]


def overlay(t, cam):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    _txt(c, 'ANDROMEDA IS FALLING TOWARD US', W / 2, 190, 62)
    _txt(c, 'WHERE DOES OUR SUN END UP?', W / 2, 262, 50, (1, .80, .40))
    # choices
    ans = eio((t - T_ANS) / .5) * (1 - eio((t - D + .9) / .5))
    xs = [W / 2 - 330, W / 2, W / 2 + 330]
    for k, ch in enumerate(CHOICES):
        u = eio((t - 1.0 - .18 * k) / .35)
        if t > D - .5: u = 1.0
        if u <= .01: continue
        pop = 1 + .12 * math.sin(math.pi * min(1, (t - 1.0 - .18 * k) / .35)) if t < 2.2 else 1
        good = k == ANSWER
        fill = lerp(np.array([.05, .07, .12]), np.array([.85, .62, .18]) if good else np.array([.05, .06, .09]), ans)
        edge = lerp(np.array([.75, .82, 1.0]), np.array([1, .9, .5]) if good else np.array([.35, .38, .45]), ans)
        aa = u * (1 - .55 * ans * (not good))
        c.save(); c.translate(xs[k], 340); c.scale(pop, pop)
        _pill(c, 0, 0, 300, 62, tuple(fill), tuple(edge), .92 * aa)
        _txt(c, ch, 0, 13, 32, (1, 1, 1) if not good or ans < .5 else (.08, .06, .02), aa, halo=False)
        c.restore()
    _txt(c, counter_text(t), W / 2, 448, 44, (.80, .90, 1.0), .95)
    for (t0, t1, a, b) in LABELS:
        u = min(eio((t - t0) / .4), 1 - eio((t - t1 + .4) / .4))
        if u <= .01: continue
        _txt(c, a, W / 2, 560, 46, (1, 1, 1), u)
        if b: _txt(c, b, W / 2, 606, 29, (1, .82, .52), u, False)
    if ans > .01:
        _txt(c, 'OUR SUN: PUSHED FARTHER OUT', W / 2, 560, 50, (1, .86, .45), ans)
        _txt(c, 'IN MOST SIMULATIONS (ABOUT 85%)', W / 2, 606, 29, (1, 1, 1), ans * .9, False)
    # YOU ARE HERE ring on our Sun
    x, y, z = sun_pos(t)
    sx, sy, zz = cam.proj(np.array([x, y, z]))
    if zz > .3 and -50 < sx < W + 50 and 0 < sy < H:
        rr = 20 + 4 * math.sin(t * 5)
        c.new_path(); c.set_source_rgba(.45, .95, 1.0, .95); c.set_line_width(4); c.arc(sx, sy, rr, 0, 2 * math.pi); c.stroke()
        c.new_path(); c.set_source_rgba(.45, .95, 1.0, .35); c.set_line_width(10); c.arc(sx, sy, rr + 7, 0, 2 * math.pi); c.stroke()
        lab = 'YOU ARE HERE' if t < 8.0 or t > T_ANS - .3 else 'OUR SUN'
        _txt(c, lab, min(max(sx, 140), W - 140), sy - rr - 18, 30, (.55, .97, 1.0), .95)
    _txt(c, 'OUR SIMULATION \u00b7 TIME SPED UP \u00b7 FAR DISTANCES SHRUNK', W / 2, H - 70, 22, (1, 1, 1), .5, False, halo=False)
    s.flush()
    return s


def composite_text(u8, s):
    a = np.frombuffer(s.get_data(), np.uint8).reshape(H, W, 4).astype(np.float32) / 255
    return (u8.astype(np.float32) * (1 - a[..., 3:4]) + a[..., :3] * 255).clip(0, 255).astype(np.uint8)


# ---------------------------------------------------------------- one frame
STY = dict(base=(.40, .44, .56), sheen=(.05, .07, .12), sky=(.018, .022, .036), gnd=(.004, .005, .009),
           fog=(.02, .025, .05), fogD=1e6, gridStr=.42, weave=.05, ao=.03, spec=.12, grid=1.5)


@functools.lru_cache(1)
def _vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    v = 1 - .45 * (((xx - W / 2) / (W * .75)) ** 2 + ((yy - H * .52) / (H * .62)) ** 2)
    return np.clip(v, .35, 1)[..., None]


def lights_for(t, ms, rp):
    rc, _ = cen_r(t); L = []
    for i, (col, I) in enumerate((((1.0, .80, .55), 1.5), ((.62, .72, 1.0), 1.8))):
        p = rc[i, :2] * KPC; z = float(surf([p], ms, rp)[0])
        L.append([p[0], p[1], z + 1.5, *col, I, 3.2])
    flash = 0.0
    for tf, k in ((10.0, .8), (18.0, .6), (T_BH, 1.6)):
        flash += k * math.exp(-max(0, t - tf) * 2.2) * (t > tf - .05)
    if flash > .01:
        z0 = float(surf([(0, 0)], ms, rp)[0]); L.append([0, 0, z0 + 2.0, 1.0, .9, .8, 1.1 * flash, 3.5])
    L.append([-30, -20, 14, .5, .6, .9, .06, 120])
    return L


@functools.lru_cache(1)
def _frame0():
    return render_raw(0.0)


def render(t):
    img = render_raw(t)
    if t > D - .7:
        u = eio((t - (D - .7)) / .7 * (D * FPS) / (D * FPS - 1))
        img = cv2.addWeighted(img, 1 - u, _frame0(), u, 0)
    return img


def render_raw(t):
    cam = camera(t)
    ms = world_masses(t); rp = ripples(t)
    tg = _tgt(KEYS[0], t) if t < 3 else np.zeros(3)
    rgb, dep = cloth(cam, ms, rp, lights=lights_for(t, ms, rp), style=STY, centre=(cam.C[0], cam.C[1]), Rmax=140.0, Nr=520, Na=900)
    bg = backdrop()
    empty = rgb[..., :1] < 0
    fogk = 1 - np.exp(-np.where(empty[..., 0], 1e9, dep) / 60.0)
    img = np.where(empty, bg, rgb * (1 - fogk[..., None]) + bg * fogk[..., None]).astype(np.float32)
    hp = halo_parts(t, ms, rp)
    if hp is not None:
        x, y, z, col = hp; sx, sy, zz = cam.proj(np.stack([x, y, z], 1)); img = splat(img, dep, sx, sy, zz, col, 4.0, haze=1.5)
    x, y, z = star_world(t, ms, rp)
    sx, sy, zz = cam.proj(np.stack([x, y, z], 1))
    rr_c = np.hypot(x, y) / KPC
    core = lerp(1.0, np.clip(rr_c / 7.0, .22, 1.0), eio((t - 18.5) / 2.0))
    core = core * lerp(1.0, np.clip(rr_c / 12.0, .08, 1.0), eio((t - 21.5) / 1.0) * (1 - eio((t - 27.0) / 1.5)))
    col = star_cols(t) * .021 * (arm_weight(t, x, y) * core)[:, None] * (np.clip(30.0 / np.maximum(zz, 1), .7, 1.6) * (1 - .35 * eio((t - 17.0) / 4.0)))[:, None]
    img = splat(img, dep, sx, sy, zz, col, 1.2, haze=.7)
    ripple_fronts(img, dep, cam, t, ms, rp)
    # galaxy cores and black holes
    bh, merged = bh_positions(t)
    if T_BH0 + .3 < t < T_BH:
        tt = np.linspace(max(T_BH0, t - .45), t, 40); tr = np.array([bh_positions(q)[0] for q in tt])
        for i in range(2):
            surface_curve(img, dep, cam, tr[:, i, 0], tr[:, i, 1], ms, rp, np.array([.6, .8, 1.0]) * .35, width=3, lift=.15)
    for i in range(1 if merged else 2):
        p = bh[i]; z0 = float(surf([p], ms, rp)[0])
        glow(img, cam, np.array([p[0], p[1], z0 + .3]), .35, np.array([1.0, .85, .6]) * (1.2 if i == 0 else 1.5), k=.22, size=1.0, dep=dep)
    if T_BH0 - .5 < t < T_BH:
        kk = eio((t - T_BH0 + .5) / 1.0)
        for i in range(2):
            p = bh[i]; z0 = float(surf([p], ms, rp)[0])
            glow(img, cam, np.array([p[0], p[1], z0 + .15]), .10, np.array([.75, .88, 1.0]) * 3.0, k=kk * 2.0, size=1.0)
    if T_BH - .1 < t < T_BH + 1.5:
        p = bh[0]; z0 = float(surf([p], ms, rp)[0])
        glow(img, cam, np.array([p[0], p[1], z0 + .3]), .35, np.array([.85, .92, 1.0]) * 2, k=2.2 * math.exp(-max(0, t - T_BH) * 3), size=1.5, dep=dep)
    img = bloom(img, thr=.85, k=.9) * _vignette()
    u8 = to_u8(img)[..., ::-1].copy()
    return composite_text(u8, overlay(t, cam))


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'still':
        os.makedirs('/tmp/gx', exist_ok=True)
        for a in sys.argv[2:]:
            t = float(a); cv2.imwrite(f'/tmp/gx/{t:05.1f}.jpg', render(t), [cv2.IMWRITE_JPEG_QUALITY, 90]); print('ok', t, flush=True)
    elif cmd == 'frames':
        a, b = int(sys.argv[2]), int(sys.argv[3]); out = sys.argv[4] if len(sys.argv) > 4 else 'frames'
        os.makedirs(out, exist_ok=True)
        for f in range(a, b + 1):
            p = f'{out}/{f:05d}.jpg'
            if os.path.exists(p): continue
            cv2.imwrite(p + '.tmp.jpg', render(f / FPS), [cv2.IMWRITE_JPEG_QUALITY, 93]); os.replace(p + '.tmp.jpg', p)
