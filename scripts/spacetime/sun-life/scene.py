"""Our Sun's whole life on the spacetime cloth (wordless Short). Illustration, not to scale.
World coordinates: our Sun at the origin. The film loops: at the end our white dwarf sits at the origin and the next
star's cloud at -DELTA; at frame 0 the cloud sits at the origin and the previous star's white dwarf at +DELTA.
Run: python3 scene.py still T [T ...] | frames A B [dir] | events"""
import sys as _s, os as _o; _s.path.insert(0, _o.path.join(_o.path.dirname(_o.path.abspath(__file__)), '..'))  # shared engine.py
import sys, os, math, json, functools
import numpy as np, cv2
import cairocffi as cairo
from engine import *

D = 52.0
DELTA = np.array([5.5, 12.0])

# ---------------------------------------------------------------- the timeline (nominal seconds)
T_IGNITE = 4.2
T_NOW = 12.0
T_RG0, T_RG1 = 19.0, 26.5
T_LOSS0 = 22.0
PUFFS = (28.3, 30.3, 32.3)
T_COL0, T_COL1 = 34.0, 35.6
T_FADE0, T_FADE1 = 42.5, 47.0
M0 = 4.5

PL = [  # name, r0, radius, mass, colour A, colour B, form time
    ('MERCURY', 1.75, .10, .03, (.50, .47, .44), (.32, .30, .29), 6.4),
    ('VENUS',   2.35, .16, .06, (.92, .78, .50), (.80, .62, .38), 7.0),
    ('EARTH',   3.05, .17, .07, (.10, .30, .78), (.20, .55, .25), 7.5),
    ('MARS',    3.85, .12, .04, (.78, .34, .16), (.55, .22, .10), 7.9),
    ('JUPITER', 5.70, .42, .35, (.86, .72, .54), (.62, .45, .32), 6.0),
    ('SATURN',  7.30, .35, .25, (.90, .80, .58), (.75, .64, .44), 6.6),
    ('URANUS',  8.80, .24, .12, (.60, .88, .92), (.50, .78, .85), 8.4),
    ('NEPTUNE', 10.1, .23, .12, (.28, .48, .96), (.20, .36, .80), 8.8),
]


def sun_mass(t):
    if t < T_IGNITE: return lerp(.4, M0, eio(t / T_IGNITE))
    return M0 * (1 - .33 * eio((t - T_LOSS0) / 6.0) - .13 * eio((t - 28.0) / 5.5))


def sun_R(t):
    if t < T_IGNITE: return 0.0
    r = .62 * (1 + .07 * eio((t - 14.5) / 4.5))
    r = lerp(r, 3.4, eio((t - T_RG0) / (T_RG1 - T_RG0)) ** 1.3)
    for p, to in zip(PUFFS, (2.6, 1.9, 1.2)):                         # each shell blown off leaves a smaller star
        r = lerp(r, to, eio((t - p) / 1.1))
    return lerp(r, .075, eio((t - T_COL0) / (T_COL1 - T_COL0)))


def sun_soft(t):
    if t < T_IGNITE: return lerp(5.0, 1.5, eio(t / T_IGNITE))
    s = max(sun_R(t) * 1.05, 1.5 * (1 - eio((t - T_COL0) / (T_COL1 - T_COL0))))
    return max(s, .35)


def orbit_scale(t): return M0 / max(sun_mass(t), .5) if t > T_IGNITE else 1.0


def dryness(t): return eio((t - 15.8) / 3.0)


@functools.lru_cache(None)
def swallowed_at(i):
    if PL[i][0] not in ('MERCURY', 'VENUS'): return None
    for f in np.arange(T_RG0, 33, 1 / 60):
        r = PL[i][1] * orbit_scale(f)
        if sun_R(f) >= r - .05: return float(f)
    return None


def planet_state(i, t):
    name, r0, rad, m, ca, cb, tf = PL[i]
    if t < tf: return None
    sw = swallowed_at(i)
    if sw is not None and t >= sw: return None
    r = r0 * orbit_scale(t)
    k = .62 * (3.05 / r0) ** 1.5
    tt = t - .55 * max(0.0, min(t, 15.0) - 10.0)                      # the time-lapse slows around "now"
    ang = 1.3 + 2.1 * i + k * tt * 2 * math.pi / 6.0 * (orbit_scale(t) ** -1.5)
    grow = eio((t - tf) / 1.2)
    a = 1 - eio((t - T_FADE0 - .3 * i) / (T_FADE1 - T_FADE0))
    if a <= .01: return None
    return np.array([r * math.cos(ang), r * math.sin(ang)]), rad * grow, a


def cloud_mass(tau):
    if tau >= 0: return sun_mass(tau)
    return .4 * eio((tau + 9.0) / 7.0)


def world_masses(t):
    ms = [(0.0, 0.0, sun_mass(t), sun_soft(t))]
    for i in range(len(PL)):
        st = planet_state(i, t)
        if st is None: continue
        (x, y), R, a = st
        ms.append((x, y, PL[i][3] * a * min(1, R / PL[i][2]), max(.28, R * 1.6)))
    if t < 14.0:  ms.append((DELTA[0], DELTA[1], sun_mass(D), sun_soft(D)))
    if t > 40.0:  ms.append((-DELTA[0], -DELTA[1], cloud_mass(t - D), 5.0))
    return ms


def ripples(t):
    rs = []
    def add(x, y, t0, amp):
        if 0 < t - t0 < 9: rs.append((x, y, t - t0, amp))
    add(0, 0, T_IGNITE, .45)
    for p in PUFFS: add(0, 0, p, .30)
    add(0, 0, T_COL0 + 1.2, .5)
    for i in range(2):
        sw = swallowed_at(i)
        if sw:
            st = planet_state(i, sw - 1 / 60)
            if st: add(st[0][0], st[0][1], sw, .12)
    return rs


# ---------------------------------------------------------------- gas
N_CLOUD = 22000


@functools.lru_cache(1)
def _cloud_seed():
    rng = np.random.default_rng(11)
    u = rng.random(N_CLOUD)
    r = 1.6 + 5.2 * u ** .85
    arm = rng.integers(0, 3, N_CLOUD)
    a = arm * 2 * math.pi / 3 + 1.9 * np.log(r) + rng.normal(0, .42, N_CLOUD)
    h = rng.normal(.95, .45, N_CLOUD).clip(.15, 2.6)
    hue = rng.random(N_CLOUD); b = rng.uniform(.3, 1.0, N_CLOUD); ring = rng.random(N_CLOUD)
    return r, a, h, hue, b, ring


def cloud_particles(tau, ox=0.0, oy=0.0):
    """tau: time since this star's cloud phase began (frame 0 = 0; negative while it gathers)."""
    if tau < -9 or tau > 11.5: return None
    r0, a0, h0, hue, b, ring = _cloud_seed()
    c = eio((tau + 9) / 8.0) if tau < 0 else 1.0
    u = eio(tau / T_IGNITE) if tau > 0 else 0.0
    shrink = lerp(1.18, 1.0, c) if tau < 0 else 1.0
    r = r0 * shrink * (1 - .6 * u)
    v = eio((tau - T_IGNITE) / 3.0) if tau > T_IGNITE else 0.0
    rd = lerp(r, 1.3 + ring * 10.5, v)
    ang = a0 + .22 * tau * (2.6 / np.maximum(r, .9)) ** 1.5 + v * 2.4 * (3.0 / np.maximum(rd, .8)) ** 1.5 * (tau - T_IGNITE) * .25
    h = h0 * (1 - .72 * u) * (1 - .85 * v)
    x = ox + rd * np.cos(ang); y = oy + rd * np.sin(ang)
    al = np.full(N_CLOUD, c * (1.0 - .55 * v))
    al *= 1 - eio((tau - 8.5) / 3.0)
    eaten = (r0 < 3.2) & (tau > T_IGNITE - .6)
    al[eaten] *= 1 - eio((tau - T_IGNITE + .6) / .6)
    col = np.stack([lerp(.62 + .30 * hue, 1.0, v), lerp(.55 + .20 * hue, .74, v), lerp(.95 - .35 * hue, .50, v)], 1)
    dens = (1 - .6 * u) ** 1.6 + .25 * v                            # the same gas packed tighter must not blow out
    return x, y, h, col * (b * al * min(1.0, dens))[:, None] * .30


def cloud_light(tau, ox=0.0, oy=0.0, z=0.0):
    I = .6 * eio((tau + 9) / 9.0) if tau < 0 else .6 + 1.6 * eio(tau / T_IGNITE)
    return [ox, oy, z + 1.0, .9, .45, .8, I, 3.5]


N_NEB = 9000
DRIFT_LEN = 11.0


@functools.lru_cache(1)
def _neb_seed():
    rng = np.random.default_rng(23)
    shell = rng.integers(0, 3, N_NEB)
    a = rng.uniform(0, 2 * math.pi, N_NEB); el = rng.normal(0, .30, N_NEB)
    j = rng.normal(1, .06, N_NEB); b = rng.uniform(.4, 1, N_NEB)
    lobe = 1 + .35 * np.cos(2 * a)                                     # a bipolar, slightly pinched nebula
    return shell, a, el, j * lobe, b


def nebula_particles(t, ox=0.0, oy=0.0):
    shell, a, el, j, b = _neb_seed()
    t0s = np.array(PUFFS)[shell]
    age = np.maximum(t - t0s, 0)
    on = t > t0s
    if not on.any(): return None
    start = np.array([sun_R(p - .01) for p in PUFFS])[shell]
    r = (start * .95 + (1.3 + .35 * shell) * age ** .8) * j
    x = ox + r * np.cos(a) * np.cos(el); y = oy + r * np.sin(a) * np.cos(el); h = .8 + np.abs(r * np.sin(el)) * .5
    drift = (j * 997 % 1.0) < .45
    dd = DRIFT_LEN * eio((t - 40.0) / 14.0) * (.7 + .6 * ((j * 313) % 1.0))
    dvec = -DELTA / np.linalg.norm(DELTA)
    x = x + drift * dd * dvec[0]; y = y + drift * dd * dvec[1]
    fresh = np.exp(-age / 1.2)
    glow_ = (np.exp(-age / 16.0) * .75 + fresh * 1.2) * on
    glow_ = glow_ * np.where(drift, 1.6 * (1 - eio((t - 52.0) / 9.0)) + .0, 1.0)
    lit = .45 + .55 * eio((t - T_COL0 - .5) / 2.5)
    teal = np.array([.25, .95, .85]); pink = np.array([1.0, .32, .42]); gold = np.array([1.0, .62, .28])
    tone = np.where(shell[:, None] == 0, gold, np.where(shell[:, None] == 1, pink, teal))
    return x, y, h, tone * (b * glow_ * lit)[:, None] * .55


# ---------------------------------------------------------------- camera
KEYS = [  # t, az, el, D, tgt, f
    (0.0,  -1.75, .66, 15.5, (0.0, 0.0, -1.0), 1450),
    (4.2,  -1.82, .56, 13.0, (0.0, 0.0, -1.6), 1450),
    (9.0,  -2.02, .48, 16.5, (0.0, 0.0, -1.0), 1450),
    (12.2, -2.15, .36, 7.6,  'earth', 1500),
    (14.6, -2.22, .38, 8.0,  'earth', 1500),
    (18.4, -2.40, .40, 13.0, 'earth2', 1450),
    (24.0, -2.58, .30, 19.0, (0.0, 0.0, .6), 1450),
    (29.5, -2.75, .55, 24.0, (0.0, 0.0, -1.0), 1450),
    (33.6, -2.85, .70, 17.0, (0.0, 0.0, -2.0), 1450),
    (36.0, -2.92, .95, 15.0, (0.0, 0.0, -3.5), 1450),
    (39.0, -3.35, 1.46, 11.0, (0.0, 0.0, -5.5), 1500),
    (42.2, -4.10, 1.48, 10.0, (0.0, 0.0, -6.0), 1500),
    (45.2, -3.30, .72, 19.0, (0.0, 0.0, -1.5), 1450),
    (D,    -1.75, .66, 15.5, (-DELTA[0], -DELTA[1], -1.0), 1450),
]


def _tgt(k, t):
    v = k[4]
    if v in ('earth', 'earth2'):
        st = planet_state(2, t)
        p = st[0] if st else np.zeros(2)
        z = float(surf([p], world_masses(t))[0]) + .2
        w = .9 if v == 'earth' else .45
        return np.array([p[0] * w, p[1] * w, z * w])
    return np.array(v, float)


def camera(t):
    for i in range(len(KEYS) - 1):
        a, b = KEYS[i], KEYS[i + 1]
        if a[0] <= t <= b[0]:
            u = eio((t - a[0]) / (b[0] - a[0]))
            az = lerp(a[1], b[1], u); el = lerp(a[2], b[2], u)
            Dd = math.exp(lerp(math.log(a[3]), math.log(b[3]), u))
            tg = lerp(_tgt(a, t), _tgt(b, t), u); f = lerp(a[5], b[5], u)
            return Cam(az, el, Dd, tg, f, cy=.54)
    k = KEYS[-1]; return Cam(k[1], k[2], k[3], _tgt(k, t), k[5], cy=.54)


# ---------------------------------------------------------------- the star's light
def star_look(t):
    if t < T_IGNITE: return (1, .5, .8), 0.0, 3.0
    fl = math.exp(-max(0, t - T_IGNITE) * 1.6) * 6
    c = np.array([1.0, .74, .46]); I = 3.2 + fl; F = 1.8
    b = eio((t - 14.5) / 4.5); c = lerp(c, np.array([1.0, .84, .64]), b); I += 1.0 * b
    g = eio((t - T_RG0) / (T_RG1 - T_RG0)); c = lerp(c, np.array([1.0, .38, .14]), g); I = lerp(I, 6.5, g); F = lerp(F, 4.2, g)
    h = eio((t - PUFFS[0]) / (T_COL0 - PUFFS[0])); c = lerp(c, np.array([1.0, .70, .55]), h); F = lerp(F, 2.6, h)
    w = eio((t - T_COL0) / (T_COL1 - T_COL0)); c = lerp(c, np.array([.72, .84, 1.0]), w); I = lerp(I, 3.0, w); F = lerp(F, 5.5, w)
    I *= 1 - .5 * eio((t - 41.0) / 9.0)
    I += 9 * math.exp(-max(0, t - T_COL1) * 2.0) * (t > T_COL0 + .8)
    return tuple(c), I, F


def key_light(t):
    k = eio((t - 6.0) / 4.0) * (1 - eio((t - 41.0) / 5.0))
    return [-22, -8, 2.5, .55, .65, .95, .45 * k, 60]


# ---------------------------------------------------------------- spheres
def _rays(cam, x0, y0, x1, y1):
    ys, xs = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    d = cam.fw[None, None] + ((xs + .5 - cam.cx) / cam.f)[..., None] * cam.rt[None, None] - ((ys + .5 - cam.cy) / cam.f)[..., None] * cam.up[None, None]
    return xs, ys, d / np.linalg.norm(d, axis=2, keepdims=True)


def _noise(u, v, seed, oct=4):
    out = np.zeros_like(u); amp = 1.0; tot = 0
    for o in range(oct):
        k = 2 ** o
        out += amp * (np.sin(u * k * 3.1 + seed * 1.7 + np.sin(v * k * 2.3 + seed)) * np.cos(v * k * 2.9 - seed * .7 + np.cos(u * k * 1.9)))
        tot += amp; amp *= .55
    return out / tot


def sphere(img, dep, cam, P, R, kind, t, light_pos=None, light_col=(1, 1, 1), alpha=1.0, extra=None):
    sx, sy, z = cam.proj(P)
    if z < .2 or R <= 0: return
    rp = cam.f * R / z
    if rp < .4: return
    x0, x1 = int(max(0, sx - rp - 2)), int(min(W, sx + rp + 3)); y0, y1 = int(max(0, sy - rp - 2)), int(min(H, sy + rp + 3))
    if x1 <= x0 or y1 <= y0: return
    xs, ys, d = _rays(cam, x0, y0, x1, y1)
    oc = (cam.C - np.asarray(P)).astype(np.float32)
    b = d @ oc; c = float(oc @ oc) - R * R
    disc = b * b - c
    hit = disc > 0
    tt = -b - np.sqrt(np.maximum(disc, 0))
    Hp = cam.C[None, None] + d * tt[..., None]
    N = (Hp - np.asarray(P)[None, None]) / R
    vd = tt * (d @ cam.fw.astype(np.float32))
    rr = np.sqrt((xs + .5 - sx) ** 2 + (ys + .5 - sy) ** 2)
    cov = np.clip(rp - rr + .5, 0, 1) * hit * alpha
    cov = cov * (vd < dep[y0:y1, x0:x1] + 1e-3)
    if not cov.any(): return
    nx, ny, nz = N[..., 0], N[..., 1], N[..., 2]
    mu = np.clip(-(N * d).sum(2), 0, 1)
    if kind in ('sun', 'giant', 'dwarf'):
        lc = np.array(light_col)
        lon = np.arctan2(ny, nx) + t * .12
        if kind == 'giant':
            n = _noise(lon * 3.2, nz * 5.5, 3.0 + t * .05, 3) * .5 + .5
            n2 = _noise(lon * 9, nz * 14, 9.0, 2) * .5 + .5
            hot = np.array([1.25, .50, .16]); cool = np.array([.55, .10, .03])
            cells = np.clip(n * 1.25 - .1 + .25 * n2, 0, 1)[..., None]
            base = (cool * (1 - cells) + hot * cells) * (.35 + .65 * mu[..., None] ** .6)
            tint = np.array(lc) / max(lc[0], 1e-3)
            base = base * (.6 + .4 * tint) * 1.25
        elif kind == 'dwarf':
            base = np.array([2.6, 3.0, 3.8]) * (.7 + .3 * mu[..., None])
        else:
            n = _noise(lon * 9, nz * 14, 1.0, 4) * .5 + .5
            base = lc * (1.45 + .75 * n[..., None]) * (.50 + .50 * mu[..., None] ** .5)
        col = base
    else:
        name, ca, cb, dry = extra
        lon = np.arctan2(ny, nx) + t * 1.5
        lat = nz
        if name in ('JUPITER', 'SATURN'):
            bands = np.sin(lat * (14 if name == 'JUPITER' else 10) + _noise(lon * 2, lat * 3, 5.0, 2) * .8) * .5 + .5
            alb = np.array(ca) * (1 - bands[..., None]) + np.array(cb) * bands[..., None]
        elif name == 'EARTH':
            land = (_noise(lon * 2.0, lat * 2.6, 7.0, 4) > .18)[..., None]
            alb = np.where(land, np.array(cb), np.array(ca))
            cl = np.clip(_noise(lon * 4 + t * .3, lat * 6, 2.0, 3) - .25, 0, 1)[..., None] * 1.3 * (1 - dry)
            alb = alb * (1 - cl) + .9 * cl
            n = _noise(lon * 5, lat * 6, 4.0, 3)[..., None] * .5 + .5
            alb = alb * (1 - dry) + (np.array([.62, .44, .30]) * (.75 + .45 * n)) * dry
        else:
            n = _noise(lon * 3, lat * 4, len(name), 3)[..., None] * .5 + .5
            alb = np.array(ca) * (1 - n) + np.array(cb) * n
        L = np.asarray(light_pos, np.float32)[None, None] - Hp
        L /= np.linalg.norm(L, axis=2, keepdims=True)
        dif = np.clip((N * L).sum(2), 0, 1)
        rim = (1 - mu) ** 3
        col = alb * (np.array(light_col) * (.06 + 1.5 * dif[..., None])) + .02 + rim[..., None] * np.array([.10, .14, .22]) * .5
    sl = img[y0:y1, x0:x1]
    img[y0:y1, x0:x1] = sl * (1 - cov[..., None]) + col * cov[..., None]
    upd = cov > .5
    dd = dep[y0:y1, x0:x1]; dd[upd] = np.minimum(dd[upd], vd[upd])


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


def orbit_trail(img, dep, cam, masses, rip, r, alpha, col=(.75, .82, 1.0)):
    if alpha <= .01: return
    a = np.linspace(0, 2 * math.pi, 400)
    X = r * np.cos(a); Y = r * np.sin(a)
    Z = surf(np.stack([X, Y], 1), masses, rip) + .02
    sx, sy, z = cam.proj(np.stack([X, Y, Z], 1))
    xi = np.clip(np.nan_to_num(sx).astype(int), 0, W - 1); yi = np.clip(np.nan_to_num(sy).astype(int), 0, H - 1)
    ok = (z > .2) & (z < dep[yi, xi] + .25)
    layer = np.zeros((H, W), np.float32)
    for i in range(len(a) - 1):
        if ok[i] and ok[i + 1]:
            cv2.line(layer, (int(sx[i] * 4), int(sy[i] * 4)), (int(sx[i + 1] * 4), int(sy[i + 1] * 4)), 1.0, 2, cv2.LINE_AA, 2)
    img += cv2.GaussianBlur(layer, (0, 0), .8)[..., None] * np.array(col, np.float32) * alpha


def ring(img, dep, cam, P, R, a):
    n = 220; ang = np.linspace(0, 2 * math.pi, n); tilt = .45
    layer = np.zeros((H, W), np.float32)
    for rr, w in ((1.6, .5), (1.9, .7), (2.2, .4)):
        X = P[0] + rr * R * np.cos(ang); Y = P[1] + rr * R * np.sin(ang) * math.cos(tilt); Z = P[2] + rr * R * np.sin(ang) * math.sin(tilt)
        sx, sy, z = cam.proj(np.stack([X, Y, Z], 1))
        for i in range(n - 1):
            xi, yi = int(np.clip(sx[i], 0, W - 1)), int(np.clip(sy[i], 0, H - 1))
            if z[i] < dep[yi, xi] + .05:
                cv2.line(layer, (int(sx[i] * 4), int(sy[i] * 4)), (int(sx[i + 1] * 4), int(sy[i + 1] * 4)), w, 2, cv2.LINE_AA, 2)
    img += cv2.GaussianBlur(layer, (0, 0), .7)[..., None] * np.array([.9, .8, .6], np.float32) * a


# ---------------------------------------------------------------- text
FONT = 'Oswald'


def _txt(c, st, x, y, size, rgb=(1, 1, 1), a=1.0, bold=True):
    if a <= .01: return
    c.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)
    xb, yb, w, h, xa, ya = c.text_extents(st)
    xx = x - w / 2 - xb
    c.move_to(xx + 2, y + 3); c.set_source_rgba(0, 0, 0, .6 * a); c.show_text(st)
    c.move_to(xx, y); c.set_source_rgba(*rgb, a); c.show_text(st)


def age_text(t):
    if t < T_IGNITE: return 'A COLD GAS CLOUD FALLS IN', ''
    if t < 15.0:
        g = 4.6 * eio((t - T_IGNITE) / (T_NOW - T_IGNITE)) ** 1.3
        if g < 1: return f'AGE: {int(g * 1000):d} MILLION YEARS', ''
        return f'AGE: {g:.1f} BILLION YEARS', ('YOU ARE HERE' if t > T_NOW - .4 else '')
    if t < T_RG0:
        g = lerp(4.6, 5.7, eio((t - 15.0) / 4.0)); return f'AGE: {g:.1f} BILLION YEARS', ''
    if t < 28.0:
        g = lerp(5.7, 12.2, eio((t - T_RG0) / (T_RG1 - T_RG0))); return f'AGE: {g:.1f} BILLION YEARS', ''
    if t < 44.0: return 'AGE: 12.3 BILLION YEARS', ''
    if t < D - 3.2: return 'BILLIONS OF YEARS LATER', ''
    return 'A COLD GAS CLOUD FALLS IN', ''


LABELS = [  # t0, t1, title, sub, anchor
    (5.0, 8.6, 'A STAR IS BORN', 'GRAVITY SQUEEZED THE CLOUD UNTIL IT IGNITED', 'sun'),
    (9.2, 11.8, 'PLANETS SETTLE IN', 'EACH ONE RIDES THE SLOPE OF THE DENT', None),
    (12.0, 15.4, 'EARTH', 'YOU ARE HERE', 'earth'),
    (16.2, 19.4, 'EARTH DRIES OUT', 'A BRIGHTER SUN BOILS THE OCEANS AWAY', 'earth'),
    (21.8, 25.8, 'RED GIANT · 200× WIDER', 'SAME MASS, SO THE CLOTH FAR AWAY BARELY CHANGES', None),
    (26.4, 29.9, 'IT LOSES HALF ITS MASS', 'THE DENT GETS SHALLOWER · EVERY ORBIT WIDENS', None),
    (30.3, 33.8, 'EARTH: SWALLOWED, OR SPARED?', 'SCIENTISTS STILL DISAGREE', 'earth'),
    (36.0, 42.0, 'WHITE DWARF', 'HALF THE SUN\u2019S MASS, THE SIZE OF EARTH', None),
    (44.8, 50.6, 'ITS ASHES DRIFT ON', 'AND BUILD THE NEXT STAR', None),
]


def anchor_point(anc, t):
    ms = world_masses(t)
    if anc == 'sun':
        z = float(surf([(0, 0)], ms)[0]); return np.array([0, 0, z + max(sun_R(t), .1) * 1.6])
    if anc == 'earth':
        st = planet_state(2, t)
        if not st: return None
        p = st[0]; z = float(surf([p], ms)[0]); return np.array([p[0], p[1], z + .35])


def overlay(t, cam):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    _txt(c, "OUR SUN'S WHOLE LIFE", W / 2, 196, 74)
    _txt(c, 'ON THE FABRIC OF SPACETIME', W / 2, 250, 34, (1, .80, .45), .95, False)
    age, sub = age_text(t)
    _txt(c, age, W / 2, 330, 46, (1, 1, 1), .95)
    if sub: _txt(c, sub, W / 2, 378, 30, (.75, .88, 1.0), .95)
    _txt(c, 'ILLUSTRATION · NOT TO SCALE', W / 2, H - 70, 22, (1, 1, 1), .45, False)
    for (t0, t1, a, b, anc) in LABELS:
        u = min(eio((t - t0) / .45), 1 - eio((t - t1 + .45) / .45))
        if u <= .01: continue
        ly = 520
        if anc:
            p = anchor_point(anc, t)
            if p is not None:
                sx, sy, z = cam.proj(p)
                if z > .3 and 40 < sx < W - 40 and ly + 80 < sy < H - 150:
                    c.set_source_rgba(1, 1, 1, .6 * u); c.set_line_width(2.2)
                    c.move_to(sx, sy - 14); c.line_to(W / 2, ly + 58); c.stroke()
                    c.arc(sx, sy - 10, 4, 0, 2 * math.pi); c.fill()
                    _two(c, a, b, W / 2, ly, u); continue
        _two(c, a, b, W / 2, ly, u)
    for i in range(2):
        sw = swallowed_at(i)
        if sw and -0.1 < t - sw < 1.8:
            u = min(eio((t - sw + .1) / .3), 1 - eio((t - sw - 1.4) / .4))
            _txt(c, f'{PL[i][0]}: SWALLOWED', W / 2, 640 + 52 * i, 36, (1, .62, .42), u)
    s.flush()
    return s


def _two(c, a, b, x, y, u):
    _txt(c, a, x, y, 42, (1, 1, 1), u)
    _txt(c, b, x, y + 40, 27, (1, .82, .52), u, False)


def composite_text(u8, s):
    a = np.frombuffer(s.get_data(), np.uint8).reshape(H, W, 4).astype(np.float32) / 255
    return (u8.astype(np.float32) * (1 - a[..., 3:4]) + a[..., :3] * 255).clip(0, 255).astype(np.uint8)


# ---------------------------------------------------------------- one frame
STY = dict(base=(.42, .47, .58), sheen=(.05, .07, .12), sky=(.045, .055, .08), gnd=(.006, .007, .012),
           fog=(.03, .037, .066), fogD=1e6, gridStr=.34, weave=.05, ao=.03, spec=.12)


@functools.lru_cache(1)
def _vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    v = 1 - .45 * (((xx - W / 2) / (W * .75)) ** 2 + ((yy - H * .52) / (H * .62)) ** 2)
    return np.clip(v, .35, 1)[..., None]


def render(t):
    cam = camera(t)
    ms = world_masses(t); rp = ripples(t)
    zc = float(surf([(0, 0)], ms, rp)[0])
    R = sun_R(t)
    lc, I, F = star_look(t)
    sink = .55 if R > 1.0 else 1.0
    spos = np.array([0, 0, zc + R * sink])
    lights = []
    if t < T_IGNITE: lights.append(cloud_light(t, 0, 0, zc))
    else: lights.append([0, 0, spos[2] + (.3 if R < .3 else 0), *lc, I, F])
    if t < 14:
        zr = float(surf([DELTA], ms, rp)[0]); lc2, I2, F2 = star_look(D); lights.append([DELTA[0], DELTA[1], zr + .1, *lc2, I2, F2])
    if t > D - 12:
        zn = float(surf([-DELTA], ms, rp)[0]); lights.append(cloud_light(t - D, -DELTA[0], -DELTA[1], zn))
    lights.append(key_light(t))
    rgb, dep = cloth(cam, ms, rp, lights=lights, style=STY, centre=(0, 0), Rmax=44.0)
    bg = backdrop()
    empty = rgb[..., :1] < 0
    fogk = 1 - np.exp(-np.where(empty[..., 0], 1e9, dep) / 21.0)
    img = np.where(empty, bg, rgb * (1 - fogk[..., None]) + bg * fogk[..., None]).astype(np.float32)

    for parts in (cloud_particles(t), cloud_particles(t - D, -DELTA[0], -DELTA[1]) if t > D - 12 else None,
                  nebula_particles(t), nebula_particles(t + D, DELTA[0], DELTA[1]) if t < 14 else None):
        if parts is None: continue
        x, y, h, col = parts
        z = surf(np.stack([x, y], 1), ms, rp) + h
        sx, sy, zz = cam.proj(np.stack([x, y, z], 1))
        img = splat(img, dep, sx, sy, zz, col, 1.6, haze=.9)

    tr_a = eio((t - 8.0) / 3.0) * (1 - eio((t - 40.0) / 4.0))
    for i in range(len(PL)):
        st = planet_state(i, t)
        if st is None: continue
        orbit_trail(img, dep, cam, ms, rp, PL[i][1] * orbit_scale(t), tr_a * .35 * st[2],
                    col=(.7, .8, 1.0) if PL[i][0] != 'EARTH' else (.5, .85, 1.0))

    if R > 0:
        kind = 'sun' if R < 1.0 and t < T_RG1 else ('dwarf' if t > T_COL0 + .4 and R < .5 else ('giant' if R >= .5 else 'sun'))
        sphere(img, dep, cam, spos, R, kind, t, light_col=lc)
        gk = {'sun': .55, 'giant': .30, 'dwarf': 1.0}[kind]
        glow(img, cam, spos, max(R, .25), np.array(lc) * (.9 if kind != 'dwarf' else 2.0), k=gk, size=1.0 if kind != 'dwarf' else 6.0, dep=dep)
        if kind == 'dwarf':
            look_down = eio((-cam.fw[2] - .93) / .06)
            if look_down > 0: glow(img, cam, spos, .25, np.array(lc) * 1.2, k=.12 * look_down * (1 - .5 * eio((t - 41) / 9)), size=5.0)
    if t < T_IGNITE + .1:
        u = eio((t - (T_IGNITE - .7)) / .7)
        if u > 0: glow(img, cam, np.array([0, 0, zc + .6]), .5, np.array([1.0, .8, .6]) * 3, k=u * 2.0, size=1.2, dep=dep)
    if t < 14:
        zr = float(surf([DELTA], ms, rp)[0]); pp = np.array([DELTA[0], DELTA[1], zr + sun_R(D)])
        sphere(img, dep, cam, pp, sun_R(D), 'dwarf', t)
        glow(img, cam, pp, .25, np.array(star_look(D)[0]) * 2.0, k=1.0 * (1 - .5 * eio((D - 41) / 9)), size=6.0, dep=dep)
    for i in range(len(PL)):
        st = planet_state(i, t)
        if st is None: continue
        (px, py), Rp, a = st
        if Rp <= 0: continue
        pz = float(surf([(px, py)], ms, rp)[0]) + Rp
        sphere(img, dep, cam, np.array([px, py, pz]), Rp, 'planet', t, light_pos=spos,
               light_col=np.array(lc) * min(1.6, .5 + I / 4), alpha=a, extra=(PL[i][0], PL[i][4], PL[i][5], dryness(t)))
        if PL[i][0] == 'SATURN': ring(img, dep, cam, np.array([px, py, pz]), Rp, a)
    for i in range(2):
        sw = swallowed_at(i)
        if sw and 0 < t - sw < 1.2:
            st = planet_state(i, sw - 1 / 60)
            if st:
                (px, py), Rp, _ = st; pz = float(surf([(px, py)], ms, rp)[0]) + .2
                glow(img, cam, np.array([px, py, pz]), .25, (1.0, .6, .3), k=3 * math.exp(-(t - sw) * 3), size=2)

    img = bloom(img, thr=.85, k=.9) * _vignette()
    u8 = to_u8(img)[..., ::-1].copy()
    return composite_text(u8, overlay(t, cam))


def events():
    ev = [dict(t=T_IGNITE, kind='ignite')]
    for i in range(len(PL)): ev.append(dict(t=PL[i][6], kind='form', planet=PL[i][0]))
    for i in range(2):
        sw = swallowed_at(i)
        if sw: ev.append(dict(t=sw, kind='swallow', planet=PL[i][0]))
    for p in PUFFS: ev.append(dict(t=p, kind='puff'))
    ev.append(dict(t=T_COL0 + .2, kind='collapse'))
    return sorted(ev, key=lambda e: e['t'])


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'still':
        os.makedirs('/tmp/sl', exist_ok=True)
        for a in sys.argv[2:]:
            t = float(a); cv2.imwrite(f'/tmp/sl/{t:05.1f}.jpg', render(t), [cv2.IMWRITE_JPEG_QUALITY, 90]); print('ok', t, flush=True)
    elif cmd == 'frames':
        a, b = int(sys.argv[2]), int(sys.argv[3]); out = sys.argv[4] if len(sys.argv) > 4 else 'frames'
        os.makedirs(out, exist_ok=True)
        for f in range(a, b + 1):
            p = f'{out}/{f:05d}.jpg'
            if os.path.exists(p): continue
            cv2.imwrite(p + '.tmp.jpg', render(f / 30.0), [cv2.IMWRITE_JPEG_QUALITY, 93]); os.replace(p + '.tmp.jpg', p)
    elif cmd == 'events':
        print(json.dumps(events(), indent=1))
