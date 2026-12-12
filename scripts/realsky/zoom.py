"""Real-sky kit, zoom: one continuous camera from a wide sky down to a close-up of a target (galaxy, Moon, planet),
using a ladder of pre-rendered resolution levels (2160x3840 each) cross-faded by zoom, so stars stay crisp and the
close-up keeps full photo detail. Orientation always matches the wide shot (no jumps at level changes).

  Z = ZoomSky(cam_wide, target_radec, layer_fn, cache='/tmp/rscache/mystory', city=True)
  img = Z.view(ppd, anchor, {'full': 1.0}, city=0.0)     # ppd = output px per degree; anchor = target's screen point
  Z.to_out(xy_wide, ppd, anchor)                          # wide-frame point -> current screen point

layer_fn(cam) -> {name: uint8 BGR premultiplied layer} drawn with a screen blend (e.g. a galaxy photo, its naked-eye
smudge, the Moon). Wide frame = output 1080x1920 camera; level 0 renders it at 2x.
"""
import os, math, numpy as np, cv2
import sky as RS

LW, LH = 2160, 3840
DEFAULT_LEVELS = [(None, 0, 66), (28.0, 66, 158), (12.0, 158, 420), (4.5, 420, 1050), (1.8, 1050, 1e9)]

def _screen(a, b): return 255 - cv2.multiply(255 - a, 255 - b, scale=1 / 255)

class ZoomSky:
    def __init__(s, cam_wide, target, layer_fn=None, cache='/tmp/rscache/default', levels=DEFAULT_LEVELS,
                 city=False, mw_gain=1.05, exposure=1.12, catalog=None, max_ppd=None):
        s.cw, s.target, s.layer_fn, s.cache = cam_wide, target, layer_fn, cache
        s.cat = catalog if catalog is not None else RS.load_catalog()[0]
        s.mw_gain, s.exposure, s.city = mw_gain, exposure, city
        s.ppd0 = cam_wide.px_per_deg(); s.t0 = cam_wide.project(*target)
        s.north0 = RS.screen_angle(cam_wide, *target, 0.0)
        s.levels_spec = [L for L in levels if max_ppd is None or L[1] <= max_ppd]
        s.L = []

    def _level_cam(s, vfov):
        c = s.cw
        if vfov is None:  # the wide camera at 2x
            return RS.Cam(*s._azalt_of_centre(), s._vfov_wide(), LW, LH, c.lat, c.lst)
        alt, az = RS.altaz(c, *s.target)
        return RS.Cam(az, alt, vfov, LW, LH, c.lat, c.lst)

    def _vfov_wide(s):
        return math.degrees(4 * math.atan((s.cw.h / 2) / (2 * s.cw.k)))
    def _azalt_of_centre(s):
        f = s.cw.f; return math.degrees(math.atan2(f[0], f[1])) % 360, math.degrees(math.asin(f[2]))

    def build(s):
        os.makedirs(s.cache, exist_ok=True)
        for i, (vfov, lo, hi) in enumerate(s.levels_spec):
            c = s._level_cam(vfov); ppd = c.px_per_deg(); base = f'{s.cache}/L{i}'
            if not os.path.exists(base + '-sky.png'):
                sres = 2.7 * max(1.0, ppd / 60.0) ** 0.4
                img, alt = RS.render_sky(c, s.cat, mw_gain=s.mw_gain, glow_city=0.35, sres=sres)
                cv2.imwrite(base + '-sky.png', RS.tonemap(img * s.exposure))
                if i == 0 and s.city:
                    imgc, altc = RS.render_sky(c, s.cat, mag_limit=3.2, mw_gain=0.0, glow_city=0.0, star_gain=0.7, sres=2.7)
                    hz = np.clip(1 - altc / 60, 0, 1)[..., None]
                    imgc = imgc * 0.8 + np.array([0.10, 0.13, 0.19], np.float32) + hz ** 1.6 * np.array([0.10, 0.20, 0.34], np.float32)
                    cv2.imwrite(base + '-city.png', RS.tonemap(imgc))
                if s.layer_fn:
                    for k, v in s.layer_fn(c).items(): cv2.imwrite(f'{base}-{k}.png', v)
            L = dict(cam=c, lo=lo, hi=hi, ppd=ppd, sky=cv2.imread(base + '-sky.png'),
                     city=cv2.imread(base + '-city.png') if os.path.exists(base + '-city.png') else None, layers={})
            for f in os.listdir(s.cache):
                if f.startswith(f'L{i}-') and f[len(f'L{i}-'):-4] not in ('sky', 'city'):
                    L['layers'][f[len(f'L{i}-'):-4]] = cv2.imread(f'{s.cache}/{f}')
            L['xy'] = c.project(*s.target); L['north'] = RS.screen_angle(c, *s.target, 0.0)
            s.L.append(L)
        return s

    def _affine(s, L, ppd, anchor):
        M = cv2.getRotationMatrix2D(L['xy'], -(L['north'] - s.north0), ppd / L['ppd'])
        M[0, 2] += anchor[0] - L['xy'][0]; M[1, 2] += anchor[1] - L['xy'][1]
        return M

    def _weights(s, ppd):
        lp = math.log(ppd); ws = []
        for i, L in enumerate(s.L):
            a = 1.0 if i == 0 else min(1, max(0, (lp - (math.log(L['lo']) - .06)) / .12))
            b = 1.0 if i == len(s.L) - 1 else 1 - min(1, max(0, (lp - (math.log(L['hi']) - .06)) / .12))
            ws.append(min(a, b))
        return ws

    def view(s, ppd, anchor, layers=None, city=0.0, w=1080, h=1920):
        out = None
        for L, wt in zip(s.L, s._weights(ppd)):
            if wt <= 0.001: continue
            M = s._affine(L, ppd, anchor)
            base = L['sky'] if not (city > 0 and L['city'] is not None) else cv2.addWeighted(L['sky'], 1 - city, L['city'], city, 0)
            img = cv2.warpAffine(base, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            m = None
            for k, a in (layers or {}).items():
                if a > .002 and k in L['layers']:
                    lay = cv2.convertScaleAbs(cv2.warpAffine(L['layers'][k], M, (w, h), flags=cv2.INTER_LINEAR), alpha=a)
                    m = lay if m is None else cv2.max(m, lay)
            if m is not None: img = _screen(img, m)
            out = img if out is None else cv2.addWeighted(out, 1 - wt, img, wt, 0)
        return out

    def to_out(s, xy, ppd, anchor):
        k = ppd / s.ppd0
        return (anchor[0] + (xy[0] - s.t0[0]) * k, anchor[1] + (xy[1] - s.t0[1]) * k)

    def warp_frame_layer(s, bgra, ppd, anchor, max_scale=3.0):
        """Move a wide-frame foreground (rooftop) with the camera; None when zoomed past max_scale."""
        k = ppd / s.ppd0
        if k > max_scale: return None
        M = cv2.getRotationMatrix2D(s.t0, 0, k); M[0, 2] += anchor[0] - s.t0[0]; M[1, 2] += anchor[1] - s.t0[1]
        return cv2.warpAffine(bgra, M, (bgra.shape[1], bgra.shape[0]), flags=cv2.INTER_LINEAR)
