"""Spin a ray-traced neutron star cheaply.

bh.c with NS_MAP=file traces the light paths once and writes, per pixel, the background (sky, linear RGB) and where on the
star's surface the ray lands (latitude, longitude, near/far side, lighting, weight). This module shades that surface for
any spin angle in a fraction of a second: a hot, mottled surface (near side blue-white, far side orange, as the gravity
comparison explains), a faint 30-degree grid, and two hot spots at magnetic poles tilted off the spin axis, so the spots
visibly sweep across the star as it turns (what NASA's NICER timed)."""
import functools, numpy as np, cv2

TW, TH = 2048, 1024


@functools.lru_cache(4)
def load(path):
    raw = np.fromfile(path, np.uint8)
    hdr = np.frombuffer(raw[:16].tobytes(), np.int32); W, H = int(hdr[1]), int(hdr[2])
    f = np.frombuffer(raw[16:].tobytes(), np.float32)
    bg = f[:W * H * 3].reshape(H, W, 3)
    m = f[W * H * 3:W * H * 8].reshape(H, W, 5)
    lat, lon, face, lam, w = (m[..., k].copy() for k in range(5))
    v = ((lat / np.pi + .5)).astype(np.float32)            # texture rows: 0 = south pole, 1 = north pole
    return dict(W=W, H=H, bg=bg[..., ::-1].copy(), lat=lat, lon=lon, face=np.clip((face + 1) / 2, 0, 1)[..., None],
                lam=lam[..., None], w=w[..., None], v=((1 - v) * (TH - 1)).astype(np.float32))


def _noise(seed, scales=((16, .35), (48, .35), (160, .3))):
    rng = np.random.default_rng(seed); out = np.zeros((TH, TW), np.float32)
    for s, a in scales:
        n = rng.random((s // 2, s)).astype(np.float32)
        n = np.hstack([n, n[:, :1]])                                   # wrap in longitude
        out += a * cv2.resize(n, (TW + TW // s, TH), interpolation=cv2.INTER_CUBIC)[:, :TW]
    return out


@functools.lru_cache(1)
def texture():
    """(brightness, hot-spot) maps over the surface, equirectangular."""
    lat = (np.pi / 2 - (np.arange(TH) + .5) / TH * np.pi)[:, None]; lon = ((np.arange(TW) + .5) / TW * 2 * np.pi - np.pi)[None, :]
    tex = .85 + .30 * (_noise(3) - .5) * 2
    gl = np.minimum(np.abs(np.sin(6 * lat)), np.abs(np.sin(6 * lon)))
    tex *= .86 + .14 * np.clip((gl - .015) / .04, 0, 1)                 # faint grid: only to read the turning
    n = np.stack([np.cos(lat) * np.sin(lon), np.sin(lat) * np.ones_like(lon), np.cos(lat) * np.cos(lon)], -1)
    def spot(la, lo):
        p = np.array([np.cos(la) * np.sin(lo), np.sin(la), np.cos(la) * np.cos(lo)])
        return np.exp(-(np.arccos(np.clip(n @ p, -1, 1)) / .14) ** 2)
    hot = 2.4 * (spot(np.radians(48), 0.0) + spot(np.radians(-48), np.pi))
    return tex.astype(np.float32), hot.astype(np.float32)


def _aces(x):
    x = x * .6; x = (x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14)
    return np.clip(x, 0, 1) ** (1 / 2.2)


def frame(path, spin, expo=0.8, far_gain=1.0):
    """BGR uint8 picture of the star turned by `spin` radians."""
    M = load(path); tex, hot = texture()
    u = (((M['lon'] + spin) / (2 * np.pi) + .5) % 1.0 * TW).astype(np.float32)
    T = cv2.remap(tex, u, M['v'], cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)[..., None]
    S = cv2.remap(hot, u, M['v'], cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)[..., None]
    near = np.array([.52, .76, 1.0], np.float32); far = np.array([1.0, .58, .22], np.float32)
    base = far * far_gain + (near - far * far_gain) * M['face']           # far_gain > 1 picks out the far side
    star = (base * T * (.45 + .55 * M['lam']) + S * np.array([1.0, .95, .9], np.float32)) * M['w'] * expo
    lin = M['bg'] + star
    img = (_aces(lin) * 255).astype(np.uint8)[..., ::-1]
    sm = cv2.resize(img, (M['W'] // 4, M['H'] // 4), interpolation=cv2.INTER_AREA)       # soft glow around the hot surface
    sm = cv2.GaussianBlur(sm, (0, 0), 8)
    return cv2.add(img, (cv2.resize(sm, (M['W'], M['H'])).astype(np.float32) * .6).astype(np.uint8))
