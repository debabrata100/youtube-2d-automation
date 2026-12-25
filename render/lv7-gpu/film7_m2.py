"""LV7-M2: every shot after the cold open. Imported at the end of film7.py; adds Film.frame2.
Kinds: orbit / both / fly (outside or among the stars), sky (from our Sun), card (black).
Overlays and captions come from each shot's 'over' and 'caps'."""
import os, math, numpy as np, cv2

F = None      # film7 module, set by install()
CAP_Y = 1730  # caption baseline, 3840-wide units (above YouTube's controls on a phone)
TAG_Y = 245   # the honesty tags sit top right, under the clock
LW = 1.6      # line widths x1.6 for phone screens
BLUE = (150, 200, 255); RED = (255, 120, 90); TAGC = (170, 175, 185)


def ease(u): u = min(max(u, 0.0), 1.0); return u * u * (3 - 2 * u)
def lerp(a, b, u): return a + (b - a) * u
def fade(x, a, b, d=.4): return min(ease((x - a) / d), ease((b - x) / d))


# ------------------------------------------------------------------ cameras
class SkyCam:
    """gal.Cam with the horizon point moved down (cy), as the cold-open sky shot does"""
    def __init__(self, gal, C, look, up, fov, W, H, cy=.45, znear=.25):
        cam = gal.Cam(C, look, up=up, fov=fov, W=W, H=H, znear=znear)
        self.C, self.fw, self.rt, self.up, self.f, self.W, self.H, self.znear = cam.C, cam.fw, cam.rt, cam.up, cam.f, W, H, znear
        self.cx, self.cy = W / 2, H * cy
        self._v = cam.vec(); self._v[14] = self.cy
    def vec(self): return self._v


def proj(cam, p):
    """-> x, y (pixels), z (depth) for one point or an (n,3) array"""
    d = np.asarray(p, float) - cam.C; z = d @ cam.fw
    cx = getattr(cam, 'cx', cam.W / 2); cy = getattr(cam, 'cy', cam.H / 2)
    zz = np.where(np.abs(z) < 1e-9, 1e-9, z)
    return cx + cam.f * (d @ cam.rt) / zz, cy - cam.f * (d @ cam.up) / zz, z


def target(name, c, com, sun=None, t=0.0):
    if name == 'follow':      # our galaxy (where the gold stars start) until the cores merge, then the merged centre (by time, so no jump)
        return lerp(c[0], com, ease((t - 5.55) / .6))
    if name == 'sun': return sun
    if name == 'sunmid': return (sun + c[0]) / 2      # our Sun and our galaxy's centre both near the middle
    if name == 'sunmidc': return (sun + com) / 2     # our Sun and the merged centre
    return {'com': com, 'mw': c[0], 'and': c[1]}[name]


def sph(el, az):
    el, az = math.radians(el), math.radians(az)
    return np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])


# ------------------------------------------------------------------ drawing helpers
def k(): return F.W / 3840


def glow_line(im, pts, col, w=6, a=1.0, closed=False):
    """antialiased line with a soft glow; pts in pixels (n,2)"""
    if len(pts) < 2 or a <= 0: return im
    pts = np.asarray(pts, np.float64)
    ok = np.all(np.isfinite(pts), 1) & (np.abs(pts) < 1e5).all(1)
    pts = pts[ok]
    if len(pts) < 2: return im
    lay = np.zeros_like(im)
    p16 = np.round(pts * 16).astype(np.int32).reshape(-1, 1, 2)
    t = max(2, int(round(w * LW * k())))
    cv2.polylines(lay, [p16], closed, col[::-1], t, cv2.LINE_AA, 4)
    g = cv2.GaussianBlur(lay, (0, 0), max(2, 5 * t))
    out = cv2.add(im, cv2.addWeighted(lay, a, g, 1.6 * a, 0))
    return out


def soft_dot(im, x, y, r, col, a=1.0):
    if a <= 0 or not np.isfinite(x) or not np.isfinite(y): return im
    lay = np.zeros_like(im); R = max(1, int(r))
    cv2.circle(lay, (int(x * 16), int(y * 16)), R * 16, col[::-1], -1, cv2.LINE_AA, 4)
    g = cv2.GaussianBlur(lay, (0, 0), max(1.5, R * 1.5))
    return cv2.add(im, cv2.addWeighted(lay, a, g, 1.5 * a, 0))


def black_hole(im, x, y, r, a=1.0):
    """drawn black hole: a black disc inside a glowing orange ring"""
    if a <= 0 or not np.isfinite(x) or not np.isfinite(y): return im
    R = max(3, int(r)); m = np.zeros(im.shape[:2], np.float32)
    cv2.circle(m, (int(x * 16), int(y * 16)), R * 16, 1.0, -1, cv2.LINE_AA, 4)
    im = (im.astype(np.float32) * (1 - m[..., None] * a)).astype(np.uint8)
    lay = np.zeros_like(im)
    cv2.circle(lay, (int(x * 16), int(y * 16)), int(R * 1.35 * 16), (90, 170, 255), max(2, R // 3), cv2.LINE_AA, 4)
    g = cv2.GaussianBlur(lay, (0, 0), max(2, R * .6))
    return cv2.add(im, cv2.addWeighted(lay, a, g, 1.8 * a, 0))


def arrow(im, p0, p1, col, a=1.0, w=7, head=40):
    if a <= 0: return im
    im = glow_line(im, [p0, p1], col, w, a)
    d = np.array(p1, float) - np.array(p0, float); n = np.linalg.norm(d)
    if n < 1: return im
    d /= n; o = np.array([-d[1], d[0]]); hh = head * k()
    return glow_line(im, [np.array(p1) - d * hh + o * hh * .6, p1, np.array(p1) - d * hh - o * hh * .6], col, w, a)


# ------------------------------------------------------------------ text
def caps_items(sh, ts):
    """captions for shot-local time ts -> film7.text() items (3840 units)"""
    items = []; row = 0
    for c in sh.get('caps', []):
        txt, a0, a1 = c[:3]; st = c[3] if len(c) > 3 else 'w'
        a = fade(ts, a0, a1)
        if a <= 0 and not (a0 <= ts <= a1): continue
        if st == 'tag':
            items.append((txt, 3750, TAG_Y + 100, 80, 'rs', TAGC, a)); continue
        if st == 'big':
            items.append((txt, 1920, 1080 if sh['kind'] == 'card' else 1790, 230 if sh['kind'] == 'card' else 190, 'mm', F.WH, a)); continue
        items.append((txt, 1920, CAP_Y + row * 185, 165, 'ms', F.GOLD if st == 'gold' else F.WH, a)); row += 1
    return items


def clock_items(t, a=1.0):
    s = 'TODAY' if t < .005 else f'+{t:.2f} BILLION YEARS'
    return [(s, 3750, 160, 130, 'rs', F.GOLD, a)]


# ------------------------------------------------------------------ star formation (drawn): young stars brighten where the
# two discs overlap, a little after each pass. Our simulation has no gas, so this is an illustration and is labelled.
def burst_env(t):
    e = 0.0
    for t0, tp, t1, amp in ((4.08, 4.20, 4.70, 1.0), (5.15, 5.30, 5.80, .8), (5.95, 6.10, 6.60, .6)):
        if t0 < t < t1: e = max(e, amp * (ease((t - t0) / (tp - t0)) if t < tp else 1 - ease((t - tp) / (t1 - tp))))
    return e


def starburst(film, P, col, t):
    """the drawn star formation: after each pass, young stars light up in the galaxy centres and along the tidal
    tails and bridges (stars pulled well beyond where they started), as in Hubble's 2012 illustrations"""
    e = burst_env(t); film._newstars = None
    if e <= 0: return col
    gal = film.gal
    sel = np.where((gal.POP == 2) & (gal.R0 < 16))[0]
    own = gal.OWN[sel]; cen = np.where(own[:, None] == 0, film._c[0], film._c[1])
    r = np.linalg.norm(P[sel] - cen, axis=1)
    m = np.clip((r / np.maximum(gal.R0[sel], 1.0) - 1.4) / 1.0, 0, 1) + (r < 3.5) * .12
    b = 1 + 16 * e * m
    col = col.copy(); col[sel] *= b[:, None]
    film._newstars = (sel[m > .3], e)
    return col


def newstars(film, im, cam):
    """the drawn star-forming knots: pink and blue sparks where the discs overlap"""
    ns = getattr(film, '_newstars', None)
    if not ns or len(ns[0]) == 0: return im
    idx, e = ns; idx = idx[::max(1, len(idx) // 6000)]
    P = film.P[idx]; x, y, z = proj(cam, P); ok = z > 0
    half = np.arange(len(idx)) % 3 == 0
    im = splat(im, x[ok & ~half], y[ok & ~half], (255, 175, 215), .45 * e, r=.8)
    return splat(im, x[ok & half], y[ok & half], (170, 210, 255), .45 * e, r=.8)


# ------------------------------------------------------------------ our Sun's path (one star, integrated on its own)
def sun_track(film):
    if getattr(film, '_track', None) is None:
        Pi = np.load(f'{F.SIMD}/icP_{F.TAG}.npy', mmap_mode='r'); Vi = np.load(f'{F.SIMD}/icV_{F.TAG}.npy', mmap_mode='r')
        p = np.array(Pi[film.sun:film.sun + 1], np.float64); v = np.array(Vi[film.sun:film.sun + 1], np.float64)
        tt = np.concatenate([[0], np.cumsum(F.HS[:F.NS])]) * F.TU
        out = [p[0].copy()]; steps = list(range(0, F.NS + 1, 10))
        for a_, b_ in zip(steps[:-1], steps[1:]):
            F.lib.advance(1, p.reshape(-1), v.reshape(-1), a_, b_, F.HS, F.X1, F.X2); out.append(p[0].copy())
        film._track = (tt[steps], np.array(out))
    return film._track


# ------------------------------------------------------------------ the gold stars (start 7-9 kpc out in our galaxy, like the Sun)
def gold_idx(film):
    if getattr(film, '_gold', None) is None:
        gal = film.gal
        film._gold = np.where((gal.OWN == 0) & (gal.KIND == 0) & (gal.R0 > 7) & (gal.R0 < 9))[0]
    return film._gold


def splat(im, xs, ys, col, a, r=1.2, gain=6.0):
    if a <= 0 or len(xs) == 0: return im
    H, W = im.shape[:2]; ok = (xs >= 0) & (xs < W - 1) & (ys >= 0) & (ys < H - 1)
    acc = np.zeros((H, W), np.float32)
    np.add.at(acc, (ys[ok].astype(int), xs[ok].astype(int)), 1.0)
    acc = cv2.GaussianBlur(acc, (0, 0), max(.8, r * k() * 3))
    acc = np.clip(acc * gain, 0, 1)[..., None]
    lay = (acc * np.array(col[::-1], np.float32)).astype(np.uint8)
    return cv2.addWeighted(im, 1.0, lay, a, 0)


# ------------------------------------------------------------------ the frame
def frame2(self, f):
    _, si, u, t = F.FR[f]; sh = F.SHOTS[si]; gal = self.gal
    n = sum(1 for x in F.FR if x[1] == si); ts = (f - next(i for i, x in enumerate(F.FR) if x[1] == si)) / F.FPS
    kind = sh['kind']
    W, H = F.W, F.H
    if kind == 'card':
        im = np.zeros((H, W, 3), np.uint8)
        return F.text(im, caps_items(sh, ts))
    # exposure for everything seen from outside comes from the cold open's push ('wide'), so all outside shots match it
    if kind in ('orbit', 'both', 'shoulder') and 'wide' not in self.expo and not getattr(self, '_probe', False):
        fp = [i for i, x in enumerate(F.FR) if F.SHOTS[x[1]]['kind'] == 'push']
        self._probe = True
        for key, fi in (('wide', fp[0]), ('close', fp[-1])):
            img = self.frame(fi); self.expo[key] = 1.0 / max(np.percentile(img.mean(2), 99.95), 1e-12)
        self._probe = False; self._save_expo()
    P, c = self.goto(t, sh['t'][0])
    if getattr(self, '_hshot', None) != si: self.h = None; self.hstep = f; self._hshot = si
    if self.h is None or abs(f - self.hstep) >= 10:
        self.h = None; self.hstep = f
    gal.MESH_GALS = (1,) if kind in ('sky', 'fly') else (0, 1)
    col, h, dust, dtau = gal.attrs(P, c, t, h=self.h); self.h = h
    self._c = c; col = starburst(self, P, col, t)
    dtau = dtau * 4
    com = (c[0] * F.M1 + c[1] * F.M2) / F.MT; sun = P[self.sun]
    cm = sh.get('cam', {}); e = ease(u); upv = None
    items = []
    if kind == 'sky' or kind == 'fly':
        if kind == 'sky':
            look = target(sh.get('look', 'and'), c, com, sun, t) + np.array([0, 0, 1.0]) * lerp(0, 6, e)
            fov = lerp(*sh.get('fov', (104, 100)), e)
            cam = SkyCam(gal, sun, look, gal.RM[0] @ np.array([0, 0, 1.0]), fov, W, H)
        else:
            # among the stars, just above our disc, gliding along it toward the oncoming galaxy
            n0 = gal.RM[0] @ np.array([0, 0, 1.0]); dA = c[1] - sun; dA -= n0 * (dA @ n0); dA /= np.linalg.norm(dA)
            C = sun + n0 * lerp(.35, .25, e) + dA * lerp(-1.5, 1.5, e)
            cam = SkyCam(gal, C, C + dA * 10 - n0 * .6, n0, 80, W, H, cy=.5, znear=.02)
        img, st = gal.render(P, col, h, dust, dtau, cam, nsub=12, pointfrac=sh.get('pf', .0005), gss=1.0, zr=(cam.znear, 3000), sgmax=W * .03, zglow=1.5, pnear=sh.get('pn', .05))
        if hasattr(self, 'photo7'):
            ph, _ = self.photo_layer(cam, col, c, t, sky=True); img = img + ph * sh.get('photo', 1.0)
        if getattr(self, '_probe', False): return img
        key = sh.get('expo', sh['name'])
        if key not in self.expo:
            si0 = next(j for j, s_ in enumerate(F.SHOTS) if s_['name'] == key)
            f0 = next(i for i, x in enumerate(F.FR) if x[1] == si0)
            if f0 != f:
                self._probe = True; img0 = self.frame(f0); self._probe = False
            else: img0 = img
            self.expo[key] = 1.0 / max(np.percentile(img0.mean(2), 99.93), 1e-12); self._save_expo()
        im, _ = gal.tone(img * sh.get('glow', 1.0), st, exposure=self.expo[key] * sh.get('xs', 1.0), bloom=.22, star_gain=sh.get('sg', .7))
        if kind == 'sky':
            im = ground(im, sh, ts, u)
    else:
        if kind == 'orbit':
            tg = cm.get('tgt', ('com', 'com'))
            T0, T1 = target(tg[0], c, com, sun, t), target(tg[1], c, com, sun, t)
            D = math.exp(lerp(math.log(cm['D'][0]), math.log(cm['D'][1]), e))
            # when the target moves while pulling back, move it in step with the distance so the start stays in frame
            q = (D - cm['D'][0]) / (cm['D'][1] - cm['D'][0]) if cm['D'][1] != cm['D'][0] else e
            tgt = lerp(T0, T1, q)
            dirn = sph(lerp(*cm['el'], e), lerp(*cm['az'], e))
            if cm.get('frame') == 'mw': dirn = gal.RM[0] @ dirn        # angles relative to our galaxy's disc
            C = tgt + D * dirn
            if cm.get('align') == 'sun':   # roll the camera so the centre -> our Sun line runs left to right across the frame
                fw_ = (tgt - C) / np.linalg.norm(tgt - C); dv = sun - com; dv = dv - fw_ * (dv @ fw_)
                upv = np.cross(fw_, dv); upv /= np.linalg.norm(upv)
                tc = gal.Cam(C, tgt, up=upv, fov=52, W=W, H=H)
                if proj(tc, sun)[0] < proj(tc, com)[0]: upv = -upv      # our Sun on the right
            if cm.get('lift'):      # move the subject up the screen (kpc), leaving room for the caption below
                up_ = gal.Cam(C, tgt, up=upv if upv is not None else (0, 0, 1), fov=52, W=W, H=H).up; tgt = tgt - up_ * cm['lift']; C = C - up_ * cm['lift']
        elif kind == 'shoulder':
            # over our galaxy's shoulder: the Milky Way large in front, Andromeda ahead in the distance
            dA = c[1] - c[0]; sep = np.linalg.norm(dA); dA /= sep
            n0 = gal.RM[0] @ np.array([0, 0, 1.0]); side = np.cross(dA, n0); side /= np.linalg.norm(side)
            b = lerp(*cm.get('back', (45, 45)), e); hgt = lerp(*cm.get('up', (18, 18)), e); sd = lerp(*cm.get('side', (22, 22)), e)
            C = c[0] - dA * b + n0 * hgt + side * sd
            uM = c[0] - C; uM /= np.linalg.norm(uM); uA = c[1] - C; uA /= np.linalg.norm(uA)
            tgt = C + (uM * .42 + uA * .58) * 50          # look between the two, laid out across the frame
            v = uA - uM; upv = n0 - v * (n0 @ v) / (v @ v); upv /= np.linalg.norm(upv)
        else:   # both galaxies in frame, side-on to the line between them
            s_ = c[1] - c[0]; sep = np.linalg.norm(s_); sh_ = s_ / max(sep, 1e-9)
            z = np.array([0, 0, 1.0]); perp = np.cross(z, sh_); perp /= np.linalg.norm(perp)
            el = math.radians(lerp(*cm['el'], e)); az = math.radians(lerp(*cm.get('az', (0, 0)), e))
            dirn = math.cos(el) * (math.cos(az) * perp + math.sin(az) * sh_) + math.sin(el) * z
            D = max(cm.get('Dmin', 90), (sep + cm.get('pad', 70)) * cm.get('zoom', 1.0))
            tgt = com; C = com + D * dirn
        cam = gal.Cam(C, tgt, up=upv if upv is not None else (0, 0, 1), fov=58 if kind == 'shoulder' else 52, W=W, H=H)
        img, st = gal.render(P, col, h, dust, dtau, cam, nsub=6, pointfrac=.0002, gss=1.0)
        if hasattr(self, 'photo7'):
            ph, pm = self.photo_layer(cam, col, c, t); img = img * pm + ph; st = st * pm
        if getattr(self, '_probe', False): return img
        im, _ = gal.tone(img, st, exposure=self.expo['wide'] * sh.get('xs', 1.0), star_gain=.3, bloom=float(os.environ.get('PBLOOM', .08)))
    if kind != 'sky': im = newstars(self, im, cam)
    im = overlays(self, im, sh, cam, P, c, com, sun, t, u, ts)
    if sh.get('title'): items.append((sh['title'], 90, 160, 130, 'ls', F.GOLD, fade(ts, .2, sh['dur'] + 1)))
    if sh.get('clock'): items += clock_items(t)
    items += caps_items(sh, ts)
    items.append(('OUR SIMULATION · TIME SPED UP', 3750, TAG_Y, 80, 'rs', F.GR, 1.0))
    return F.text(im, items)


def ground(im, sh, ts, u):
    """the real-horizon plate under every sky (from the cold open), with the 'dry' and 'red Sun' variants"""
    pl = F.plate(); x = im.astype(np.float32); m = pl['m']
    fg = pl['fg']; glow = pl['glow'] * .55
    ov = sh.get('over', [])
    if 'dry' in ov:
        d = ease(ts / 9.0)
        haze = np.linspace(0, 1, F.H, dtype=np.float32)[:, None, None] ** 3 * np.array([55, 120, 200], np.float32) * d   # BGR: warm haze low down
        glow = glow + haze
        fg = fg * (1 - .35 * d) + np.array([30, 55, 85], np.float32) * .35 * d
    x = x * (1 - m) + glow * (1 - m) + fg * m
    if 'redsun' in ov:
        # our Sun at +6.8 billion years: starting to swell, about twice today's width and a little cooler (Sackmann et al. 1993).
        # Drawn to scale for this field of view, rising; its glow brightens the sky.
        fov = lerp(*sh.get('fov', (104, 100)), ease(u)); f = F.W / 2 / math.tan(math.radians(fov / 2))
        r = max(2.0, f * math.tan(math.radians(.2665 * 2.0))); cx = .82 * F.W; cy = lerp(.92, .73, ease(ts / 9.0)) * F.H
        yy, xx = np.ogrid[:F.H, :F.W]; d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
        disc = np.clip((r - d) / 1.5 + .5, 0, 1); halo = np.exp(-np.maximum(d - r, 0) / (.05 * F.H)); sky = np.exp(-np.maximum(d - r, 0) / (.35 * F.H))
        rise = ease(ts / 4.0)
        lay = disc[..., None] * np.array([150, 210, 255], np.float32) * 1.2 + halo[..., None] * np.array([60, 140, 255], np.float32) * .9 + sky[..., None] * np.array([20, 60, 150], np.float32) * .8
        x = x + lay * (1 - m) * rise
    return np.clip(x, 0, 255).astype(np.uint8)


def overlays(self, im, sh, cam, P, c, com, sun, t, u, ts):
    ov = sh.get('over', []); W, H = F.W, F.H; kk = k()
    if 'ring' in ov:
        a = fade(ts, .3, sh['dur'] + 1)
        im = self.ring(im, cam, sun, a)
        x, y, z = proj(cam, sun)
        if z > 0 and sh['name'] not in ('flung', 'moving') and 'paths' not in ov:
            im = F.text(im, [('OUR SUN', x / kk, y / kk + 175, 110, 'ms', F.WH, a)])
    if 'trail' in ov:
        tt, tr = sun_track(self)
        sel = (tt <= t) & (tt >= t - .35)
        if sel.sum() > 1:
            x, y, z = proj(cam, tr[sel]); ok = z > 0
            im = glow_line(im, np.stack([x[ok], y[ok]], 1), F.GOLD, 5, .9)
    if 'paths' in ov:
        x, y, z = proj(cam, sun)
        if z > 0:
            a = [fade(ts, .8 + .6 * i, sh['dur'] + 1) for i in range(3)]
            xc, yc, _ = proj(cam, com if sh['name'] == 'ask' else c[0])
            v = np.array([xc - x, yc - y]); L = np.linalg.norm(v) + 1e-6; v /= L; L = min(L * .8, 380 * kk)
            o = np.array([-v[1], v[0]])
            # keep the whole figure inside the frame: slide the Sun's point in from the edges if needed
            p = np.array([min(max(x, 700 * kk), W - 700 * kk), min(max(y, 450 * kk), H - 750 * kk)])
            im = arrow(im, p + v * 70 * kk, p + v * L, BLUE, a[0])
            im = arrow(im, p - v * 70 * kk, p - v * 380 * kk, F.GOLD, a[1])
            arc = [p + 170 * kk * (math.cos(q) * v + math.sin(q) * o) for q in np.linspace(.6, 2.6, 30)]
            im = arrow(im, arc[-2], arc[-1], F.WH, a[2]); im = glow_line(im, arc, F.WH, 6, a[2])
            def lab_at(q, d):     # a label just past point q along direction d, anchored so it never sits on its arrow
                x_, y_ = q + d * 45 * kk
                if abs(d[0]) > abs(d[1]) * .8: an = 'lm' if d[0] > 0 else 'rm'
                else: an = 'mt' if d[1] > 0 else 'ms'
                return x_, y_, an
            lab = [('INTO THE CENTRE', *lab_at(p + v * L, v), BLUE, a[0]), ('THROWN OUT', *lab_at(p - v * 380 * kk, -v), F.GOLD, a[1]),
                   ('STAYS PUT', *lab_at(p + o * 230 * kk, o), F.WH, a[2]), ('OUR SUN', *lab_at(p - o * 110 * kk, -o), F.WH, fade(ts, .3, sh['dur'] + 1))]
            cl = lambda x_, y_: (min(max(x_ / kk, 300), 3540), min(max(y_ / kk, 330), 1480))
            im = F.text(im, [(s_, *cl(x_, y_), 120, an, c_, a_) for s_, x_, y_, an, c_, a_ in lab])
    if 'mark_and' in ov:
        x, y, z = proj(cam, c[1]); a = fade(ts, .8, sh['dur'] + 1)
        if z > 0:
            lay = np.zeros_like(im); cv2.circle(lay, (int(x * 16), int(y * 16)), int(110 * kk * 16), F.GOLD[::-1], max(2, int(5 * kk)), cv2.LINE_AA, 4)
            im = cv2.addWeighted(im, 1, lay, a, 0)
    if 'moon' in ov:
        a = fade(ts, 2.0, sh['dur'] + 1)
        ring = np.array([[math.cos(q), math.sin(q), 0] for q in np.linspace(0, 2 * math.pi, 120)]) * 24.0
        pts = ring @ self.gal.RM[1].T + c[1]
        x, y, z = proj(cam, pts)
        if (z > 0).all():
            im = glow_line(im, np.stack([x, y], 1), F.WH, 4, a * .8, closed=True)
            rm = cam.f * math.tan(math.radians(.26)); xm = x.max() + rm * 1.6; ym = y.mean()
            lay = np.zeros_like(im); cv2.circle(lay, (int(xm * 16), int(ym * 16)), int(rm * 16), (230, 235, 240), -1, cv2.LINE_AA, 4)
            im = cv2.addWeighted(im, 1, lay, a, 0)
            im = F.text(im, [('THE MOON', (xm + rm * 2.2) / kk, ym / kk, 100, 'lm', F.WH, a)])
    if 'distance' in ov:
        a = fade(ts, 5.0, sh['dur'] + 1)
        x0, y0, _ = proj(cam, c[0]); x1, y1, _ = proj(cam, c[1])
        im = glow_line(im, [(x0, y0 + 60 * kk), (x1, y1 + 60 * kk)], F.WH, 4, a * .8)
        cl = lambda x_: min(max(x_ / kk, 380), 3460)
        im = F.text(im, [('MILKY WAY', cl(x0), y0 / kk - 150, 110, 'mm', F.WH, a), ('ANDROMEDA', cl(x1), y1 / kk - 150, 110, 'mm', F.WH, a)])
    if 'arrow' in ov:
        a = fade(ts, .4, sh['dur'] + 1)
        x0, y0, _ = proj(cam, c[0]); x1, y1, _ = proj(cam, c[1]); p0 = np.array([x1, y1]); p1 = np.array([x0, y0])
        d = p1 - p0; im = arrow(im, p0 + d * .15, p0 + d * lerp(.3, .75, ease(ts / 4)), RED, a, 8, 50)
    if 'halos' in ov:
        a = fade(ts, 1.0, sh['dur'] + 1) * .55
        fw = cam.fw; e1 = np.cross(fw, [0, 0, 1.0]); e1 /= np.linalg.norm(e1); e2 = np.cross(e1, fw)
        ring = np.array([[math.cos(q), math.sin(q), 0] for q in np.linspace(0, 2 * math.pi, 160)])
        for g, R in ((0, 280.), (1, 300.)):
            colr = (120, 170, 255) if g == 0 else (200, 150, 255)
            pts = c[g] + R * (ring[:, :1] * e1 + ring[:, 1:2] * e2)     # a sphere's outline: a circle facing the camera
            x, y, z = proj(cam, pts)
            if (z > 0).all():
                # the halo itself as a faint glow, brighter toward its centre (drawn at quarter size, then enlarged)
                q4 = 4; lay = np.zeros((H // q4, W // q4, 3), np.uint8); cx, cy, _ = proj(cam, c[g]); rr = np.hypot(x - cx, y - cy).mean() / q4
                for j, fr in enumerate((1.0, .7, .45)):
                    cv2.circle(lay, (int(cx / q4), int(cy / q4)), max(1, int(rr * fr)), tuple(int(v * .22) for v in colr[::-1]), -1, cv2.LINE_AA)
                lay = cv2.GaussianBlur(lay, (0, 0), max(1, rr * .25))
                im = cv2.addWeighted(im, 1, cv2.resize(lay, (W, H), interpolation=cv2.INTER_LINEAR), a * sh.get('hfill', 1.4), 0)
                im = glow_line(im, np.stack([x, y], 1), colr, 8, a, closed=True)
        if sh.get('names'):
            its = []
            for g, nm in ((0, 'MILKY WAY'), (1, 'ANDROMEDA')):
                x, y, z = proj(cam, c[g])
                if z > 0: its.append((nm, min(max(x / kk, 380), 3460), y / kk - 120, 100, 'mm', F.WH, fade(ts, 1.5, sh['dur'] + 1)))
            im = F.text(im, its)
    if 'paths_c' in ov:
        a = fade(ts, 2.0, sh['dur'] + 1)
        tt = np.concatenate([[0], np.cumsum(F.HS[:F.NS])]) * F.TU
        s1 = np.searchsorted(tt, t); idx = np.arange(0, s1 + 1, 20)
        for X, colr in ((F.X1r, (120, 170, 255)), (F.X2r, (200, 150, 255))):
            x, y, z = proj(cam, X[idx]); ok = z > 0
            im = glow_line(im, np.stack([x[ok], y[ok]], 1), colr, 5, a)
    if 'bh' in ov:
        a = fade(ts, 1.0, sh['dur'] + 1)
        tm = 6.0                                     # drawn merger moment
        if t < tm:
            pts = [proj(cam, c[g]) for g in (0, 1)]
            for g, lab in ((0, '4 MILLION SUNS'), (1, '140 MILLION SUNS')):
                x, y, z = pts[g]
                if z > 0:
                    im = black_hole(im, x, y, (30 if g == 0 else 44) * kk, a)
                    if sh['name'] == 'cores':
                        sgn = 1 if x >= pts[1 - g][0] else -1      # labels pushed apart, away from the other hole
                        im = F.text(im, [(lab, x / kk + sgn * 170, y / kk - 140, 110, 'ls' if sgn > 0 else 'rs', F.WH, a * fade(ts, 3.0, 99))])
        else:
            x, y, z = proj(cam, com)
            if z > 0: im = black_hole(im, x, y, 54 * kk, a)
    if 'flash' in ov:
        tm = 6.0
        if t >= tm:
            x, y, z = proj(cam, com); g_ = (t - tm) / .05
            if z > 0:
                im = soft_dot(im, x, y, 80 * kk * max(0, 1 - g_), (255, 255, 255), max(0, 1 - g_ * .7))
                r = 60 + 1800 * g_
                lay = np.zeros_like(im); cv2.circle(lay, (int(x * 16), int(y * 16)), int(r * kk * 16), (255, 230, 200), max(2, int(8 * kk)), cv2.LINE_AA, 4)
                lay = cv2.GaussianBlur(lay, (0, 0), 6 * kk + 1)
                im = cv2.addWeighted(im, 1, lay, max(0, 1.2 - g_), 0)
    if 'gold' in ov:
        gi = gold_idx(self); x, y, z = proj(cam, P[gi]); ok = z > 0
        im = (im.astype(np.float32) * (.5 if sh['name'] == 'answer' else .55)).astype(np.uint8)   # the galaxies step back; the gold stars lead
        if sh['name'] == 'answer':
            r = np.linalg.norm(P[gi] - com, axis=1); a = fade(ts, .5, 99)
            gn = max(1.0, (W / 1280) ** 2 * 15000 / max(1, len(gi)))     # same density look at any size and star count
            for m_, colr, al in ((r >= 12, F.GOLD, .9), ((r >= 4) & (r < 12), (205, 210, 220), .55), (r < 4, BLUE, .7)):
                im = splat(im, x[ok & m_], y[ok & m_], colr, a * al, r=1.0, gain=6 * gn)
        else:
            im = splat(im, x[ok], y[ok], F.GOLD, .85, r=1.0)
    if 'count' in ov:
        # real counts from the simulation: distance from our galaxy's centre, moving to the merged centre as they join
        gi = gold_idx(self); w = ease((t - 5.5) / .5); ctr = lerp(c[0], com, w)
        r = np.linalg.norm(P[gi] - ctr, axis=1); n = max(1, len(r))
        vals = [(r >= 12).sum() / n, ((r >= 4) & (r < 12)).sum() / n, (r < 4).sum() / n]
        fin = [('THROWN OUT', F.GOLD), ('STAYS PUT', F.WH), ('INTO THE CENTRE', BLUE)]
        a = fade(ts, 10.0, 99) if sh['name'] == 'replay' else 1.0
        its = []
        for i, ((lab, colr), v) in enumerate(zip(fin, vals)):
            x_ = 1920 + (i - 1) * 900
            its += [(lab, x_, 470, 105, 'ms', colr, a), (f'{round(v * 100)}%', x_, 660, 190, 'ms', colr, a)]
        im = F.text(im, its)
    if 'answer' in ov:
        # where our Sun started (8 kpc from the centre) and where it ends up, both measured from the merged centre
        fw = cam.fw; e1 = np.cross(fw, [0, 0, 1.0]); e1 /= np.linalg.norm(e1); e2 = np.cross(e1, fw)
        ring = np.array([[math.cos(q), math.sin(q)] for q in np.linspace(0, 2 * math.pi, 160)])
        a1 = fade(ts, 2.0, 99); a2 = fade(ts, 4.0, 99); a3 = fade(ts, 6.5, 99)
        pts = com + 8.0 * (ring[:, :1] * e1 + ring[:, 1:2] * e2); x, y, z = proj(cam, pts)
        if (z > 0).all():
            im = glow_line(im, np.stack([x, y], 1), F.WH, 5, a1 * .8, closed=True)
            xt, yt = x.min(), y[np.argmin(x)]      # the ring's left edge: its label sits beside it
        if not (z > 0).all(): xt, yt = W / 2, H * .3
        rs = float(np.linalg.norm(sun - com)); ly = int(round(rs * 3261.56 / 1000.0)) * 1000
        xs, ys, zs = proj(cam, sun); xc, yc, _ = proj(cam, com)
        if zs > 0:
            im = glow_line(im, [(xc, yc), (xs, ys)], F.GOLD, 5, a2 * .9)
            im = self.ring(im, cam, sun, a2)
        its = [('WHERE IT STARTED', xt / kk - 50, yt / kk - 20, 100, 'rs', F.WH, a1), ('26,000 LIGHT-YEARS', xt / kk - 50, yt / kk + 95, 90, 'rs', F.GR, a1)]
        if zs > 0:
            lx = min(max(xs / kk, 600), 3240); ly_ = min(max(ys / kk - 180, 1000), 1450)
            its += [('OUR SUN NOW', lx, ly_ - 110, 110, 'ms', F.GOLD, a2), (f'{ly:,} LIGHT-YEARS', lx, ly_, 95, 'ms', F.GOLD, a2)]
        its.append((f'OUR SUN: {max(2, round(rs / 8.0))} TIMES FARTHER OUT', 1920, CAP_Y + 120, 170, 'ms', F.GOLD, a3))
        im = F.text(im, its)
        self._answer = (rs, ly)
    return im


def install(film_module):
    global F
    F = film_module
    F.Film.frame2 = frame2
