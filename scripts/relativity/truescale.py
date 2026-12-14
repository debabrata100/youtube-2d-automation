"""True-scale comparisons for long video 2 (scenes 10, 19, 25, 31). Every size is drawn from real radii in km, so the
picture itself is the proof. Each shot is a function of t (seconds) with a short reveal, returning a BGR uint8 frame.

  gps(t)       Earth with the ISS orbit (400 km) and the GPS shell (20,200 km), satellites moving       (scene 10)
  sun(t)       the Sun with Earth as a dot, then 109 Earths laid across its diameter                     (scene 19)
  sirius_b(t)  Sirius B beside Earth: a Sun's worth of mass, a planet's size                             (scene 25)
  ns_city(t)   a 2.08-Sun neutron star (24.7 km) laid on a generic night city at the same scale          (scene 31)

Images: NASA Earth and Sun discs (RGBA) from assets/nasa/moon-photos; everything else is drawn, and labelled as such.
CLI: python3 scripts/relativity/truescale.py OUTDIR [t]   -> writes one still per shot.
"""
import sys, math, pathlib, functools, numpy as np, cv2, cairocffi as cairo
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from longform import kinetic as K

W, H = 1920, 1080
R_EARTH, R_SUN, R_SIRIUSB, R_NS = 6371.0, 695700.0, 5850.0, 12.35
GPS_ALT, ISS_ALT = 20200.0, 400.0
AMBER = (92, 196, 255)            # BGR of the toolkit accent
ASSETS = [ROOT / 'assets/nasa/moon-photos', pathlib.Path('/mnt/user-data/uploads/youtube-2d-automation/assets/nasa/moon-photos')]


def ease(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)


@functools.lru_cache(8)
def disc(name):
    """Load an RGBA disc photo -> (image, centre x, centre y, disc radius in px). The radius comes from the fully
    opaque part, so any halo in the image (the Sun's corona glow) stays outside it."""
    for d in ASSETS:
        p = d / f'{name}.png'
        if p.exists():
            im = cv2.imread(str(p), cv2.IMREAD_UNCHANGED); ys, xs = np.where(im[..., 3] >= 250)
            return im, (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2, (xs.max() - xs.min() + ys.max() - ys.min()) / 4
    raise FileNotFoundError(name)


def sprite(im, r_px=None):
    """Wrap a square RGBA sprite whose disc fills half its width (our drawings) in disc()'s format."""
    h, w = im.shape[:2]; return im, w / 2, h / 2, (r_px or w / 4)


def paste_disc(frame, d, cx, cy, r, alpha=1.0):
    """Composite disc d (from disc()/sprite()) so its disc has radius r px at (cx, cy). Works for discs far larger
    or far smaller than the source."""
    im, x0, y0, rd = d; k = r / rd
    if k < 0.5:                                                            # shrink in one clean step first
        f = k * 2; im = cv2.resize(im, None, fx=f, fy=f, interpolation=cv2.INTER_AREA); x0, y0, rd, k = x0 * f, y0 * f, rd * f, 0.5
    M = np.float32([[1 / k, 0, x0 - cx / k], [0, 1 / k, y0 - cy / k]])   # output pixel -> source pixel
    hx, hy = im.shape[1] / 2 * k + 2, im.shape[0] / 2 * k + 2            # bounding box in the frame
    ccx, ccy = cx + (im.shape[1] / 2 - x0) * k, cy + (im.shape[0] / 2 - y0) * k
    a0, b0 = max(0, int(ccy - hy)), max(0, int(ccx - hx)); a1, b1 = min(frame.shape[0], int(ccy + hy) + 1), min(frame.shape[1], int(ccx + hx) + 1)
    if a1 <= a0 or b1 <= b0: return
    M[0, 2] += b0 / k; M[1, 2] += a0 / k
    spr = cv2.warpAffine(im, M, (b1 - b0, a1 - a0), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    al = spr[..., 3:4].astype(np.float32) / 255 * alpha
    reg = frame[a0:a1, b0:b1].astype(np.float32)
    frame[a0:a1, b0:b1] = (reg * (1 - al) + spr[..., :3].astype(np.float32) * al).astype(np.uint8)


class Overlay:
    """Antialiased vector layer (cairo), composited onto a BGR frame."""
    def __init__(self):
        self.s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); self.c = cairo.Context(self.s)
        self.c.set_line_cap(cairo.LINE_CAP_ROUND)

    def rgba(self, bgr, a=1.0): self.c.set_source_rgba(bgr[2] / 255, bgr[1] / 255, bgr[0] / 255, a)

    def circle(self, x, y, r, bgr, a=1.0, width=None, dash=None, fill=False):
        c = self.c; c.new_path(); c.arc(x, y, r, 0, 2 * math.pi); self.rgba(bgr, a)
        if fill: c.fill(); return
        c.set_line_width(width or 2); c.set_dash(dash or []); c.stroke(); c.set_dash([])

    def ellipse(self, x, y, rx, ry, rot, bgr, a, width, frac=1.0):
        c = self.c; c.save(); c.translate(x, y); c.rotate(rot); c.scale(rx, ry); c.new_path()
        c.arc(0, 0, 1, 0, 2 * math.pi * frac); c.restore(); self.rgba(bgr, a); c.set_line_width(width); c.stroke()

    def line(self, x0, y0, x1, y1, bgr, a=1.0, width=2):
        c = self.c; c.new_path(); c.move_to(x0, y0); c.line_to(x1, y1); self.rgba(bgr, a); c.set_line_width(width); c.stroke()

    def onto(self, frame):
        buf = np.ndarray((H, W, 4), np.uint8, self.s.get_data()).astype(np.float32)   # premultiplied BGRA
        al = buf[..., 3:4] / 255
        return np.clip(frame.astype(np.float32) * (1 - al) + buf[..., :3], 0, 255).astype(np.uint8)


def text(frame, s, x, y, size, bgr=(255, 255, 255), align='left', font='oswald', weight=500, a=1.0):
    """Static label with a soft dark shadow; (x, y) = anchor at the cap top."""
    f = K.font(font, size, weight); w = f.getlength(s)
    x0 = x - w / 2 if align == 'center' else (x - w if align == 'right' else x)
    pad = size; im = Image.new('RGBA', (int(w) + 2 * pad, int(size * 1.6) + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((pad, pad), s, font=f, fill=(bgr[2], bgr[1], bgr[0], 255))
    spr = np.array(im).astype(np.float32); spr = spr[..., [2, 1, 0, 3]]
    sh = cv2.GaussianBlur(spr[..., 3], (0, 0), size * 0.12)
    X0, Y0 = int(x0) - pad, int(y) - pad - int(size * 0.18)
    h_, w_ = spr.shape[:2]
    a0, b0, a1, b1 = max(0, Y0), max(0, X0), min(H, Y0 + h_), min(W, X0 + w_)
    if a1 <= a0 or b1 <= b0: return frame
    sl = (slice(a0 - Y0, a1 - Y0), slice(b0 - X0, b1 - X0))
    reg = frame[a0:a1, b0:b1].astype(np.float32)
    sa = (sh[sl] / 255 * 0.75 * a)[..., None]; reg = reg * (1 - sa)
    ta = (spr[sl][..., 3] / 255 * a)[..., None]; reg = reg * (1 - ta) + spr[sl][..., :3] * ta
    frame[a0:a1, b0:b1] = reg.astype(np.uint8)
    return frame


def scale_bar(ov, frame, x, y, km, px_per_km, label, a=1.0):
    L = km * px_per_km
    ov.line(x, y, x + L, y, (255, 255, 255), 0.85 * a, 3)
    for xx in (x, x + L): ov.line(xx, y - 9, xx, y + 9, (255, 255, 255), 0.85 * a, 3)
    return lambda fr: text(fr, label, x + L / 2, y + 16, 30, align='center', a=a)


@functools.lru_cache(2)
def stars_bg(seed=7):
    rng = np.random.default_rng(seed); bg = np.zeros((H, W, 3), np.uint8)
    n = 1400; xs, ys = rng.integers(0, W, n), rng.integers(0, H, n); b = (rng.power(6, n) * 150).astype(int)
    for x, y, v in zip(xs, ys, b): bg[y, x] = (min(255, v + 25), v, v)
    return cv2.GaussianBlur(bg, (0, 0), 0.6)


# ---------------------------------------------------------------- scene 10: GPS shell at true scale
def gps(t=6.0):
    fr = stars_bg().copy(); cx, cy = W * 0.5, H * 0.52
    r_shell_km = R_EARTH + GPS_ALT; ppk = 470 / r_shell_km; Re = R_EARTH * ppk
    paste_disc(fr, disc('earth'), cx, cy, Re)
    ov = Overlay(); post = []
    a_iss = ease((t - 0.5) / 0.8); a_gps = ease((t - 1.8) / 1.2)
    ov.circle(cx, cy, (R_EARTH + ISS_ALT) * ppk, (120, 230, 255), 0.9 * a_iss, 2.5)
    # six GPS orbital planes, 55 degrees inclined, seen at an angle: drawn as ellipses on the shell
    rs = r_shell_km * ppk
    for k in range(6):
        rot = k * math.pi / 6; ov.ellipse(cx, cy, rs, rs * 0.42, rot, (255, 200, 120), 0.32 * a_gps, 1.6, frac=ease((t - 1.8 - 0.12 * k) / 1.0))
    ov.circle(cx, cy, rs, (255, 200, 120), 0.75 * a_gps, 2.5, dash=[10, 8])
    for k in range(6):                                   # four satellites per plane, moving
        rot = k * math.pi / 6
        for j in range(4):
            th = 2 * math.pi * j / 4 + 0.35 * k + 0.12 * t
            ex, ey = rs * math.cos(th), rs * 0.42 * math.sin(th)
            x = cx + ex * math.cos(rot) - ey * math.sin(rot); y = cy + ex * math.sin(rot) + ey * math.cos(rot)
            ov.circle(x, y, 5.5, (255, 235, 200), 0.95 * a_gps, fill=True)
    post.append(scale_bar(ov, fr, 80, H - 170, 10000, ppk, '10,000 KM', a=a_gps))
    fr = ov.onto(fr)
    for p in post: fr = p(fr)
    fr = text(fr, 'ISS · 400 KM UP', cx + (R_EARTH + ISS_ALT) * ppk * 0.72 + 18, cy - (R_EARTH + ISS_ALT) * ppk * 0.72 - 40, 30, (255, 235, 180), a=a_iss)
    fr = text(fr, 'GPS · 20,200 KM UP', cx + rs * 0.70 + 20, cy - rs * 0.70 - 30, 38, AMBER, weight=600, a=a_gps)
    fr = text(fr, 'TRUE SCALE', W - 80, H - 100, 30, (200, 200, 200), align='right', a=a_gps)
    return fr


# ---------------------------------------------------------------- scene 19: the Sun and 109 Earths
def sun(t=6.0):
    fr = np.zeros((H, W, 3), np.uint8); fr[:] = (6, 4, 4)
    Rs = 455; cx, cy = W * 0.40, H * 0.5; ppk = Rs / R_SUN; Re = R_EARTH * ppk
    paste_disc(fr, disc('sun'), cx, cy, Rs)
    ov = Overlay()
    ex, ey = cx + Rs + 230, cy                           # Earth beside the Sun, true size
    a1 = ease((t - 0.6) / 0.6)
    ov.circle(ex, ey, Re + 16, (255, 255, 255), 0.8 * a1, 2)
    ov.line(ex + Re + 18, ey - 14, ex + 90, ey - 90, (255, 255, 255), 0.7 * a1, 2)
    # 109 Earths across the diameter, appearing left to right
    n = int(round(R_SUN / R_EARTH)); a2 = (t - 2.2) / 2.4
    for i in range(n):
        if a2 * n < i: break
        x = cx - Rs + (2 * i + 1) * (Rs / n); ov.circle(x, cy, Re * 0.92, (230, 170, 90), 0.95, fill=True)
    fr = ov.onto(fr)
    paste_disc(fr, disc('earth'), ex, ey, max(Re, 2.2))
    fr = text(fr, 'EARTH', ex + 96, ey - 130, 40, AMBER, weight=600, a=a1)
    fr = text(fr, 'TRUE SCALE', ex + 96, ey - 82, 28, (210, 210, 210), a=a1)
    if a2 > 0: fr = text(fr, f'{min(n, int(a2 * n) + 1)} EARTHS ACROSS', cx, cy + Rs + 40 - 10, 44, (255, 255, 255), align='center', weight=600, a=ease(a2 * 3))
    fr = text(fr, '333,000 × EARTH’S MASS', W - 80, 70, 46, AMBER, align='right', weight=600, a=ease((t - 0.2) / 0.6))
    return fr


# ---------------------------------------------------------------- scene 25: Sirius B beside Earth
def white_dwarf(r, T=25000):
    """Our drawing of a white dwarf: blue-white disc with limb darkening and a glow (labelled as a drawing)."""
    s = int(r * 4); y, x = np.mgrid[:s, :s].astype(np.float32); d = np.hypot(x - s / 2, y - s / 2) / r
    mu = np.sqrt(np.clip(1 - d * d, 0, 1)); limb = (0.45 + 0.55 * mu) * (d < 1)
    glow = np.exp(-np.maximum(d - 1, 0) * 4.5) * 0.55 * (d >= 1)
    I = limb + glow; col = np.array([255, 238, 214], np.float32) / 255
    rgb = np.clip(I[..., None] * col * 255, 0, 255); a = np.clip(I * 1.4, 0, 1) * 255
    return np.dstack([rgb, a]).astype(np.uint8)


def sirius_b(t=6.0):
    fr = stars_bg(11).copy(); ppk = 280 / R_EARTH; cy = H * 0.47
    xb, xe = W * 0.30, W * 0.70
    a1 = ease((t - 0.2) / 0.8); a2 = ease((t - 1.4) / 0.8)
    wd = white_dwarf(R_SIRIUSB * ppk)
    if a1 > 0: paste_disc(fr, sprite(wd), xb, cy, R_SIRIUSB * ppk, alpha=a1)
    if a2 > 0: paste_disc(fr, disc('earth'), xe, cy, R_EARTH * ppk, alpha=a2)
    fr = text(fr, 'SIRIUS B', xb, cy + R_EARTH * ppk + 40, 52, AMBER, align='center', weight=600, a=a1)
    fr = text(fr, '1 SUN OF MASS', xb, cy + R_EARTH * ppk + 106, 34, (255, 255, 255), align='center', a=a1)
    fr = text(fr, 'EARTH', xe, cy + R_EARTH * ppk + 40, 52, AMBER, align='center', weight=600, a=a2)
    fr = text(fr, 'SAME SIZE · 333,000× LIGHTER', xe, cy + R_EARTH * ppk + 106, 34, (255, 255, 255), align='center', a=a2)
    fr = text(fr, 'TRUE SCALE · SIRIUS B IS OUR DRAWING', W / 2, H - 44, 24, (200, 200, 200), align='center', a=a2)
    return fr


# ---------------------------------------------------------------- scene 31: neutron star over a night city
@functools.lru_cache(2)
def night_city(span_km=80.0, seed=3):
    """Generic night city seen from high above (no real map, no names): street-grid districts, straight arterials,
    a ring road and a dark river. Returns (BGR frame, px per km)."""
    rng = np.random.default_rng(seed); ppk = W / span_km
    cxk, cyk = W * 0.47, H * 0.52
    yy, xx = np.mgrid[:H, :W].astype(np.float32)
    dist = np.hypot(xx - cxk, (yy - cyk) * 1.15) / ppk
    n = cv2.resize(rng.random((18, 32)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    dens = np.clip(np.exp(-(dist / 26.0) ** 2.4) * (0.6 + 0.8 * n), 0, 1)
    lit = (dens > 0.12).astype(np.float32) * dens
    streets = np.zeros((H, W), np.uint8)
    for k in range(26):                                                     # districts, each with its own grid angle
        ang = rng.uniform(0, math.pi / 2); step = rng.uniform(0.35, 0.6) * ppk
        px, py = cxk + rng.normal(0, 14) * ppk, cyk + rng.normal(0, 10) * ppk; R = rng.uniform(6, 12) * ppk
        m = np.zeros((H, W), np.uint8); cv2.circle(m, (int(px), int(py)), int(R), 255, -1)
        g = np.zeros((H, W), np.uint8); L = int(R * 1.5)
        for o in np.arange(-L, L, step):
            for (dx, dy) in ((math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))):
                ox, oy = -dy * o, dx * o
                cv2.line(g, (int(px + ox - dx * L), int(py + oy - dy * L)), (int(px + ox + dx * L), int(py + oy + dy * L)), 150, 1, cv2.LINE_AA)
        streets = np.maximum(streets, cv2.bitwise_and(g, m))
    art = np.zeros((H, W), np.uint8)
    for k in range(9):
        th = k * 2 * math.pi / 9 + rng.uniform(-0.2, 0.2)
        cv2.line(art, (int(cxk), int(cyk)), (int(cxk + 45 * ppk * math.cos(th)), int(cyk + 45 * ppk * math.sin(th))), 255, 2, cv2.LINE_AA)
    cv2.ellipse(art, (int(cxk), int(cyk)), (int(14 * ppk), int(11 * ppk)), 12, 0, 360, 255, 2, cv2.LINE_AA)
    cv2.ellipse(art, (int(cxk), int(cyk)), (int(24 * ppk), int(19 * ppk)), -8, 0, 360, 255, 2, cv2.LINE_AA)
    img = streets.astype(np.float32) / 255 * lit * 1.3 + art.astype(np.float32) / 255 * np.clip(dens * 2, 0.08, 1)
    sparks = (rng.random((H, W)) < 0.01 * lit).astype(np.float32) * rng.uniform(0.5, 1.5, (H, W)).astype(np.float32)
    img += sparks
    river = np.zeros((H, W), np.uint8)
    pts = [(x, H * 0.30 + 0.10 * H * math.sin(x / W * 5.0 + 0.6) + 0.03 * H * math.sin(x / W * 14)) for x in np.linspace(-10, W + 10, 120)]
    cv2.polylines(river, [np.int32(pts)], False, 255, max(3, int(0.8 * ppk)), cv2.LINE_AA)
    rv = river.astype(np.float32) / 255; img *= 1 - rv
    glow = cv2.resize(cv2.GaussianBlur(cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 2.5), (W, H))
    I = img * 0.95 + glow * 1.4 + dens * 0.05
    fr = I[..., None] * np.array([80, 165, 255], np.float32)                 # sodium orange, BGR
    fr = fr * (1 - rv[..., None]) + rv[..., None] * np.array([26, 14, 6], np.float32)
    return np.clip(fr + np.array([12, 7, 5], np.float32), 0, 255).astype(np.uint8), ppk


def ns_city(t=6.0, push=0.0):
    """push > 0 zooms the city (and the star with it) around the star, keeping all text sharp and in frame."""
    city, ppk = night_city(); cx, cy = W * 0.47, H * 0.52
    if push > 0:
        z = 1 + push; M = np.float32([[z, 0, cx * (1 - z)], [0, z, cy * (1 - z)]])
        city = cv2.warpAffine(city, M, (W, H), flags=cv2.INTER_LINEAR); ppk *= z
    fr = city.copy()
    a1 = ease((t - 0.5) / 1.0); r = R_NS * ppk
    # the star itself: a blinding blue-white ball with a soft halo; the city dims around it
    yy, xx = np.mgrid[:H, :W].astype(np.float32); d = np.hypot(xx - cx, yy - cy) / r
    mu = np.sqrt(np.clip(1 - d * d, 0, 1))
    ball = ((0.55 + 0.45 * mu) * (d < 1))[..., None] * np.array([255, 235, 205], np.float32)
    halo = (np.exp(-np.maximum(d - 1, 0) * 14) * (d >= 1) * 0.5)[..., None] * np.array([255, 210, 150], np.float32)
    al = np.clip((d < 1).astype(np.float32) + np.exp(-np.maximum(d - 1, 0) * 14) * 0.5, 0, 1)[..., None] * a1
    fr = (fr.astype(np.float32) * (1 - al) + (ball + halo) * a1).clip(0, 255).astype(np.uint8)
    ov = Overlay()
    ov.circle(cx, cy, r + 6, (255, 255, 255), 0.85 * a1, 2.5, dash=[12, 8])
    ov.line(cx - r, cy + r + 34, cx + r, cy + r + 34, AMBER, a1, 3)
    for x in (cx - r, cx + r): ov.line(x, cy + r + 24, x, cy + r + 44, AMBER, a1, 3)
    post = [scale_bar(ov, fr, 80, H - 170, 10, ppk, '10 KM', a=1.0)]
    fr = ov.onto(fr)
    for p in post: fr = p(fr)
    fr = text(fr, '~25 KM ACROSS', cx, cy + r + 58, 40, AMBER, align='center', weight=600, a=a1)
    fr = text(fr, '2.08 SUNS OF MASS', W - 80, 70, 46, AMBER, align='right', weight=600, a=ease((t - 1.6) / 0.6))
    fr = text(fr, 'TRUE SCALE · GENERIC CITY · OUR DRAWING', W - 80, H - 100, 28, (200, 200, 200), align='right', a=a1)
    return fr


SHOTS = {'gps': gps, 'sun': sun, 'sirius_b': sirius_b, 'ns_city': ns_city}

if __name__ == '__main__':
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); t = float(sys.argv[2]) if len(sys.argv) > 2 else 6.0
    for k, f in SHOTS.items(): cv2.imwrite(str(out / f'{k}.jpg'), f(t), [cv2.IMWRITE_JPEG_QUALITY, 92])
