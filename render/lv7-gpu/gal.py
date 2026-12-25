"""LV7 look test: realistic galaxies from the Short 42 simulation (no cloth).
python3 gal.py out.jpg SHOT  (SHOT: crossing_out | sky375 | skycross | sky6 | halos)"""
import sys, os, math, ctypes
import numpy as np, cv2
from scipy.spatial import cKDTree

HERE_ = os.path.dirname(os.path.abspath(__file__))
TAG = os.environ.get('SIMTAG', 'big')
DATA_ = os.environ.get('SIMDIR', HERE_)
if os.environ.get('FILM'):
    S = None; M = None; CEN = None; _ic = np.load(os.environ['FILM_IC']); OWN, KIND, R0 = _ic['owner'], _ic['kind'], _ic['R0']
else:
    S = np.load(f'{DATA_}/snaps7_{TAG}.npy', mmap_mode='r'); M = np.load(f'{DATA_}/meta7_{TAG}.npz')
    CEN = M['cen']; OWN, KIND, R0 = M['owner'], M['kind'], M['R0']
TIMES = M['GY'] if M is not None else None
N = len(OWN)
rng = np.random.default_rng(11)

lib = ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'libgview.so'))
fp = np.ctypeslib.ndpointer(np.float32, flags='C_CONTIGUOUS')
I, F = ctypes.c_int, ctypes.c_float
lib.render.argtypes = [I, fp, fp, fp, I, F, F, I, fp, fp, fp, fp, I, I, I, fp, fp, I, F, F, F, F, F, F]


def rot(tilt, phi):
    k = np.array([math.cos(phi), math.sin(phi), 0.]); c, s = math.cos(tilt), math.sin(tilt)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + s * K + (1 - c) * K @ K


RM = [rot(math.radians(30), math.radians(60)), rot(math.radians(125), math.radians(-30))]
# populations (fixed per particle)
u = rng.random(N)
POP = np.where(KIND == 1, 0, np.where(u < .62, 1, np.where(u < .9, 2, 3)))   # 0 bulge, 1 old disc, 2 young, 3 dust tracer
ARMPH = rng.random(N)


KNN = int(os.environ.get('KNN', 16)); HF = float(os.environ.get('HF', .5))


def frame_at(gyr): return int(np.argmin(np.abs(TIMES - gyr)))


def state(gyr):
    k = frame_at(gyr)
    P = np.asarray(S[k], np.float64); c = CEN[k].astype(np.float64)
    return P, c, TIMES[k]


MESH_GALS = (0, 1)


def arm_factor(P, c, t):
    if os.environ.get('MESH'): return np.ones(N)
    """Two-armed log spiral in each galaxy's own plane; fades after the first pass (tides take over)."""
    a = np.ones(N)
    for g in (0, 1):
        m = OWN == g
        q = (P[m] - c[g]) @ RM[g]            # back into the disc plane
        R = np.hypot(q[:, 0], q[:, 1]) + 1e-3; th = np.arctan2(q[:, 1], q[:, 0])
        pitch = math.radians(22 if g == 0 else 19); om = (.9 if g == 0 else -.8) * t
        ph = 2 * (th - np.log(R) / math.tan(pitch) - om)
        a[m] = np.exp(1.0 * np.cos(ph)) / np.exp(1.0) * 1.9
    fade = np.clip((t - 3.85) / .6, 0, 1)
    return a * (1 - fade) + fade * 1.0


def _cell_counts(P, c):
    k = np.floor(P / c).astype(np.int64)
    key = (k[:, 0] + 100000) * 400000 * 400000 + (k[:, 1] + 100000) * 400000 + (k[:, 2] + 100000)
    u, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
    return cnt[inv]


def smooth_len(P):
    """Distance to about the KNN-th neighbour, from cell counts at two scales (fast for millions of stars)."""
    if os.environ.get('KNNTREE'):
        d, _ = cKDTree(P).query(P, k=KNN); return d[:, -1]
    out = np.full(len(P), 8.0)
    for c in (8.0, 2.0, .5):
        n = _cell_counts(P, c)
        r = (KNN / (n / c ** 3) * 3 / (4 * math.pi)) ** (1 / 3)
        ok = n >= 6
        out[ok] = r[ok]
    return out


_ATTR = {}


def _attr_static(key):
    """masks and constant multipliers for attrs(); they depend only on which galaxies carry photo discs"""
    if key not in _ATTR:
        d = dict(p0=POP == 0, p1=POP == 1, p2=POP == 2, p3=POP == 3, a1=OWN == 1)
        d['pk'] = d['p2'] & (ARMPH < .12)
        if key:
            rmax = np.where(OWN == 0, 17., 24.); taper = np.clip((rmax - R0) / (.35 * rmax), 0, 1) ** 1.5
            dk = (POP >= 1) & (POP <= 3) & np.isin(OWN, key)
            # the photo carries the bright core; inside ~MESHR kpc the particle disc fades to MESHC of its light,
            # otherwise the dense centre of the particle disc piles up into a flat white blob
            rc = float(os.environ.get('MESHR', 4.0)); c0 = float(os.environ.get('MESHC', .1))
            u = np.clip(R0 / rc, 0, 1); inner = c0 + (1 - c0) * u * u * (3 - 2 * u)
            d['dk'] = dk; d['dkm'] = (float(os.environ.get('MESHK', .35)) * taper[dk] * inner[dk])[:, None]
            d['dkm1'] = (float(os.environ.get('MESHK', .35)) * taper[dk])[:, None]     # the same without the inner fade
            d['bk'] = (POP == 0) & np.isin(OWN, key)
        _ATTR[key] = d
    return _ATTR[key]


def ease_(u): u = min(max(u, 0.0), 1.0); return u * u * (3 - 2 * u)


def attrs(P, c, t, h=None):
    arm = arm_factor(P, c, t)
    S = _attr_static(tuple(MESH_GALS) if (os.environ.get('MESH') and MESH_GALS) else None)
    col = np.zeros((N, 3))
    col[S['p0']] = (1.0, .74, .48); col[S['p0']] *= 1.6
    col[S['p1']] = (1.0, .88, .74)
    yb = arm ** 2.2
    col[S['p2']] = np.outer(yb[S['p2']], (.45, .65, 1.0)) * 1.8
    pk = S['pk']
    col[pk] = np.outer(yb[pk], (1.0, .42, .62)) * 1.3          # pink star-forming knots
    col[S['p3']] = (1.0, .9, .8)
    col[S['a1']] *= 1.5                                        # Andromeda is the bigger, brighter galaxy
    if 'dk' in S:
        # the photo discs carry most of the disc light; particles keep a soft thick-disc glow with no hard outer edge
        # after the second pass the photo discs dissolve, so the particles take back the core light (merged remnant)
        w = ease_(( t - 5.0) / .8)
        col[S['dk']] *= S['dkm'] if w <= 0 else S['dkm'] * (1 - w) + S['dkm1'] * w
        mb = float(os.environ.get('MESHB', .15))
        col[S['bk']] *= mb if w <= 0 else mb * (1 - w) + w   # the photo has its own bright core
    if h is None:
        h = np.clip(smooth_len(P) * HF, .03, 6.0); h[POP == 0] *= .7
    Rg = np.zeros(N)
    for g_ in (0, 1):
        m = OWN == g_; q = (P[m] - c[g_]) @ RM[g_]; Rg[m] = np.hypot(q[:, 0], q[:, 1])
    rin = np.clip((Rg - 2.0) / 2.0, 0, 1) if t < 3.9 else np.ones(N)
    dust = (POP == 3) & (rin > 0)
    dtau = (.05 / 16 * (1.184e6 / N) * rin[dust] * np.clip(arm[dust], .3, 3) ** 1.5) * (1 if t < 3.9 else max(.15, .7 - .35 * (t - 3.9)))
    return col.astype(np.float32), h.astype(np.float32), dust, dtau.astype(np.float32)


class Cam:
    def __init__(self, C, look, up=(0, 0, 1), fov=50, W=3840, H=2160, znear=.05):
        self.C = np.asarray(C, float); fw = np.asarray(look, float) - self.C; self.fw = fw / np.linalg.norm(fw)
        rt = np.cross(self.fw, up); self.rt = rt / np.linalg.norm(rt); self.up = np.cross(self.rt, self.fw)
        self.W, self.H = W, H; self.f = (W / 2) / math.tan(math.radians(fov) / 2); self.znear = znear

    def vec(self):
        return np.array([*self.C, *self.fw, *self.rt, *self.up, self.f, self.W / 2, self.H / 2, self.znear], np.float32)


def render(P, col, h, dust, dtau, cam, nsub=24, pointfrac=.06, ptmin=0.0, NL=7, gss=.8, mask=None, zr=(.05, 3000), sgmax=1e9, zglow=0.0, pnear=0.0):
    W, H = cam.W, cam.H
    _k = min(1.0, 1.184e6 / N); pointfrac *= _k; pnear *= _k
    keep = np.ones(N, bool) if mask is None else mask
    pos = np.ascontiguousarray(P[keep], np.float32); cc = np.ascontiguousarray(col[keep]); hh = np.ascontiguousarray(h[keep])
    dpos = np.ascontiguousarray(P[dust & keep], np.float32); dh = np.ascontiguousarray(h[dust & keep] * .8)
    dt = np.ascontiguousarray(dtau[(keep)[dust]] if mask is not None else dtau)
    if os.environ.get('RENDERER') == 'gl':
        import ggl
        img, st = ggl.render(pos, cc, hh, dpos, dt, dh, cam, nsub=nsub, pointfrac=pointfrac, ptmin=ptmin, NL=NL, gss=gss,
                             sgmax=sgmax, zglow=zglow, pnear=pnear, zr=zr)
        st = cv2.GaussianBlur(st, (0, 0), .7) * 3.0
        return img, st                     # ggl already clamps at 0
    tot = sum((W >> L) * (H >> L) * 3 for L in range(NL))
    glow = np.zeros(tot, np.float32); stars = np.zeros(H * W * 3, np.float32)
    lib.render(len(pos), pos.reshape(-1), cc.reshape(-1), hh, nsub, pointfrac, ptmin, len(dpos), dpos.reshape(-1), dt, dh,
               cam.vec(), W, H, NL, glow, stars, 48, zr[0], zr[1], gss, sgmax, zglow, pnear)
    img = np.zeros((H, W, 3), np.float32); o = 0
    for L in range(NL):
        lw, lh = W >> L, H >> L
        lv = glow[o:o + lw * lh * 3].reshape(lh, lw, 3); o += lw * lh * 3
        img += lv if L == 0 else cv2.resize(lv, (W, H), interpolation=cv2.INTER_CUBIC if L < 3 else cv2.INTER_LINEAR)
    st = stars.reshape(H, W, 3)
    st = cv2.GaussianBlur(st, (0, 0), .7) * 3.0
    return np.maximum(img, 0), st


def tone(img, st, exposure=None, bloom=.18, sky=(0, 0, 0), white=.995, star_gain=.85, star_ref=99.7):
    if exposure is None: exposure = 1.0 / max(np.percentile(img.mean(2), white * 100), 1e-12)
    # same arithmetic as before, done in place so a 4K frame needs far fewer full-size temporaries
    x = img * exposure
    small = cv2.resize(x, (x.shape[1] // 4, x.shape[0] // 4), interpolation=cv2.INTER_AREA)
    b = cv2.GaussianBlur(small, (0, 0), 18) + .5 * cv2.GaussianBlur(small, (0, 0), 5)
    bb = cv2.resize(b, (x.shape[1], x.shape[0]), interpolation=cv2.INTER_LINEAR); bb *= bloom
    x += bb; del bb
    x += np.array(sky, np.float32)
    y = x; np.multiply(y, -1.4, out=y); np.exp(y, out=y); np.subtract(1, y, out=y)
    sl = st.mean(2); nz = sl[sl > 0]
    if len(nz):
        ref = np.percentile(nz, star_ref); del sl, nz
        s = st / max(ref, 1e-20)
        np.multiply(s, -1.2, out=s); np.exp(s, out=s); np.subtract(1, s, out=s); s *= star_gain
        halo = cv2.GaussianBlur(s, (0, 0), 2.2); halo *= .35
        s += halo; del halo; np.clip(s, 0, 1, out=s)
        np.subtract(1, y, out=y); np.subtract(1, s, out=s); y *= s; del s; np.subtract(1, y, out=y)
    np.clip(y, 0, 1, out=y); np.power(y, 1 / 1.15, out=y)
    y *= 255; y += .5
    return y.astype(np.uint8)[:, :, ::-1], exposure


def horizon(img_bgr, y0=.80, seed=4):
    """Placeholder ridge silhouette (the film uses real horizon footage)."""
    H, W = img_bgr.shape[:2]; r = np.random.default_rng(seed)
    xs = np.linspace(0, 1, 2000); yy = np.zeros_like(xs)
    for k, a in ((3, .035), (7, .018), (19, .008), (53, .003)):
        yy += a * np.sin(2 * math.pi * (k * xs + r.random()))
    ys = ((y0 + yy) * H).astype(np.int32); px = (xs * (W - 1)).astype(np.int32)
    poly = np.concatenate([np.stack([px, ys], 1), [[W - 1, H], [0, H]]]).astype(np.int32)
    m = np.zeros((H, W), np.uint8); cv2.fillPoly(m, [poly], 255, lineType=cv2.LINE_AA)
    m = cv2.GaussianBlur(m, (0, 0), 1.2).astype(np.float32)[:, :, None] / 255
    # faint airglow just above the ridge
    g = np.exp(-np.clip((np.arange(H)[:, None] - (y0 - .02) * H), -1e9, 0) ** 2 / (2 * (.12 * H) ** 2))
    glow = (g[:, :, None] * np.array([28, 18, 10], np.float32) * .15)
    out = img_bgr.astype(np.float32) + glow * (1 - m)
    out = out * (1 - m) + m * np.array([6, 6, 8], np.float32)
    return np.clip(out, 0, 255).astype(np.uint8)
