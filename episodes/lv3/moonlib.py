"""Moon globe for long video 3: an equirectangular texture and an orthographic renderer with sunlight.

Texture: NASA's CGI Moon Kit colour map (lroc_color_16bit_srgb_4k.tif) when it is on disk; otherwise built here from
two real photos: NASA's full-Moon photo (near side) and the LRO far-side mosaic, each reprojected from its disc onto
the map. Longitude 0 = the centre of the near side, positive east. All renders are lit by a sun direction given in
view space (x right, y up, z toward the viewer)."""
import os, functools, numpy as np, cv2
from PIL import Image
Image.MAX_IMAGE_PIXELS = None

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TW, TH = 4096, 2048


def _find(*names):
    for d in ('assets/nasa/lv3', 'assets/nasa', 'assets/nasa/moon-photos'):
        for n in names:
            p = os.path.join(ROOT, d, n)
            if os.path.exists(p): return p
    return None


def _disc(path):
    """A Moon photo on black: grey float image cropped to its disc, plus the disc's centre and radius."""
    a = np.asarray(Image.open(path).convert('RGBA')).astype(np.float32)
    g = a[..., :3].mean(2) * (a[..., 3] / 255.0)
    m = g > 18
    ys, xs = np.nonzero(m)
    cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2; r = ((xs.max() - xs.min()) + (ys.max() - ys.min())) / 4
    return g / 255.0, cx, cy, r


@functools.lru_cache(1)
def texture():
    """(TH, TW, 3) float32 RGB 0..1 equirectangular map, longitude -180..180 left to right, latitude +90 at the top."""
    kit = _find('lroc_color_16bit_srgb_4k.tif')
    if kit:
        im = cv2.imread(kit, cv2.IMREAD_UNCHANGED).astype(np.float32)
        im = im / (65535.0 if im.max() > 255 else 255.0)
        im = cv2.resize(im[..., ::-1] if im.ndim == 3 else np.dstack([im] * 3), (TW, TH), interpolation=cv2.INTER_AREA)
        return np.ascontiguousarray(im, np.float32), 'kit'
    lon = (np.arange(TW) + .5) / TW * 360 - 180; lat = 90 - (np.arange(TH) + .5) / TH * 180
    LON, LAT = np.meshgrid(np.radians(lon), np.radians(lat))
    out = np.zeros((TH, TW), np.float32); wsum = np.zeros((TH, TW), np.float32)
    for name, lon_c in (('moon.png', 0.0), ('lro_farside.jpg', 180.0)):
        p = _find(name)
        if not p: continue
        g, cx, cy, r = _disc(p)
        dl = LON - np.radians(lon_c)
        x = np.cos(LAT) * np.sin(dl); y = np.sin(LAT); z = np.cos(LAT) * np.cos(dl)      # z > 0: faces this photo
        w = np.clip((z + 0.03) / 0.25, 0, 1) ** 1.5 + 1e-5 * (z > -0.2)
        mx = (cx + x * r * 0.985).astype(np.float32); my = (cy - y * r * 0.985).astype(np.float32)
        s = cv2.remap(g, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        # the photo's own lighting darkens toward its limb: lift it back
        s = s / np.clip(0.55 + 0.45 * np.sqrt(np.clip(z, 0, 1)), .55, 1)
        out += s * w; wsum += w
    out = out / np.maximum(wsum, 1e-6)
    hole = (wsum < 1e-6).astype(np.uint8)
    if hole.any(): out = cv2.inpaint((np.clip(out, 0, 1) * 255).astype(np.uint8), hole, 5, cv2.INPAINT_TELEA).astype(np.float32) / 255
    out = np.clip(out / np.percentile(out, 99.5) * 0.92, 0, 1)
    tint = np.array([1.0, 0.975, 0.94], np.float32)   # a faint warm grey, as the Moon looks to the eye
    return np.ascontiguousarray(out[..., None] * tint, np.float32), 'photos'


def rot(lon0, lat0, roll=0.0):
    """Rotation taking view space to Moon body space, for a view centred on (lon0, lat0) (degrees)."""
    a, b, c = np.radians(lon0), np.radians(lat0), np.radians(roll)
    Ry = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])     # turn about the pole
    Rx = np.array([[1, 0, 0], [0, np.cos(b), np.sin(b)], [0, -np.sin(b), np.cos(b)]])     # tilt
    Rz = np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]])
    return Ry @ Rx @ Rz


def lonlat_to_view(lon, lat, lon0, lat0, roll=0.0):
    """Body (lon, lat) -> view unit vector (x right, y up, z toward viewer)."""
    lo, la = np.radians(lon), np.radians(lat)
    b = np.array([np.cos(la) * np.sin(lo), np.sin(la), np.cos(la) * np.cos(lo)])
    return rot(lon0, lat0, roll).T @ b


def render(w, h, cx, cy, R, lon0=0.0, lat0=0.0, sun=(0, 0, 1), roll=0.0, earthshine=0.05, ss=1, gain=1.3, bg=None, tex=None, soil=True, spec=0.0, bump=None):
    """BGR uint8 frame (w x h) with the Moon of radius R px centred at (cx, cy). sun: unit vector in view space."""
    tex = texture()[0] if tex is None else tex
    TH_, TW_ = tex.shape[:2]
    x0, x1 = int(max(0, cx - R - 2)), int(min(w, cx + R + 3)); y0, y1 = int(max(0, cy - R - 2)), int(min(h, cy + R + 3))
    out = np.zeros((h, w, 3), np.float32) if bg is None else bg.astype(np.float32) / 255
    if x1 <= x0 or y1 <= y0: return (out * 255).astype(np.uint8)
    xs = (np.arange(x0, x1) + .5 - cx) / R; ys = -(np.arange(y0, y1) + .5 - cy) / R
    X, Y = np.meshgrid(xs, ys); rr = X * X + Y * Y; inside = rr < 1
    Z = np.sqrt(np.clip(1 - rr, 0, 1))
    Rm = rot(lon0, lat0, roll)
    bx = Rm[0, 0] * X + Rm[0, 1] * Y + Rm[0, 2] * Z; by = Rm[1, 0] * X + Rm[1, 1] * Y + Rm[1, 2] * Z; bz = Rm[2, 0] * X + Rm[2, 1] * Y + Rm[2, 2] * Z
    lon = np.arctan2(bx, bz); lat = np.arcsin(np.clip(by, -1, 1))
    mx = ((np.degrees(lon) + 180) / 360 * TW_ - .5).astype(np.float32); my = ((90 - np.degrees(lat)) / 180 * TH_ - .5).astype(np.float32)
    col = cv2.remap(tex, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    s = np.array(sun, np.float32); s = s / np.linalg.norm(s)
    ndl = X * s[0] + Y * s[1] + Z * s[2]
    if bump is not None:                       # (TH, TW) height texture: tilt the light by its slope for relief
        bh = cv2.remap(bump, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        ndl = ndl + (cv2.Sobel(bh, cv2.CV_32F, 1, 0, ksize=3) * s[0] - cv2.Sobel(bh, cv2.CV_32F, 0, 1, ksize=3) * s[1]) * 0.5
    if soil:
        u_ = np.clip((ndl + 0.04) / 0.16, 0, 1); lit = (u_ * u_ * (3 - 2 * u_)) * np.clip(ndl + 0.04, 0, 1) ** 0.25          # Moon soil: nearly flat-lit, soft terminator
    else:
        u_ = np.clip((ndl + 0.08) / 0.2, 0, 1); lit = (u_ * u_ * (3 - 2 * u_)) * (0.15 + 0.85 * np.clip(ndl, 0, 1))
    if spec > 0:
        hv = np.array([s[0], s[1], s[2] + 1.0]); hv /= np.linalg.norm(hv)
        lit = lit + spec * np.clip(X * hv[0] + Y * hv[1] + Z * hv[2], 0, 1) ** 40
    lit = lit + earthshine * (1 - np.clip(ndl * 8 + .5, 0, 1))
    shade = (col[..., :3] * (lit * gain)[..., None])[..., ::-1]
    edge = np.clip((1 - np.sqrt(rr)) * R / 1.2, 0, 1)[..., None]   # antialiased limb
    reg = out[y0:y1, x0:x1]
    out[y0:y1, x0:x1] = np.where(inside[..., None], reg * (1 - edge) + shade * edge, reg)
    return np.clip(out * 255, 0, 255).astype(np.uint8)


def project(lon, lat, cx, cy, R, lon0=0.0, lat0=0.0, roll=0.0):
    """Screen position of a surface point and whether it faces the viewer."""
    v = lonlat_to_view(lon, lat, lon0, lat0, roll)
    return cx + v[0] * R, cy - v[1] * R, v[2] > 0


def sun_phase(phase_deg, tilt=0.0):
    """Sun direction in view space for a phase angle (0 = full, 90 = quarter lit from the right, 160 = thin crescent)."""
    p = np.radians(phase_deg); t = np.radians(tilt)
    return (np.sin(p) * np.cos(t), np.sin(p) * np.sin(t), np.cos(p))
