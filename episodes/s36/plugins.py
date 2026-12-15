"""Short 36 "The Closest Black Hole Is Right There": its own shots (vertical 1080 x 1920).

Skies are the real sky (Yale Bright Star Catalogue + ESA Gaia EDR3 Milky Way glow) for an evening in late December,
looking south from a rooftop at 20:00 local time (computed for 22.6 N; no city is named on screen). Gaia BH21 and Gaia
BH27 sit at their catalogue positions. The black hole is our light-bending renderer (scripts/relativity/bh.c) with no
disk: BH21 is dormant, so it is drawn as a lensed star field around a dark shadow. Shot functions read api.NOW.
"""
import os, sys, math, functools, numpy as np, cv2, cairocffi as cairo

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, os.path.join(ROOT, 'scripts', 'realsky'))
from longform import api
from longform.api import put, at, ramp, ease, lerp
import sky as RS, roof as RF, overlays as OV

VW, VH = 1080, 1920
GOLD = (255, 214, 150)          # RGB for cairo overlays (OV uses RGB tuples 0..1 below)
GOLD1 = (1.0, 0.84, 0.59)
WHITE1 = (1, 1, 1)
PLACE = RS.PLACES['kolkata']    # 22.6 N: the sky geometry is computed here; nothing on screen names the city
DATE, HOUR = (2026, 12, 20), 20.0
BH21 = (32.1481625, -37.3758467)
BH27 = (264.28527987, 24.33983412)
CLIP = 'hand-green.mp4'


def setup(film): pass


def cam(az, alt, vfov, w=VW, h=VH, hour=HOUR):
    jd, lst = RS.when(PLACE, *DATE, hour)
    return RS.Cam(az, alt, vfov, w, h, PLACE.lat, lst)


@functools.lru_cache(maxsize=1)
def catalog(): return RS.load_catalog()[0]


def to_u8(img): return np.clip(img * 255, 0, 255).astype(np.uint8)


def draw(img, fn):
    """Cairo overlay on a BGR frame: fn(ctx)."""
    bgra, s, c = OV.surface(img); fn(c); s.flush(); return np.ascontiguousarray(bgra[..., :3])


def ring(c, x, y, r, a, prog=1.0, col=GOLD1, lw=5):
    if a <= 0: return
    c.new_path(); c.set_source_rgba(*col, .2 * a); c.set_line_width(lw * 3.5)
    c.arc(x, y, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * prog); c.stroke()
    c.new_path(); c.set_source_rgba(*col, a); c.set_line_width(lw)
    c.arc(x, y, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * prog); c.stroke(); c.new_path()


# ------------------------------------------------------------------ the southern sky over the roof (frame 0 and loop)
PS = 2                                   # panorama supersampling: zooms stay sharp
@functools.lru_cache(maxsize=1)
def pano_south():
    c = cam(180, 27, 76, VW * PS, VH * PS)
    img, alt = RS.render_sky(c, catalog(), mag_limit=6.2, mw_gain=0.6, glow_city=0.25)
    img = to_u8(img)
    hy = c.project_v(np.array([[0.0, -1.0, 0.0]]))[1][0]              # due south on the horizon
    roof = RF.rooftop(VW, VH, int(hy / PS + 70))
    roof = cv2.resize(roof, (VW * PS, VH * PS), interpolation=cv2.INTER_LINEAR)
    img = RF.over(img, roof)
    x, y, _ = c.project_v(c.eq_to_enu(np.array([BH21[0]]), np.array([BH21[1]])))
    return img, float(x[0]), float(y[0])


def south_view(z, fx=None, fy=None, op_roof=1.0):
    """The panorama at zoom z (1 = whole view), zooming toward (fx, fy) in panorama pixels. Returns frame + BH21 xy."""
    img, bx, by = pano_south()
    fx = bx if fx is None else fx; fy = by if fy is None else fy
    k = z / PS
    cx = lerp(VW * PS / 2, fx, min(1, (z - 1) / 2.5)) if z > 1 else VW * PS / 2
    cy = lerp(VH * PS / 2, fy, min(1, (z - 1) / 2.5)) if z > 1 else VH * PS / 2
    M = np.float32([[k, 0, VW / 2 - k * cx], [0, k, VH / 2 - k * cy]])
    out = cv2.warpAffine(img, M, (VW, VH), flags=cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR)
    return out, k * bx + M[0, 2], k * by + M[1, 2]


def sky_ring(t, d):
    """Frame 0: the real southern sky over a rooftop, already drifting; a ring draws itself on an empty patch."""
    u = min(1, t / max(d, 1e-3)); z = 1.0 + 0.09 * (1 - (1 - u) ** 2)          # fast start: motion from frame 0
    img, x, y = south_view(z)
    pulse = 1 + 0.06 * math.sin(api.NOW * 5.0)
    return draw(img, lambda c: ring(c, x, y, 62 * pulse * (1.25 - 0.25 * ease(min(1, t / 0.5))), 1.0, min(1, 0.4 + t / 0.45)))


def push_nothing(t, d):
    """'You'll see nothing': slow push into the ring. Empty sky, faint stars only."""
    u = ease(min(1, t / max(d, 1e-3)))
    img, x, y = south_view(1.05 + 2.6 * u)
    return draw(img, lambda c: ring(c, x, y, 62 * (1.05 + 2.6 * u) / 1.05, 1.0 - 0.3 * u))


# ------------------------------------------------------------------ the real hand (Debabrata's clip) under the real sky
@functools.lru_cache(maxsize=1)
def sky_up():
    c = cam(180, 42, 64, VW, VH)
    img, _ = RS.render_sky(c, catalog(), mag_limit=6.2, mw_gain=0.6, glow_city=0.15)
    x, y, _ = c.project_v(c.eq_to_enu(np.array([BH21[0]]), np.array([BH21[1]])))
    return to_u8(img), float(x[0]), float(y[0])


def hand(t, d):
    """Real footage (sky replaced): the arm points into the real star field. Sky = dark pixels of the clip."""
    fr = api.clip(CLIP, t, start=0.35, zoom=1.0 + 0.05 * t / max(d, 1e-3), cx=.5, cy=.5)
    sky, _, _ = sky_up()
    lum = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    m = np.clip((lum - 16) / 22, 0, 1)
    yy = np.linspace(0, 1, VH, dtype=np.float32)[:, None]
    m = np.maximum(m, np.clip((yy - 0.62) / 0.04, 0, 1))                 # the roof floor stays real
    m = cv2.GaussianBlur(cv2.dilate(m, np.ones((5, 5), np.uint8)), (0, 0), 2.0)[..., None]
    out = (sky.astype(np.float32) * (1 - m) + fr.astype(np.float32) * m).astype(np.uint8)
    return out


# ------------------------------------------------------------------ how high it climbs: 5 cities
CITIES = [('LONDON', 1, 'HORIZON'), ('NEW YORK', 12, None), ('DELHI', 24, None), ('LAGOS', 46, None), ('SYDNEY', 87, 'OVERHEAD')]


@functools.lru_cache(maxsize=1)
def dim_bg():
    img, _, _ = pano_south(); img = cv2.resize(img, (VW, VH), interpolation=cv2.INTER_AREA)
    return (cv2.GaussianBlur(img, (0, 0), 6) * 0.45).astype(np.uint8)


def heights(t, d):
    img = dim_bg().copy()
    def f(c):
        y0 = 440
        OV.label(c, 'FACE SOUTH · AFTER DARK', VW / 2, 350, 46, GOLD1, ease(ramp(t, 0, .3)))
        for i, (name, deg, note) in enumerate(CITIES):
            a = ease(ramp(t, 0.12 * i, 0.12 * i + 0.35)); y = y0 + i * 168
            if a <= 0: continue
            OV.label(c, name, 70, y + 18, 50, WHITE1, a, align='l')
            hx, L = 480, 300                                          # horizon line + the sight-line at the true angle
            c.set_source_rgba(1, 1, 1, .5 * a); c.set_line_width(3); c.move_to(hx, y + 60); c.line_to(hx + L, y + 60); c.stroke()
            ang = math.radians(deg) * ease(ramp(t, 0.12 * i + .1, 0.12 * i + .6)); r = 130
            ex, ey = hx + 40 + r * math.cos(ang), y + 60 - r * math.sin(ang)
            c.set_source_rgba(*GOLD1, a); c.set_line_width(5); c.move_to(hx + 40, y + 60); c.line_to(ex, ey); c.stroke()
            ring(c, ex, ey, 14, a)
            OV.label(c, note or f'{deg}°', hx + 200, y + 18, 38, GOLD1, a, align='l')
    return draw(img, f)


# ------------------------------------------------------------------ a dead star circling empty space
@functools.lru_cache(maxsize=1)
def field():
    """The real sky around BH21's position, 14 degrees tall."""
    c = cam(180, 30, 14, VW, VH)
    jd, lst = RS.when(PLACE, *DATE, HOUR)
    v = c.eq_to_enu(np.array([BH21[0]]), np.array([BH21[1]]))[0]
    alt = math.degrees(math.asin(v[2])); az = math.degrees(math.atan2(v[0], v[1])) % 360
    c = cam(az, alt, 14, VW, VH)
    img, _ = RS.render_sky(c, catalog(), mag_limit=6.2, mw_gain=1.2, glow_city=0.05, sres=1.6)
    return to_u8(img)


ORB = (VW / 2, 900, 230, 82, -0.35)      # centre x, y, semi-axes, tilt (rad): drawn, not to scale


def orbit_pt(ph):
    cx, cy, a, b, tl = ORB; x, y = a * math.cos(ph), b * math.sin(ph)
    return cx + x * math.cos(tl) - y * math.sin(tl), cy + x * math.sin(tl) + y * math.cos(tl), math.sin(ph)


def circling(t, d):
    img = field().copy()
    z = 1 + 0.06 * t / max(d, 1e-3)
    img = api.kb(img, 0, 0, z, z, (.5, 900 / VH), (.5, 900 / VH))
    ph = 2 * math.pi * api.NOW / 2.6
    def f(c):
        cx, cy, A, B, tl = ORB; a = ease(ramp(t, 0.1, 0.6))
        c.save(); c.translate(cx, cy); c.rotate(tl); c.scale(1, B / A); c.set_dash([14, 12])
        c.set_source_rgba(1, 1, 1, .35 * a); c.set_line_width(3 * A / B / 2); c.arc(0, 0, A, 0, 2 * math.pi); c.stroke(); c.restore()
        c.set_dash([])
        for k in range(14):                                          # a short trail behind the white dwarf
            x, y, _ = orbit_pt(ph - 0.06 * k)
            c.set_source_rgba(.75, .85, 1, a * (1 - k / 14) * .45); c.arc(x, y, 9 - k * .5, 0, 2 * math.pi); c.fill()
        x, y, _ = orbit_pt(ph)
        c.set_source_rgba(.85, .92, 1, a); c.arc(x, y, 11, 0, 2 * math.pi); c.fill()
        OV.label(c, 'A DEAD STAR', x, y - 34, 34, WHITE1, a)
        c.set_source_rgba(1, 1, 1, .55 * a); c.set_line_width(2)              # the empty centre: a small cross
        c.move_to(cx - 12, cy); c.line_to(cx + 12, cy); c.move_to(cx, cy - 12); c.line_to(cx, cy + 12); c.stroke()
        OV.label(c, 'ORBIT: EVERY 173 DAYS', VW / 2, 1150, 40, GOLD1, ease(ramp(t, 0.8, 1.3)))
        OV.label(c, '(WHITE DWARF)', VW / 2, 1210, 32, WHITE1, ease(ramp(t, 0.8, 1.3)) * .8)
    return draw(img, f)


# ------------------------------------------------------------------ the black hole, then its true size
@functools.lru_cache(maxsize=1)
def bh_still():
    im = cv2.imread(api.asset('bh21-lensed.png')).astype(np.float32) / 255
    im = np.clip(im ** 0.72 * 1.5, 0, 1)
    ring_ = np.zeros(im.shape[:2], np.float32); cv2.circle(ring_, (540, 960), 258, 1.0, 3, cv2.LINE_AA)
    ring_ = cv2.GaussianBlur(ring_, (0, 0), 3) * 1.6 + cv2.GaussianBlur(ring_, (0, 0), 14) * 0.9
    im = im + ring_[..., None] * np.array([0.55, 0.72, 0.95], np.float32)
    return np.clip(im * 255, 0, 255).astype(np.uint8)


def blackhole(t, d):
    """'That empty space weighs ten Suns': the empty centre becomes the lensed shadow (no disk: it is dormant),
    the white dwarf still circling; then 'a ball you could drive across in under an hour' at true scale."""
    tb = at('W5:ball-0.15') - at('L5')
    if t < tb:
        u = t / max(tb, 1e-3); im = bh_still()
        img = api.kb(im, 0, 0, 1.08 + 0.10 * u, 1.08 + 0.10 * u, (.5, .5), (.5, .5))
        img = blend_in(field_zoomed(), img, ease(ramp(t, 0, 0.6)))
        ph = 2 * math.pi * api.NOW / 2.6
        def f(c):
            cx, cy = VW / 2, VH / 2; A, B, tl = 400, 120, -0.3
            x, y = A * math.cos(ph), B * math.sin(ph)
            X, Y = cx + x * math.cos(tl) - y * math.sin(tl), cy + x * math.sin(tl) + y * math.cos(tl)
            front = math.sin(ph) > 0
            if front or abs(X - cx) > 200:
                c.set_source_rgba(.85, .92, 1, 1); c.arc(X, Y, 10, 0, 2 * math.pi); c.fill()
        return draw(img, f)
    return truescale(t - tb, d - tb)


def field_zoomed():
    img = field(); return api.kb(img, 0, 0, 1.06, 1.06, (.5, 900 / VH), (.5, 900 / VH))


def blend_in(a, b, u): return api.blend(a, b, u)


@functools.lru_cache(maxsize=1)
def roads():
    """A generic road map (no real place): grey roads on dark land, a river, a scale bar. BGR."""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, VW, VH); c = cairo.Context(s)
    c.set_source_rgb(.09, .1, .09); c.paint()
    rng = np.random.default_rng(36)
    c.set_source_rgba(.16, .22, .3, 1); c.set_line_width(26)                 # a river
    c.move_to(-20, 300); c.curve_to(300, 520, 700, 260, 1100, 640); c.stroke()
    c.set_source_rgba(.25, .26, .27, 1)                                         # a loose street grid
    for k in range(12):
        c.set_line_width(rng.uniform(2, 3.5)); x = k * 100 + rng.uniform(-30, 30)
        c.move_to(x, 0); c.line_to(x + rng.uniform(-80, 80), VH); c.stroke()
        y = 120 + k * 150 + rng.uniform(-30, 30); c.move_to(0, y); c.line_to(VW, y + rng.uniform(-60, 60)); c.stroke()
    c.set_source_rgba(.62, .55, .38, 1); c.set_line_width(9)                 # a highway
    c.move_to(-20, 520); c.line_to(1100, 500); c.stroke()
    return np.frombuffer(s.get_data(), np.uint8).reshape(VH, VW, 4)[..., :3].copy()


SCALE_KM = 60 / 760            # km per pixel: the horizon (60 km) spans 760 px


def truescale(t, d):
    img = roads().copy()
    def f(c):
        cx, cy, R = VW / 2, 870, 340
        a = ease(ramp(t, 0, 0.35))
        c.set_source_rgba(0, 0, 0, .92 * a); c.arc(cx, cy, R * a, 0, 2 * math.pi); c.fill()
        c.set_source_rgba(1, .85, .6, .6 * a); c.set_line_width(4); c.arc(cx, cy, R * a + 4, 0, 2 * math.pi); c.stroke()
        b = ease(ramp(t, 0.35, 0.8))                                     # the 60 km dimension line
        c.set_source_rgba(*GOLD1, b); c.set_line_width(5)
        c.move_to(cx - R, cy - R - 60); c.line_to(cx - R + 2 * R * b, cy - R - 60); c.stroke()
        for xx in (cx - R, cx - R + 2 * R * b):
            c.move_to(xx, cy - R - 80); c.line_to(xx, cy - R - 40); c.stroke()
        OV.label(c, '60 KM', cx, cy - R - 130, 64, GOLD1, b)
        car = ramp(t, 0.5, max(0.6, d - 0.15))                               # a car drives the 60 km at 72 km/h
        px = cx - R + 2 * R * car; yl = cy - R - 60
        c.set_source_rgba(1, 1, 1, ramp(t, 0.5, 0.7)); c.rectangle(px - 18, yl - 32, 36, 20); c.fill()
        OV.label(c, f'DRIVE: {int(round(50 * car))} MIN', cx, cy + R + 80, 46, WHITE1, ramp(t, 0.5, 0.7))
    return draw(img, f)


# ------------------------------------------------------------------ the record and the maybe-closer one
@functools.lru_cache(maxsize=1)
def deep_bg():
    img = field(); return (cv2.GaussianBlur(img, (0, 0), 3) * 0.6).astype(np.uint8)


AX0, AX1, LYMAX = 1230, 420, 1700      # axis: Earth at y=AX0, 1,700 ly at y=AX1


def ly_y(ly): return AX0 - (AX0 - AX1) * ly / LYMAX


def axis(c, a):
    c.set_source_rgba(1, 1, 1, .45 * a); c.set_line_width(3); c.move_to(300, AX0); c.line_to(300, AX1); c.stroke()
    for ly in (500, 1000, 1500):
        y = ly_y(ly); c.move_to(288, y); c.line_to(312, y); c.stroke()
        OV.label(c, f'{ly:,} LY', 270, y + 12, 28, WHITE1, .6 * a, align='r')
    c.set_source_rgba(.45, .7, 1, a); c.arc(300, AX0, 16, 0, 2 * math.pi); c.fill()
    OV.label(c, 'EARTH', 340, AX0 + 12, 36, WHITE1, a, align='l')


def marker(c, ly, title, sub, a, col=GOLD1, q=False):
    if a <= 0: return
    y = ly_y(ly)
    c.set_source_rgba(0, 0, 0, a); c.arc(300, y, 20, 0, 2 * math.pi); c.fill()
    ring(c, 300, y, 26, a, col=col)
    OV.label(c, title, 350, y + 4, 44, col, a, align='l')
    if sub: OV.label(c, sub, 350, y + 50, 30, WHITE1, .85 * a, align='l')


def record(t, d):
    img = deep_bg().copy()
    th = at('W6:harmless-0.05') - at('L6')
    def f(c):
        axis(c, ease(ramp(t, 0, 0.3)))
        old = ease(ramp(t, 0.1, 0.4)); marker(c, 1560, 'OLD RECORD · 1,560 LY', 'GAIA BH1 (2022)', old * (1 - 0.5 * ramp(t, 1.4, 2.0)), col=(1, 1, 1))
        u = ease(ramp(t, 0.3, 1.6)); ly = 1700 - (1700 - 650) * u
        marker(c, ly, f'{int(round(ly / 10) * 10):,} LY', 'GAIA BH21 · NEW RECORD' if u >= 1 else None, ease(ramp(t, 0.25, 0.4)))
        h = ease(ramp(t, th, th + 0.25))
        if h > 0:
            c.save(); c.translate(VW / 2 + 120, 330); c.rotate(-0.12); s = 1 + 0.3 * (1 - h)
            c.scale(s, s); OV.pill(c, 'HARMLESS', 0, 0, 62, (.55, 1, .7), h); c.restore()
    return draw(img, f)


def closer(t, d):
    img = deep_bg().copy()
    def f(c):
        axis(c, 1.0)
        marker(c, 1560, 'OLD RECORD · 1,560 LY', None, .45, col=(1, 1, 1))
        marker(c, 650, '650 LY', 'GAIA BH21 · CLOSEST CONFIRMED', 1.0)
        a = ease(ramp(t, 0.15, 0.6)); pulse = 0.75 + 0.25 * math.sin(api.NOW * 6)
        marker(c, 422, '422 LY?', 'NEW STUDY · NOT YET REVIEWED', a * pulse, col=(.75, .9, 1))
    return draw(img, f)


# ------------------------------------------------------------------ through the ground
def render_all(c, mag_limit=6.2):
    """render_sky without hiding stars below the horizon (the ground is drawn see-through on top)."""
    a = catalog(); img, alt = RS.milky_way(c, 0.6)
    img = img * np.array([1.0, 0.92, 0.85], np.float32)
    t = np.clip(1 - np.abs(alt) / 55, 0, 1)[..., None]
    img = img + np.array([0.075, 0.035, 0.016], np.float32) + t ** 2 * np.array([0.12, 0.08, 0.05], np.float32)
    sel = a[:, 2] <= mag_limit; ra, dec, V, K = a[sel].T
    x, y, cf = c.project_v(c.eq_to_enu(ra, dec)); col = RS.kelvin_bgr(K); stars = np.zeros_like(img)
    ok = (cf > 0) & (x > -20) & (x < c.w + 20) & (y > -20) & (y < c.h + 20)
    for xi, yi, vi, ci in zip(x[ok], y[ok], V[ok], col[ok]):
        flux = 10 ** (-0.4 * (vi - 6.2)); sig = 0.62 + 0.75 * math.log10(1 + flux); amp = min(1.3, 0.12 + 0.20 * flux ** 0.6)
        r = int(sig * 4 + 2); x0, y0 = int(round(xi)), int(round(yi))
        yy, xx = np.mgrid[y0 - r:y0 + r + 1, x0 - r:x0 + r + 1]
        g = amp * np.exp(-((xx - xi) ** 2 + (yy - yi) ** 2) / (2 * sig * sig))
        ya, yb = max(0, y0 - r), min(c.h, y0 + r + 1); xa, xb = max(0, x0 - r), min(c.w, x0 + r + 1)
        if ya < yb and xa < xb: stars[ya:yb, xa:xb] += g[ya - (y0 - r):yb - (y0 - r), xa - (x0 - r):xb - (x0 - r), None] * ci
    return img + stars, alt


@functools.lru_cache(maxsize=1)
def pano_down():
    """A tall view toward BH27 (north-west, below the horizon): +38 to -50 degrees altitude."""
    c0 = cam(180, 0, 10)
    v = c0.eq_to_enu(np.array([BH27[0]]), np.array([BH27[1]]))[0]
    az = math.degrees(math.atan2(v[0], v[1])) % 360; alt27 = math.degrees(math.asin(v[2]))
    c = cam(az, -6, 88, VW, int(VH * 1.6))
    img, alt = render_all(c); img = to_u8(img)
    ground = np.clip((-alt) / 3, 0, 1)[..., None]                       # below the horizon: a see-through ground
    tint = np.array([20, 26, 30], np.float32)
    img = (img.astype(np.float32) * (1 - 0.3 * ground) + tint * 0.3 * ground).astype(np.uint8)
    hy = c.project_v(np.array([[math.sin(math.radians(az)), math.cos(math.radians(az)), 0.0]]))[1][0]
    x, y, _ = c.project_v(c.eq_to_enu(np.array([BH27[0]]), np.array([BH27[1]])))
    return img, float(hy), float(x[0]), float(y[0]), alt27


def ground(t, d):
    img, hy, bx, by, alt27 = pano_down()
    tl = d - 0.7                                                    # last 0.7 s: back to frame 0 for the loop
    u = ease(min(1, t / max(tl - 0.6, 1e-3)))
    y_top = lerp(0, min(img.shape[0] - VH, max(0, by - 900)), u)          # the ring ends above the captions
    fr = img[int(y_top):int(y_top) + VH].copy()
    roof_op = 1 - 0.65 * u
    roof = RF.rooftop(VW, VH, int(hy - y_top + 40))
    rr = roof.copy(); rr[..., 3] = (rr[..., 3] * roof_op).astype(np.uint8)
    fr = RF.over(fr, rr)
    yy = by - y_top
    def f(c):
        a = ease(ramp(t, 0.9, 1.4)) * float(np.clip((1180 - yy) / 140, 0, 1))      # only once it is above the captions
        ring(c, bx, yy, 60, a, prog=min(1, a * 1.2), col=(.75, .9, 1))
        OV.label(c, '422 LY?', bx, yy - 90, 46, (.75, .9, 1), a)
        hyy = hy - y_top
        if 330 < hyy < 1250: OV.label(c, 'BELOW YOUR HORIZON', VW / 2, hyy + 60, 40, WHITE1, ease(ramp(t, 0.4, 0.8)))
    fr = draw(fr, f)
    if t > tl:
        f0 = sky_ring(0.0, 1.0); fr = api.blend(fr, f0, ease((t - tl) / 0.7))
    return fr


# ------------------------------------------------------------------ the claim stays on screen (top bar)
def top_bar(img, t):
    return draw(img, lambda c: OV.text(c, 'THE CLOSEST BLACK HOLE', VW / 2, 236, 66, GOLD1, 1.0))
