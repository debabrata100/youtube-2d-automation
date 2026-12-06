#!/usr/bin/env python3
"""Render the "how we really move" helix footage (1080x1920 image sequence).

Phases (seconds):
  0-3   myth: planets orbit in a plane perpendicular to travel and trail behind the Sun
  3-6   morph to the real geometry: orbit plane 59.5 deg from the travel direction,
        planets centred on the Sun (no lag)
  6-15  real; Earth highlighted, others dimmed; June 2 at 9 s, Dec 2 at 13 s

Time scale: 1 simulated year = 8 s. Loops are squeezed (real helix pitch is
~49 AU per year for a 1 AU orbit; here PITCH_PX per year vs R_EARTH_PX).

Writes f_00000.jpg.. and camera.json (per frame: sun/earth screen xy, earth
galactic speed km/s, earth offset along travel in AU, sim date).
"""
import argparse, json, math, os
from datetime import date, timedelta
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H, FPS = 1080, 1920, 30
SS = 2  # supersample
YEAR_S = 8.0
JUNE2_S = 9.0
R_EARTH_PX = 330.0
PITCH_PX = 1000.0  # sun travel per simulated year (screen-ish px)
TRAIL_YEARS = 1.45
SUN_V, ORB_V = 232.0, 29.8
TILT_FROM_NORMAL = math.radians(30.5)  # travel dir is 59.5 deg from ecliptic plane

PLANETS = [  # name, a(AU), period(yr), colour, phase0, size
    ("mercury", 0.387, 0.2408, (190, 185, 180), 1.1, 5),
    ("venus", 0.723, 0.6152, (240, 215, 160), 2.6, 7),
    ("earth", 1.0, 1.0, (90, 170, 255), None, 11),
    ("mars", 1.524, 1.881, (235, 120, 80), 4.2, 7),
]


def norm(v):
    return v / np.linalg.norm(v)


def rot(axis, ang):
    a = norm(axis)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * K @ K


# simulated time (years, 0 = June 2 2026) per story second: constant 1/8 yr/s, but with dwells so the June and
# December labels hold while the narration talks about them. Piecewise keys, smoothstep between them.
TIME_KEYS = [(5.8, -0.2), (7.0, -0.003), (11.5, 0.035), (12.7, 0.475), (14.8, 0.545), (15.7, 0.6)]


def _pchip_slopes(xs, ys):
    h = [b - a for a, b in zip(xs, xs[1:])]
    dl = [(ys[i + 1] - ys[i]) / h[i] for i in range(len(h))]
    m = [1 / YEAR_S] + [0.0] * (len(xs) - 2) + [1 / YEAR_S]     # match the constant rate at both ends
    for i in range(1, len(xs) - 1):
        if dl[i - 1] * dl[i] <= 0: m[i] = 0.0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / dl[i - 1] + w2 / dl[i])
    return m


_TX, _TY = [k[0] for k in TIME_KEYS], [k[1] for k in TIME_KEYS]
_TM = _pchip_slopes(_TX, _TY)


def sim_years(ts):
    """Monotone cubic through TIME_KEYS (smooth speed changes), constant 1/8 yr/s outside."""
    if ts <= _TX[0]: return _TY[0] + (ts - _TX[0]) / YEAR_S
    if ts >= _TX[-1]: return _TY[-1] + (ts - _TX[-1]) / YEAR_S
    i = max(j for j in range(len(_TX) - 1) if _TX[j] <= ts)
    h = _TX[i + 1] - _TX[i]; u = (ts - _TX[i]) / h
    h00, h10, h01, h11 = 2*u**3 - 3*u**2 + 1, u**3 - 2*u**2 + u, -2*u**3 + 3*u**2, u**3 - u**2
    return h00 * _TY[i] + h10 * h * _TM[i] + h01 * _TY[i + 1] + h11 * h * _TM[i + 1]


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


# world: d = travel direction = +Y. h = +Z (toward camera side), x right.
D = np.array([0.0, 1.0, 0.0])
Hz = np.array([0.0, 0.0, -1.0])  # normal tilts toward camera
N_REAL = norm(math.cos(TILT_FROM_NORMAL) * D + math.sin(TILT_FROM_NORMAL) * (0.35 * np.array([1.0, 0, 0]) + 0.94 * Hz))
AX = norm(np.cross(D, N_REAL))
ANG = math.acos(float(np.dot(D, N_REAL)))
E1R = norm(D - np.dot(D, N_REAL) * N_REAL)
E2R = np.cross(N_REAL, E1R)
E1M = rot(AX, -ANG) @ E1R
E2M = rot(AX, -ANG) @ E2R

# camera: looks at sun (origin) from below-front, slightly elevated so myth circles open up
ELEV = math.radians(30)
CAM_DIST = 3000.0
CAM_NEAR, CAM_FAR = 1750.0, 3000.0   # frame 0 close (the vortex fills the screen), pulling back during the morph


def cam_dist(ts):
    return CAM_NEAR + (CAM_FAR - CAM_NEAR) * smooth((ts - 2.4) / 3.8)
FOCAL = 2050.0
CAM = np.array([0.0, CAM_DIST * math.sin(-0.0) + 0, 0.0])
cam_pos = np.array([0.0, CAM_DIST * math.sin(ELEV) * 0.0, -CAM_DIST])
# rotate camera about X so it looks slightly down the travel axis (behind the sun visible below)
R_CAM = rot(np.array([1.0, 0, 0]), -ELEV)
SUN_SCREEN = (540.0, 640.0)


def project(P):
    """P: (...,3) world rel. sun -> screen xy, depth."""
    Q = P @ R_CAM.T
    z = Q[..., 2] + CAM_DIST
    s = FOCAL / z
    x = SUN_SCREEN[0] + Q[..., 0] * s
    y = SUN_SCREEN[1] - Q[..., 1] * s
    return x, y, z


def basis(m):
    R = rot(AX, ANG * m)
    return R @ E1M, R @ E2M


def planet_pos(p, t, t_now, m):
    """Position of planet p at sim time t (years), relative to sun at t_now."""
    name, a, per, col, ph0, size = p
    e1, e2 = basis(m)
    if ph0 is None:  # earth: velocity along d max at June 2 -> theta=-pi/2
        th = -math.pi / 2 + 2 * math.pi * (t - JUNE2_S / YEAR_S) / per
    else:
        th = ph0 + 2 * math.pi * t / per
    th = np.asarray(th)
    r = a * R_EARTH_PX
    lag = 1.25 * r * (1 - m)
    sun_off = (t - t_now) * PITCH_PX
    pos = (r * np.cos(th))[..., None] * e1 + (r * np.sin(th))[..., None] * e2
    pos = pos + ((sun_off - lag))[..., None] * D if np.ndim(th) else pos + (sun_off - lag) * D
    return pos, th


def make_stars(n=520, seed=7):
    rng = np.random.default_rng(seed)
    P = np.stack([rng.uniform(-2600, 2600, n), rng.uniform(-3200, 3200, n), rng.uniform(-1500, 4500, n)], 1)
    b = rng.uniform(0.25, 1.0, n) ** 2
    return P, b


def render(out, frames, preview=False):
    os.makedirs(out, exist_ok=True)
    stars, sb = make_stars()
    cam = []
    sw, sh = W * SS, H * SS
    for f in frames:
        ts = f / FPS
        t = sim_years(ts) + JUNE2_S / YEAR_S
        global CAM_DIST
        CAM_DIST = cam_dist(ts)
        m = smooth((ts - 3.0) / 3.0)
        focus = smooth((ts - 6.5) / 1.0)  # dim non-earth
        line_a = smooth((ts - 7.0) / 0.8) * (1 - smooth((ts - 14.2) / 0.6))
        img = Image.new("RGB", (sw, sh), (0, 0, 0))
        dr = ImageDraw.Draw(img)
        # stars stream downward (camera follows the sun)
        sp = stars.copy()
        sp[:, 1] = ((sp[:, 1] - t * PITCH_PX * 0.55 + 3200) % 6400) - 3200
        x, y, z = project(sp)
        for xi, yi, zi, bi in zip(x, y, z, sb):
            if zi <= 100:
                continue
            v = int(40 + 150 * bi * min(1, 3000 / zi))
            rr = max(0.6, 1.6 * bi) * SS
            dr.ellipse([xi * SS - rr, yi * SS - rr, xi * SS + rr, yi * SS + rr], fill=(v, v, min(255, v + 12)))
        glow = Image.new("RGB", (sw, sh), (0, 0, 0))
        gd = ImageDraw.Draw(glow)
        # sun's own path (straight, behind)
        tt = np.linspace(t - TRAIL_YEARS * 1.3, t, 60)
        sx, sy, _ = project(((tt - t) * PITCH_PX)[:, None] * D)
        for i in range(len(tt) - 1):
            a = (i / len(tt)) ** 1.5
            c = tuple(int(v * a * 0.45) for v in (255, 200, 120))
            dr.line([sx[i] * SS, sy[i] * SS, sx[i + 1] * SS, sy[i + 1] * SS], fill=c, width=2 * SS)
        # "level of the sun" dashed line (perpendicular to travel through sun)
        if line_a > 0.01:
            lx0, ly0, _ = project(np.array([-520.0, 0, 0]))
            lx1, ly1, _ = project(np.array([520.0, 0, 0]))
            nd = 40
            for i in range(nd):
                if i % 2:
                    continue
                u0, u1 = i / nd, (i + 1) / nd
                c = tuple(int(v * line_a * 0.55) for v in (255, 220, 170))
                dr.line([(lx0 + (lx1 - lx0) * u0) * SS, (ly0 + (ly1 - ly0) * u0) * SS,
                         (lx0 + (lx1 - lx0) * u1) * SS, (ly0 + (ly1 - ly0) * u1) * SS], fill=c, width=2 * SS)
        rec = {"f": f}
        heads = []
        for p in PLANETS:
            name, a, per, col, ph0, size = p
            dim = 1.0 if name == "earth" else 1.0 - 0.72 * focus
            tt = np.linspace(t - TRAIL_YEARS, t, 260)
            pos, th = planet_pos(p, tt, t, m)
            px, py, pz = project(pos)
            for i in range(len(tt) - 1):
                a_ = (i / (len(tt) - 1)) ** 1.6 * dim
                c = tuple(int(v * a_) for v in col)
                wdt = (5 if name == "earth" else 3) * SS
                dr.line([px[i] * SS, py[i] * SS, px[i + 1] * SS, py[i + 1] * SS], fill=c, width=wdt)
                if name == "earth":
                    gd.line([px[i] * SS, py[i] * SS, px[i + 1] * SS, py[i + 1] * SS], fill=tuple(int(v * a_ * 0.8) for v in col), width=10 * SS)
            heads.append((pz[-1], px[-1], py[-1], col, size, dim, name, th[-1]))
        # sun
        heads.append((CAM_DIST, SUN_SCREEN[0], SUN_SCREEN[1], (255, 240, 205), 15, 1.0, "sun", 0))
        for zz, hx, hy, col, size, dim, name, th in sorted(heads, key=lambda h: -h[0]):
            r = size * SS * (CAM_FAR / zz)
            c = tuple(int(v * (0.35 + 0.65 * dim)) for v in col)
            dr.ellipse([hx * SS - r, hy * SS - r, hx * SS + r, hy * SS + r], fill=c)
            gr = r * (3.2 if name == "sun" else 2.6)
            gd.ellipse([hx * SS - gr, hy * SS - gr, hx * SS + gr, hy * SS + gr], fill=tuple(int(v * dim * 0.9) for v in col))
            if name == "earth":
                rec["earth"] = [round(hx, 1), round(hy, 1)]
                vel = -math.sin(th) * float(np.dot(basis(m)[0], D)) + math.cos(th) * float(np.dot(basis(m)[1], D))
                rec["earthKms"] = round(SUN_V + ORB_V * vel, 2)
                e1, e2 = basis(m)
                rec["earthAheadAU"] = round(math.cos(th) * float(np.dot(e1, D)) + math.sin(th) * float(np.dot(e2, D)), 3)
        rec["sun"] = list(SUN_SCREEN)
        d0 = date(2026, 6, 2) + timedelta(days=(t - JUNE2_S / YEAR_S) * 365.25)
        rec["date"] = d0.isoformat()
        rec["morph"] = round(m, 3)
        g = glow.resize((sw // 4, sh // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(9)).resize((sw, sh), Image.BILINEAR)
        g2 = glow.resize((sw // 2, sh // 2), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3)).resize((sw, sh), Image.BILINEAR)
        arr = np.asarray(img, np.float32) + np.asarray(g, np.float32) * 1.1 + np.asarray(g2, np.float32) * 0.6
        out_img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).resize((W, H), Image.LANCZOS)
        out_img.save(os.path.join(out, f"f_{f:05d}.jpg"), quality=92)
        cam.append(rec)
        if preview:
            print(f, rec)
    return cam


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--frames", default="")
    ap.add_argument("--seconds", type=float, default=15.0)
    a = ap.parse_args()
    if a.frames:
        fr = [int(x) for x in a.frames.split(",")]
        render(a.out, fr, preview=True)
    else:
        cam = render(a.out, range(int(a.seconds * FPS)))
        json.dump({"fps": FPS, "yearSeconds": YEAR_S, "frames": cam}, open(os.path.join(a.out, "camera.json"), "w"))
