"""Part 3 (find Andromeda) picture building blocks: the real sky over Kolkata at release time
(19:30 IST, 16 Dec 2026), Andromeda at its true place, size and angle, a rooftop silhouette.
"""
import sys, os, math, numpy as np, cv2, cairocffi as cairo
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import realsky as RS
import photo_scenes as PS

W, H = 1080, 1920
LAT, LON = 22.57, 88.36
JD = RS.jd_utc(2026, 12, 16, 19.5 - 5.5)
LST = RS.lst_deg(JD, LON)
M31 = (10.6847, 41.2690); M31_PA = 38.0; M31_LEN_DEG = 3.17
CAS = dict(Caph=(2.2946, 59.1498), Schedar=(10.1268, 56.5373), Navi=(14.1772, 60.7167),
           Ruchbah=(21.4540, 60.2353), Segin=(28.5989, 63.6701))
CAS_ORDER = ['Caph', 'Schedar', 'Navi', 'Ruchbah', 'Segin']

def cam(az0=343.0, alt0=52.0, vfov=62.0, w=W, h=H, roll=0.0):
    return RS.Cam(az0, alt0, vfov, w, h, LAT, LST, roll)

_cat = None
def catalog():
    global _cat
    if _cat is None: _cat = RS.load_catalog()[0]
    return _cat

def screen_angle(c, ra, dec, pa):
    """Visual (counter-clockwise, y up) angle of a position angle `pa` (east of north) at (ra, dec)."""
    x0, y0 = c.project(ra, dec)
    xn, yn = c.project(ra, dec + 0.2)
    xe, ye = c.project(ra + 0.2 / math.cos(math.radians(dec)), dec)
    n = np.array([xn - x0, yn - y0]); n /= np.linalg.norm(n)
    e = np.array([xe - x0, ye - y0]); e /= np.linalg.norm(e)
    d = math.cos(math.radians(pa)) * n + math.sin(math.radians(pa)) * e
    return math.degrees(math.atan2(-d[1], d[0]))

_m31 = {}
def m31_image(scale):
    if scale not in _m31: _m31[scale] = PS.m31_feathered(scale)
    return _m31[scale]

def place_m31(img_f, c, gain=1.0, core_only=0.0):
    """Screen-blend the Hubble mosaic onto a float sky image at Andromeda's true place, size and angle.
    core_only (0..1) fades the disk away, leaving the bright core a naked eye catches."""
    ppd = c.px_per_deg()
    want_len = M31_LEN_DEG * ppd             # pixels for the full disk
    scale = max(0.004, want_len / 8400.0)
    key = round(scale, 4)
    im, m, ctr = m31_image(key)
    x, y = c.project(*M31)
    ang = screen_angle(c, *M31, M31_PA) - 6.0
    Mx = cv2.getRotationMatrix2D(ctr, ang, 1.0); Mx[0, 2] += x - ctr[0]; Mx[1, 2] += y - ctr[1]
    wi = cv2.warpAffine(im, Mx, (c.w, c.h), flags=cv2.INTER_LINEAR).astype(np.float32) / 255
    wm = cv2.warpAffine(m, Mx, (c.w, c.h), flags=cv2.INTER_LINEAR).astype(np.float32) / 255
    if core_only > 0:
        yy, xx = np.mgrid[0:c.h, 0:c.w].astype(np.float32)
        r = np.hypot(xx - x, yy - y) / max(4.0, want_len * 0.11)
        keep = np.exp(-r * r)
        wm = wm * (1 - core_only + core_only * keep)
    a = (wm * gain)[..., None]
    return 1 - (1 - img_f) * (1 - np.clip(wi * a, 0, 1)), (x, y)

def sky_image(c, gain_mw=0.6, city=0.6, m31_gain=0.9, core_only=0.0):
    img, alt = RS.render_sky(c, catalog(), mw_gain=gain_mw, glow_city=city)
    img, xy = place_m31(np.clip(img, 0, 1), c, m31_gain, core_only)
    return img, xy

def rooftop(w=W, h=H, y0=1700):
    """Kolkata rooftop silhouette: parapet, water tank, dish, clothes-line poles, coconut palm. BGRA uint8."""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); c = cairo.Context(s)
    c.set_source_rgba(0.012, 0.012, 0.018, 1)
    # parapet wall with a slight perspective rise to the right
    c.move_to(-10, y0 + 18); c.line_to(w + 10, y0 - 10); c.line_to(w + 10, h); c.line_to(-10, h); c.close_path(); c.fill()
    for x in range(-10, w + 20, 70):                       # parapet coping blocks
        yy = y0 + 18 - 28 * (x + 10) / (w + 20)
        c.rectangle(x, yy - 10, 62, 12); c.fill()
    # water tank (ribbed plastic cylinder on a stand)
    tx, tw, ty, th = 770, 190, y0 - 205, 175
    c.rectangle(tx + 18, ty + th - 5, 14, 40); c.rectangle(tx + tw - 32, ty + th - 5, 14, 40); c.fill()
    c.move_to(tx, ty + 18); c.curve_to(tx, ty - 6, tx + tw, ty - 6, tx + tw, ty + 18)
    c.line_to(tx + tw, ty + th); c.line_to(tx, ty + th); c.close_path(); c.fill()
    c.move_to(tx + tw * .3, ty + 4); c.curve_to(tx + tw * .3, ty - 26, tx + tw * .7, ty - 26, tx + tw * .7, ty + 4); c.fill()
    # old-style TV antenna (Yagi) on a mast
    c.set_line_width(6); c.move_to(640, y0 - 2); c.line_to(640, y0 - 230); c.stroke()
    c.set_line_width(4); c.move_to(565, y0 - 214); c.line_to(735, y0 - 226); c.stroke()
    for i, x in enumerate(range(575, 735, 22)):
        hl = 34 - i * 2.4; yy = y0 - 214 - (x - 565) * 12 / 170
        c.set_line_width(3); c.move_to(x, yy - hl); c.line_to(x, yy + hl); c.stroke()
    c.set_line_width(2); c.move_to(640, y0 - 200); c.line_to(700, y0 - 2); c.stroke()
    # clothes-line between two thin poles (catenary)
    c.set_line_width(5); c.move_to(250, y0 + 8); c.line_to(250, y0 - 150); c.stroke()
    c.move_to(520, y0 - 2); c.line_to(520, y0 - 140); c.stroke()
    c.set_line_width(2); c.move_to(250, y0 - 145); c.curve_to(330, y0 - 112, 440, y0 - 110, 520, y0 - 136); c.stroke()
    palm(c, 70, h, y0)
    buf = np.frombuffer(s.get_data(), np.uint8).reshape(h, w, 4).copy()
    return buf

def _quad(p0, p1, p2, t):
    return ((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
            (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1])

def palm(c, base_x, h, y0):
    """Coconut palm silhouette: tapered curved trunk, arching fronds with drooping tapered leaflets."""
    top = (150, y0 - 520)
    # tapered trunk as a filled shape
    pts_l, pts_r = [], []
    for i in range(41):
        t = i / 40
        x, y = _quad((base_x, h), (base_x + 40, y0 - 200), top, t)
        wdt = 15 - 6 * t
        pts_l.append((x - wdt, y)); pts_r.append((x + wdt, y))
    c.move_to(*pts_l[0])
    for p in pts_l[1:]: c.line_to(*p)
    for p in reversed(pts_r): c.line_to(*p)
    c.close_path(); c.fill()
    c.arc(top[0], top[1] + 8, 20, 0, 2 * math.pi); c.fill()     # crown
    rng = np.random.default_rng(11)
    fronds = [(-2.75, 300, 0.95), (-2.35, 330, 0.75), (-1.95, 300, 0.55), (-1.55, 250, 0.35), (-1.2, 300, 0.5),
              (-0.85, 330, 0.7), (-0.45, 320, 0.9), (-0.05, 280, 1.1), (0.45, 230, 1.3), (2.75, 230, 1.3),
              (-3.05, 250, 1.15), (0.2, 200, 1.6)]
    for ang, L, droop in fronds:
        ang += rng.uniform(-0.06, 0.06)
        p0 = top
        p1 = (top[0] + 0.55 * L * math.cos(ang), top[1] + 0.55 * L * math.sin(ang) - 40)
        p2 = (top[0] + L * math.cos(ang), top[1] + L * math.sin(ang) + droop * 140)
        c.set_line_width(4.5); c.move_to(*p0); c.curve_to(p1[0], p1[1], p1[0], p1[1], p2[0], p2[1]); c.stroke()
        n = 26
        for j in range(2, n):
            t = j / n
            px, py = _quad(p0, p1, p2, t)
            qx, qy = _quad(p0, p1, p2, min(1, t + 0.02))
            ta = math.atan2(qy - py, qx - px)
            ln = 70 * math.sin(math.pi * (0.15 + 0.85 * t)) ** 0.7 + 10
            for sg in (-1, 1):
                la = ta + sg * 1.0
                ex = px + ln * math.cos(la); ey = py + ln * math.sin(la) + ln * 0.75   # gravity droop
                mx = px + 0.5 * ln * math.cos(la); my = py + 0.5 * ln * math.sin(la) + ln * 0.15
                wdt = 3.2 * (1 - 0.6 * t)
                nx, ny = -math.sin(la) * wdt, math.cos(la) * wdt
                c.move_to(px + nx, py + ny); c.curve_to(mx + nx, my + ny, mx + nx, my + ny, ex, ey)
                c.curve_to(mx - nx, my - ny, mx - nx, my - ny, px - nx, py - ny); c.close_path(); c.fill()

def over(dst_u8, bgra):
    a = bgra[..., 3:4].astype(np.uint16)
    return ((dst_u8.astype(np.uint16) * (255 - a) + bgra[..., :3].astype(np.uint16) * a) // 255).astype(np.uint8)
