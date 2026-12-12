"""Real-sky renderer: the evening sky from a place and time, from the Yale Bright Star Catalogue
(positions, magnitudes, colour temperatures) plus the Gaia EDR3 all-sky map for the Milky Way glow.
Stereographic camera with zenith up. Used by Part 3 (find Andromeda).

  cam = Cam(az0, alt0, vfov, w, h, lat, lst)
  img = render_sky(cam)            # float32 BGR 0..1 (stars + Milky Way + sky gradient)
  x, y = cam.project(ra, dec)      # screen position of a catalogue object
"""
import json, math, os, numpy as np, cv2

CAT = os.environ.get('BSC5', 'assets/catalog/bsc5-short.json')
GAIA = 'assets/nasa/gaia/gaia-edr3-sky-equirect-2k.png'
D = np.pi / 180

def _ra(s):
    h, m, x = s.replace('h', '').replace('m', '').replace('s', '').split()
    return (float(h) + float(m) / 60 + float(x) / 3600) * 15
def _dec(s):
    p = s.replace('°', ' ').replace('′', ' ').replace('″', ' ').split()
    g = -1 if p[0].startswith('-') else 1
    return g * (abs(float(p[0])) + float(p[1]) / 60 + float(p[2]) / 3600)

def load_catalog():
    rows = []
    for r in json.load(open(CAT)):
        try:
            rows.append((_ra(r['RA']), _dec(r['Dec']), float(r['V']), float(r.get('K') or 6000), r['HR']))
        except (KeyError, ValueError):
            pass
    a = np.array([r[:4] for r in rows], np.float64)
    return a, [r[4] for r in rows]

def jd_utc(y, mo, d, h):
    if mo <= 2: y -= 1; mo += 12
    A = y // 100; B = 2 - A + A // 4
    return int(365.25 * (y + 4716)) + int(30.6001 * (mo + 1)) + d + B - 1524.5 + h / 24
def lst_deg(jd, lon):
    return (280.46061837 + 360.98564736629 * (jd - 2451545.0) + lon) % 360

# J2000 equatorial -> galactic
RG = np.array([[-0.0548755604, -0.8734370902, -0.4838350155],
               [0.4941094279, -0.4448296300, 0.7469822445],
               [-0.8676661490, -0.1980763734, 0.4559837762]])

class Cam:
    def __init__(s, az0, alt0, vfov, w, h, lat, lst, roll=0.0):
        s.w, s.h, s.lat, s.lst = w, h, lat, lst
        s.k = (h / 2) / (2 * math.tan(vfov * D / 4))  # px per stereographic unit
        f = s._enu(alt0, az0); z = np.array([0, 0, 1.0])
        r = np.cross(f, z); r /= np.linalg.norm(r); u = np.cross(r, f)
        c, sn = math.cos(roll * D), math.sin(roll * D)
        s.f, s.r, s.u = f, c * r + sn * u, -sn * r + c * u
    @staticmethod
    def _enu(alt, az):  # east, north, up
        alt, az = np.asarray(alt) * D, np.asarray(az) * D
        return np.stack([np.cos(alt) * np.sin(az), np.cos(alt) * np.cos(az), np.sin(alt)], -1)
    def eq_to_enu(s, ra, dec):
        H = (s.lst - np.asarray(ra)) * D; d = np.asarray(dec) * D; p = s.lat * D
        x = -np.cos(d) * np.sin(H)                                  # east
        y = np.sin(d) * np.cos(p) - np.cos(d) * np.sin(p) * np.cos(H)  # north
        z = np.sin(d) * np.sin(p) + np.cos(d) * np.cos(p) * np.cos(H)  # up
        return np.stack([x, y, z], -1)
    def enu_to_eq(s, v):
        p = s.lat * D; e, n, z = v[..., 0], v[..., 1], v[..., 2]
        dec = np.arcsin(np.clip(z * np.sin(p) + n * np.cos(p), -1, 1))
        H = np.arctan2(-e, z * np.cos(p) - n * np.sin(p))
        return (s.lst - H / D) % 360, dec / D
    def project_v(s, v):
        cf = v @ s.f; cr = v @ s.r; cu = v @ s.u
        k = 2 / (1 + np.clip(cf, -0.999, 1))
        return s.w / 2 + s.k * k * cr, s.h / 2 - s.k * k * cu, cf
    def project(s, ra, dec):
        x, y, cf = s.project_v(s.eq_to_enu(ra, dec)); return x, y
    def unproject_grid(s):
        ys, xs = np.mgrid[0:s.h, 0:s.w].astype(np.float32)
        X = (xs - s.w / 2) / s.k; Y = (s.h / 2 - ys) / s.k; q = (X * X + Y * Y) / 4
        cf = (1 - q) / (1 + q); sc = 1 / (1 + q)
        return cf[..., None] * s.f + (sc * X)[..., None] * s.r + (sc * Y)[..., None] * s.u
    def px_per_deg(s): return s.k * D  # near the centre

def kelvin_bgr(K):
    K = np.clip(K, 2500, 25000) / 100
    K = np.where(np.abs(K - 66) < 1e-3, 66.01, K); Km = np.maximum(K - 60, 1.0)
    r = np.where(K <= 66, 255, 329.7 * Km ** -0.1332)
    g = np.where(K <= 66, 99.47 * np.log(K) - 161.1, 288.1 * Km ** -0.0755)
    b = np.where(K >= 66, 255, np.where(K <= 19, 0, 138.5 * np.log(K - 10) - 305.0))
    c = np.clip(np.stack([b, g, r], -1), 0, 255) / 255
    c = 0.55 * c + 0.45  # stars look whiter to the eye; keep a hint of colour
    return c / c.max(-1, keepdims=True)

def milky_way(cam, gain=1.0):
    v = cam.unproject_grid()
    ra, dec = cam.enu_to_eq(v)
    rr, dd = ra * D, dec * D
    eq = np.stack([np.cos(dd) * np.cos(rr), np.cos(dd) * np.sin(rr), np.sin(dd)], -1)
    g = eq @ RG.T
    l = np.degrees(np.arctan2(g[..., 1], g[..., 0])); b = np.degrees(np.arcsin(np.clip(g[..., 2], -1, 1)))
    l = np.where(l > 180, l - 360, l)
    m = cv2.imread(GAIA)
    mh, mw = m.shape[:2]
    # diffuse glow only: remove the map's point stars, then soften
    mg = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    mg = cv2.GaussianBlur(mg, (0, 0), 1.6)
    mx = ((0.5 - l / 360) * mw).astype(np.float32); my = ((0.5 - b / 180) * mh).astype(np.float32)
    out = cv2.remap(mg, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_WRAP).astype(np.float32) / 255
    out = np.clip((out - 0.10) / 0.9, 0, 1) ** 1.25 * gain
    alt = np.degrees(np.arcsin(np.clip(v[..., 2], -1, 1)))
    return out, alt

def render_sky(cam, cat=None, mag_limit=6.2, mw_gain=0.55, star_gain=1.0, glow_city=0.0, sres=None):
    a = cat if cat is not None else load_catalog()[0]
    img, alt = milky_way(cam, mw_gain)
    img = img * np.array([1.0, 0.92, 0.85], np.float32)  # slightly cool
    # sky gradient: deep blue up high, lighter near the horizon (+ optional orange city glow)
    t = np.clip(1 - alt / 55, 0, 1)[..., None]
    grad = np.array([0.075, 0.035, 0.016], np.float32) + t ** 2 * np.array([0.12, 0.08, 0.05], np.float32)
    city = np.clip(1 - alt / 28, 0, 1)[..., None] ** 2.2 * np.array([0.10, 0.22, 0.42], np.float32) * glow_city
    img = img + grad + city
    sel = a[:, 2] <= mag_limit
    ra, dec, V, K = a[sel].T
    x, y, cf = cam.project_v(cam.eq_to_enu(ra, dec))
    va = cam.eq_to_enu(ra, dec)[:, 2] > -0.02
    ok = (cf > 0) & va & (x > -20) & (x < cam.w + 20) & (y > -20) & (y < cam.h + 20)
    col = kelvin_bgr(K)
    ppd = cam.px_per_deg()
    sres = sres if sres is not None else max(1.0, ppd / 22)
    stars = np.zeros_like(img)
    for xi, yi, vi, ci in zip(x[ok], y[ok], V[ok], col[ok]):
        flux = 10 ** (-0.4 * (vi - 6.2))           # 1 at the naked-eye limit
        sig = (0.62 + 0.75 * math.log10(1 + flux)) * sres
        amp = min(1.3, 0.12 + 0.20 * flux ** 0.6) * star_gain
        r = int(sig * 4 + 2); x0, y0 = int(round(xi)), int(round(yi))
        if x0 + r < 0 or y0 + r < 0 or x0 - r >= cam.w or y0 - r >= cam.h: continue
        yy, xx = np.mgrid[y0 - r:y0 + r + 1, x0 - r:x0 + r + 1]
        g = amp * np.exp(-((xx - xi) ** 2 + (yy - yi) ** 2) / (2 * sig * sig))
        if flux > 6:  # soft halo on the brightest
            g = g + 0.09 * min(1, flux / 40) * np.exp(-((xx - xi) ** 2 + (yy - yi) ** 2) / (2 * (sig * 3.2) ** 2))
        ya, yb = max(0, y0 - r), min(cam.h, y0 + r + 1); xa, xb = max(0, x0 - r), min(cam.w, x0 + r + 1)
        stars[ya:yb, xa:xb] += g[ya - (y0 - r):yb - (y0 - r), xa - (x0 - r):xb - (x0 - r), None] * ci
    img = img + stars
    return img, alt

def tonemap(img):
    return np.clip(img * 255, 0, 255).astype(np.uint8)
