"""Long video 1 (What if Earth moved to the centre of the Milky Way?): static picture layers, 16:9.

  real_sky()      the real sky over Kolkata, 5 Jul 2027, 22:00 IST, facing south: the galactic centre 38° up (no Moon)
  centre_sky()    ILLUSTRATION: the same view if Earth sat near the galactic centre (star counts/brightness modelled,
                  structure taken from the real Milky Way glow so it stays recognisable)
  rooftop_wide()  Kolkata rooftop silhouette for 16:9
All rendered at 2x (3840x2160) so the camera can push in; cached in CACHE.
"""
import os, sys, math, numpy as np, cv2, cairocffi as cairo
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'realsky'))
import sky as RS, roof as RF

W, H = 1920, 1080
S = 2
CACHE = '/tmp/lv1cache'
PLACE = RS.PLACES['kolkata']
JD, LST = RS.when(PLACE, 2027, 7, 5, 22.0)
GC = (266.417, -29.008)

def cam(scale=S, az=172.0, alt=30.0, vfov=56.0):
    return RS.Cam(az, alt, vfov, W * scale, H * scale, PLACE.lat, LST)

def _cached(name, fn):
    os.makedirs(CACHE, exist_ok=True); p = f'{CACHE}/{name}.png'
    if not os.path.exists(p): cv2.imwrite(p, fn())
    return cv2.imread(p, cv2.IMREAD_UNCHANGED)

def real_sky():
    def mk():
        c = cam(); img, alt = RS.render_sky(c, RS.load_catalog()[0], mw_gain=1.15, glow_city=0.25, sres=2.6)
        return RS.tonemap(img * 1.15)
    return _cached('real-sky', mk)

def mw_glow(c):
    g, alt = RS.milky_way(c, 1.0)
    return g.mean(-1), alt

def centre_sky(seed=4):
    """ILLUSTRATION of a near-centre sky: the same Milky Way, blazing; a twilight-bright sky; thousands of brilliant stars."""
    def mk():
        c = cam(); rng = np.random.default_rng(seed)
        mwc, alt = RS.milky_way(c, 1.0)                       # real band, real dust lanes (BGR float)
        hz = np.clip(1 - alt / 75, 0, 1)[..., None]
        top = np.array([0.34, 0.13, 0.04], np.float32); low = np.array([0.28, 0.30, 0.44], np.float32)
        sky = top * (1 - hz) + low * hz                          # deep blue overhead -> warm glow near the horizon
        band = np.clip(mwc * np.array([1.0, 0.95, 0.9], np.float32), 0, 1)
        sky = sky + band ** 0.85 * 1.45                           # the band, several times brighter, dust lanes kept
        g = cv2.GaussianBlur(band.mean(-1), (0, 0), 10)
        dens = g ** 1.5 + 0.12
        cdf = np.cumsum(dens.ravel()); cdf /= cdf[-1]
        N = 17000
        idx = np.searchsorted(cdf, rng.random(N)); ys, xs = np.divmod(idx, c.w)
        xs = xs + rng.random(N); ys = ys + rng.random(N)
        mag = -6.0 + 9.0 * rng.random(N) ** 0.55
        kind = rng.random(N)
        col = np.where(kind[:, None] < 0.62, np.array([0.42, 0.70, 1.0]),
              np.where(kind[:, None] < 0.88, np.array([0.80, 0.93, 1.0]), np.array([1.0, 0.86, 0.70])))
        stars = np.zeros_like(sky)
        for i in np.argsort(-mag):
            flux = 10 ** (-0.4 * (mag[i] - 3.0))
            sig = 1.0 + 1.5 * math.log10(1 + flux)
            amp = min(2.2, 0.10 + 0.12 * flux ** 0.6)
            r = int(sig * 4 + 2); x0, y0 = int(xs[i]), int(ys[i])
            ya, yb, xa, xb = max(0, y0 - r), min(c.h, y0 + r + 1), max(0, x0 - r), min(c.w, x0 + r + 1)
            if ya >= yb or xa >= xb: continue
            yy, xx = np.mgrid[ya:yb, xa:xb]; d2 = (xx - xs[i]) ** 2 + (yy - ys[i]) ** 2
            gk = amp * np.exp(-d2 / (2 * sig * sig))
            stars[ya:yb, xa:xb] += gk[..., None] * col[i]
            if flux > 60:                                        # brilliant stars: wide halo
                R = int(sig * 14); ya, yb, xa, xb = max(0, y0 - R), min(c.h, y0 + R + 1), max(0, x0 - R), min(c.w, x0 + R + 1)
                yy, xx = np.mgrid[ya:yb, xa:xb]; d2 = (xx - xs[i]) ** 2 + (yy - ys[i]) ** 2
                stars[ya:yb, xa:xb] += (0.10 * min(1, flux / 800) * np.exp(-d2 / (2 * (sig * 4.5) ** 2)))[..., None] * col[i]
        out = sky + stars
        bloom = cv2.GaussianBlur(out, (0, 0), 24) * 0.25
        return RS.tonemap(1 - np.exp(-(out + bloom) * 0.82))
    return _cached(f'centre-sky-{seed}', mk)

def rooftop_wide(scale=S):
    """16:9 rooftop silhouette: parapet, water tank, TV antenna, clothes line, coconut palm. BGRA."""
    def mk():
        w, h = W * scale, H * scale
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); c = cairo.Context(s); c.scale(scale, scale)
        y0 = 965
        c.set_source_rgba(0.012, 0.012, 0.018, 1)
        c.move_to(-10, y0 + 14); c.line_to(W + 10, y0 - 12); c.line_to(W + 10, H); c.line_to(-10, H); c.close_path(); c.fill()
        for x in range(-10, W + 20, 72):
            yy = y0 + 14 - 26 * (x + 10) / (W + 20); c.rectangle(x, yy - 10, 64, 12); c.fill()
        tx, tw, ty, th = 1540, 200, y0 - 215, 182                      # water tank
        c.rectangle(tx + 20, ty + th - 5, 14, 42); c.rectangle(tx + tw - 34, ty + th - 5, 14, 42); c.fill()
        c.move_to(tx, ty + 18); c.curve_to(tx, ty - 6, tx + tw, ty - 6, tx + tw, ty + 18)
        c.line_to(tx + tw, ty + th); c.line_to(tx, ty + th); c.close_path(); c.fill()
        c.move_to(tx + tw * .3, ty + 4); c.curve_to(tx + tw * .3, ty - 26, tx + tw * .7, ty - 26, tx + tw * .7, ty + 4); c.fill()
        ax = 1290                                                        # TV antenna
        c.set_line_width(6); c.move_to(ax, y0 - 2); c.line_to(ax, y0 - 250); c.stroke()
        c.set_line_width(4); c.move_to(ax - 80, y0 - 232); c.line_to(ax + 95, y0 - 244); c.stroke()
        for i, x in enumerate(range(ax - 70, ax + 95, 22)):
            hl = 34 - i * 2.4; yy = y0 - 232 - (x - ax + 80) * 12 / 175
            c.set_line_width(3); c.move_to(x, yy - hl); c.line_to(x, yy + hl); c.stroke()
        c.set_line_width(2); c.move_to(ax, y0 - 210); c.line_to(ax + 60, y0 - 2); c.stroke()
        c.set_line_width(5); c.move_to(520, y0 + 8); c.line_to(520, y0 - 150); c.stroke()      # clothes line
        c.move_to(900, y0 - 2); c.line_to(900, y0 - 140); c.stroke()
        c.set_line_width(2); c.move_to(520, y0 - 145); c.curve_to(640, y0 - 110, 780, y0 - 108, 900, y0 - 136); c.stroke()
        RF.palm(c, 150, H, y0 + 40)
        return np.frombuffer(s.get_data(), np.uint8).reshape(h, w, 4).copy()
    return _cached(f'rooftop-wide-{scale}', mk)

def over(dst, bgra): return RF.over(dst, bgra)

if __name__ == '__main__':
    import time
    t = time.time(); r = real_sky(); print('real', r.shape, round(time.time() - t, 1))
    t = time.time(); m = centre_sky(); print('centre', m.shape, round(time.time() - t, 1))
    roof = rooftop_wide()
    a = cv2.resize(over(r[..., :3].copy(), roof), (960, 540)); b = cv2.resize(over(m[..., :3].copy(), roof), (960, 540))
    cv2.imwrite('/tmp/lv1-test.jpg', np.vstack([a, b]))
