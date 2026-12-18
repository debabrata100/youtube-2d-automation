"""Engine for the Sun's-life Short: the satin cloth (C), camera, bodies, particles, bloom, text."""
import ctypes, math, os, functools
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__))
_lib = ctypes.CDLL(os.path.join(HERE, 'libcloth.so'))
_fp = np.ctypeslib.ndpointer(np.float32, flags='C_CONTIGUOUS')
_lib.render_cloth.argtypes = [ctypes.c_int, ctypes.c_int, _fp, ctypes.c_int, _fp, ctypes.c_int, _fp, ctypes.c_int, _fp, _fp,
                              ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_int, ctypes.c_int, _fp, _fp]
_lib.surf_many.argtypes = [ctypes.c_int, _fp, ctypes.c_int, _fp, ctypes.c_int, _fp, _fp]

W, H = 1080, 1920


def clamp(x, a=0.0, b=1.0): return min(max(x, a), b)
def eio(x): x = clamp(x); return x * x * (3 - 2 * x)
def ramp(t, a, b): return clamp((t - a) / (b - a))
def lerp(a, b, u): return a + (b - a) * u


class Cam:
    def __init__(self, az, el, D, tgt=(0, 0, 0), f=1500.0, cy=0.5):
        tgt = np.array(tgt, np.float64)
        self.C = tgt + D * np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
        fw = tgt - self.C; self.fw = fw / np.linalg.norm(fw)
        rt = np.cross(self.fw, [0, 0, 1.0]); self.rt = rt / np.linalg.norm(rt); self.up = np.cross(self.rt, self.fw)
        self.f, self.cx, self.cy = f, W / 2, H * cy

    def arr(self):
        return np.array([*self.C, *self.fw, *self.rt, *self.up, self.f, self.cx, self.cy, 0], np.float32)

    def proj(self, P):
        P = np.asarray(P, np.float64); d = P - self.C
        x = d @ self.rt; y = d @ self.up; z = d @ self.fw
        zz = np.maximum(z, 1e-3)
        return self.cx + self.f * x / zz, self.cy - self.f * y / zz, z


def _pack(masses, ripples):
    m = np.array(masses if masses else [(0, 0, 0, 1)], np.float32).reshape(-1)
    r = np.array(ripples if ripples else [(0, 0, -1, 0)], np.float32).reshape(-1)
    return m, max(len(masses), 1), r, max(len(ripples), 1)


def surf(xy, masses, ripples=()):
    xy = np.ascontiguousarray(np.asarray(xy, np.float32).reshape(-1, 2))
    m, nm, r, nr = _pack(list(masses), list(ripples))
    z = np.zeros(len(xy), np.float32)
    _lib.surf_many(len(xy), xy, nm, m, nr, r, z)
    return z


STYLE = dict(base=(.46, .52, .62), sheen=(.10, .13, .19), sky=(.30, .36, .50), gnd=(.05, .06, .09), fog=(.028, .034, .055),
             fogD=60.0, grid=1.0, gridStr=.10, spec=.18, specPow=24.0, ao=.05, weave=.10)


def cloth(cam, masses, ripples=(), lights=(), style=None, centre=(0, 0), Rmax=40.0, Nr=420, Na=900):
    st = dict(STYLE); st.update(style or {})
    s = np.array([*st['base'], *st['sheen'], *st['sky'], *st['gnd'], *st['fog'], st['fogD'], st['grid'], st['gridStr'],
                  st['spec'], st['specPow'], st['ao'], st['weave']], np.float32)
    Ls = np.array([list(l) for l in lights] or [[0, 0, 2, 1, 1, 1, 0, 5]], np.float32).reshape(-1)
    m, nm, r, nr = _pack(list(masses), list(ripples))
    rgb = np.zeros((H, W, 3), np.float32); dep = np.zeros((H, W), np.float32)
    _lib.render_cloth(W, H, cam.arr(), nm, m, nr, r, len(Ls) // 8, Ls, s, float(centre[0]), float(centre[1]), float(Rmax), Nr, Na, rgb, dep)
    return rgb, dep


@functools.lru_cache(4)
def backdrop(seed=5):
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    top = np.array((.010, .013, .028), np.float32); mid = np.array((.028, .034, .060), np.float32)
    g = top + (mid - top) * (yy ** 1.2)[..., None] if False else None
    g = np.broadcast_to((top[None, None] + (mid - top)[None, None] * yy[..., None]), (H, W, 3)).copy()
    rng = np.random.default_rng(seed)
    n = 1400; xs = rng.integers(0, W, n); ys = rng.integers(0, H, n); b = rng.uniform(.05, .9, n) ** 2.2
    for x, y, v in zip(xs, ys, b):
        g[y, x] += v * np.array((.9, .95, 1.0))
    g = cv2.GaussianBlur(g, (0, 0), .6) * 1.3
    return g


def tonemap(x):
    x = np.maximum(x, 0)
    a, b, c, d, e = 2.51, .03, 2.43, .59, .14                      # ACES (Narkowicz)
    y = (x * (a * x + b)) / (x * (c * x + d) + e)
    return np.clip(y, 0, 1) ** (1 / 2.2)


def to_u8(lin):
    return (tonemap(lin) * 255 + .5).astype(np.uint8)


def bloom(lin, thr=.8, k=1.0):
    br = np.maximum(lin - thr, 0)
    sm = cv2.resize(br, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    out = np.zeros_like(sm)
    for s, w in ((2, .5), (6, .35), (18, .25), (45, .18)):
        out += cv2.GaussianBlur(sm, (0, 0), s) * w
    return lin + cv2.resize(out, (W, H), interpolation=cv2.INTER_LINEAR) * k


def splat(img, dep, xs, ys, zs, cols, sizes, haze=0.0):
    """Additive soft points with a depth test against the cloth (z = view depth)."""
    xs = np.asarray(xs); ys = np.asarray(ys); zs = np.asarray(zs)
    ok = (xs > -20) & (xs < W + 20) & (ys > -20) & (ys < H + 20) & (zs > .1)
    xi = np.clip(xs.astype(int), 0, W - 1); yi = np.clip(ys.astype(int), 0, H - 1)
    vis = ok & (zs < dep[yi, xi] + .15)
    if not vis.any(): return img
    layer = np.zeros((H // 2, W // 2, 3), np.float32)
    xh = (xs[vis] / 2).astype(int).clip(0, W // 2 - 1); yh = (ys[vis] / 2).astype(int).clip(0, H // 2 - 1)
    np.add.at(layer, (yh, xh), np.asarray(cols)[vis])
    s = np.median(np.asarray(sizes)[vis]) if np.ndim(sizes) else sizes
    fine = cv2.GaussianBlur(layer, (0, 0), max(.6, s / 2))
    if haze > 0:
        sm = cv2.resize(layer, (W // 8, H // 8), interpolation=cv2.INTER_AREA) * 16
        hz = cv2.GaussianBlur(sm, (0, 0), 3.0)
        fine = fine + cv2.resize(hz, (W // 2, H // 2), interpolation=cv2.INTER_LINEAR) * haze * .25
    return img + cv2.resize(fine, (W, H), interpolation=cv2.INTER_LINEAR) * 4.0
