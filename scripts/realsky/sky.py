"""Real-sky kit, core renderer: the sky from any place and time, from the Yale Bright Star Catalogue
(positions, magnitudes, colour temperatures) plus the ESA Gaia EDR3 all-sky map for the Milky Way glow, with the
Moon (true size and phase) and planets from ephem.py. Stereographic camera with zenith up.
(First built for Short 31, Part 3; scripts/andromeda/realsky.py is that frozen copy.)

  pl = PLACES['kolkata']; jd, lst = when(pl, 2026, 12, 24, 19.5)      # local clock time
  cam = Cam(az0, alt0, vfov, w, h, pl.lat, lst)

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


# ---------------------------------------------------------------- places, time, angles
import sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ephem as EP

class Place:
    def __init__(s, name, lat, lon, tz): s.name, s.lat, s.lon, s.tz = name, lat, lon, tz
PLACES = {
    'kolkata': Place('Kolkata', 22.57, 88.36, 5.5), 'delhi': Place('Delhi', 28.61, 77.21, 5.5),
    'mumbai': Place('Mumbai', 19.08, 72.88, 5.5), 'bengaluru': Place('Bengaluru', 12.97, 77.59, 5.5),
    'new-york': Place('New York', 40.71, -74.01, -5.0), 'london': Place('London', 51.51, -0.13, 0.0),
}

def when(place, y, mo, d, local_hours):
    """Julian date (UT) and local sidereal time (deg) for a local clock time at a place."""
    jd = jd_utc(y, mo, d, local_hours - place.tz)
    return jd, lst_deg(jd, place.lon)

def screen_angle(c, ra, dec, pa):
    """Visual angle (deg, counter-clockwise, y up) on screen of position angle `pa` (east of north) at (ra, dec)."""
    x0, y0 = c.project(ra, dec); xn, yn = c.project(ra, dec + 0.2)
    xe, ye = c.project(ra + 0.2 / max(1e-6, math.cos(math.radians(dec))), dec)
    n = np.array([xn - x0, yn - y0]); n /= np.linalg.norm(n)
    e = np.array([xe - x0, ye - y0]); e /= np.linalg.norm(e)
    d = math.cos(math.radians(pa)) * n + math.sin(math.radians(pa)) * e
    return math.degrees(math.atan2(-d[1], d[0]))

def altaz(c, ra, dec):
    v = c.eq_to_enu(ra, dec)
    return math.degrees(math.asin(v[2])), math.degrees(math.atan2(v[0], v[1])) % 360

# ---------------------------------------------------------------- Moon and planets
MOON_PNG = 'assets/nasa/moon-photos/moon.png'
_moon_src = None
def bright_limb_pa(jd):
    rs, ds, _ = EP.sun(jd); rm, dm, _, _ = EP.moon(jd)
    rs, ds, rm, dm = [math.radians(v) for v in (rs, ds, rm, dm)]
    return math.degrees(math.atan2(math.cos(ds) * math.sin(rs - rm),
                                   math.sin(ds) * math.cos(dm) - math.cos(ds) * math.sin(dm) * math.cos(rs - rm))) % 360

def moon_sprite(diam_px, illum=1.0, limb_angle=0.0, earthshine=0.06):
    """BGRA Moon photo at `diam_px`, lit fraction `illum`, bright limb toward screen angle `limb_angle` (deg, CCW)."""
    global _moon_src
    if _moon_src is None:
        im = cv2.imread(MOON_PNG, cv2.IMREAD_UNCHANGED); a = im[..., 3]
        ys, xs = np.where(a > 128); _moon_src = im[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    d = max(4, int(round(diam_px)))
    m = cv2.resize(_moon_src, (d, d), interpolation=cv2.INTER_AREA).astype(np.float32)
    if illum < 0.995:
        yy, xx = (np.mgrid[0:d, 0:d].astype(np.float32) - (d - 1) / 2) / (d / 2)
        ang = math.radians(limb_angle)
        u = xx * math.cos(ang) - yy * math.sin(ang)          # along the Sun direction (screen y down)
        v = xx * math.sin(ang) + yy * math.cos(ang)
        k = 2 * illum - 1                                     # terminator: u = -k*sqrt(1-v^2)
        term = -k * np.sqrt(np.clip(1 - v * v, 0, 1))
        lit = np.clip((u - term) * d * 0.25 + 0.5, 0, 1)
        shade = earthshine + (1 - earthshine) * lit
        m[..., :3] *= shade[..., None]
    return np.clip(m, 0, 255).astype(np.uint8)

PLANETS = ('mercury', 'venus', 'mars', 'jupiter', 'saturn')
PLANET_MAG = {'mercury': -0.5, 'venus': -4.2, 'mars': 0.5, 'jupiter': -2.5, 'saturn': 0.6}
PLANET_BGR = {'mercury': (200, 210, 225), 'venus': (215, 240, 255), 'mars': (110, 150, 255), 'jupiter': (200, 228, 250), 'saturn': (160, 215, 245)}

def bodies(c, jd, which=('moon',) + PLANETS):
    """Screen positions etc. of the Moon and planets: {name: dict(x, y, alt, az, ra, dec, ...)}."""
    out = {}
    for n in which:
        if n == 'moon':
            ra, dec, dist, dia = EP.moon(jd)
            extra = dict(dist_km=dist, diam_deg=dia, illum=EP.moon_illumination(jd), limb_pa=bright_limb_pa(jd))
        else:
            ra, dec, r = EP.planet(n, jd); extra = dict(dist_au=r)
        x, y = c.project(ra, dec); alt, az = altaz(c, ra, dec)
        out[n] = dict(x=x, y=y, alt=alt, az=az, ra=ra, dec=dec, **extra)
    return out

def draw_bodies(img_u8, c, jd, which=('moon',) + PLANETS, moon_scale=1.0):
    """Paint the Moon (true size x moon_scale, real phase) and planets (bright points) onto a uint8 BGR sky."""
    B = bodies(c, jd, which)
    for n, b in B.items():
        if b['alt'] < -0.5 or not (-200 < b['x'] < c.w + 200 and -200 < b['y'] < c.h + 200): continue
        if n == 'moon':
            dpx = b['diam_deg'] * c.px_per_deg() * moon_scale
            spr = moon_sprite(dpx, b['illum'], screen_angle(c, b['ra'], b['dec'], b['limb_pa']))
            # glow
            g = np.zeros_like(img_u8); r = int(dpx * 1.8 + 30)
            cv2.circle(g, (int(b['x']), int(b['y'])), r, (60, 60, 60), -1, cv2.LINE_AA)
            g = cv2.GaussianBlur(g, (0, 0), r / 2.5); img_u8[:] = cv2.add(img_u8, cv2.convertScaleAbs(g, alpha=b['illum']))
            _paste(img_u8, spr, b['x'], b['y'])
        else:
            flux = 10 ** (-0.4 * (PLANET_MAG[n] - 1.0)); rr = 2.2 + 1.6 * math.log10(1 + flux)
            col = PLANET_BGR[n]
            cv2.circle(img_u8, (int(b['x']), int(b['y'])), int(rr * 3.2), tuple(int(v * .18) for v in col), -1, cv2.LINE_AA)
            cv2.circle(img_u8, (int(b['x']), int(b['y'])), int(rr), col, -1, cv2.LINE_AA)
    return B

def _paste(dst, spr, x, y):
    h, w = spr.shape[:2]; x0, y0 = int(round(x - w / 2)), int(round(y - h / 2))
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(dst.shape[1], x0 + w), min(dst.shape[0], y0 + h)
    if xa >= xb or ya >= yb: return
    sp = spr[ya - y0:yb - y0, xa - x0:xb - x0]; al = sp[..., 3:4].astype(np.float32) / 255
    dst[ya:yb, xa:xb] = (dst[ya:yb, xa:xb] * (1 - al) + sp[..., :3] * al).astype(np.uint8)
