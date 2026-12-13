"""Relativistic starfield: the real sky (Yale bright stars + Gaia Milky Way glow) as seen by an observer moving at speed
beta (v/c) toward a chosen direction. Aberration crowds the stars toward the direction of motion; the Doppler factor
D = 1 / (gamma (1 - beta cos theta_obs)) brightens and blue-shifts what is ahead and dims and reddens what is behind.
Stars are splatted individually (crisp at any compression); the glow is remapped.
  render(beta, W, H, fov_deg, fwd=(l_deg, b_deg)) -> BGR uint8
"""
import sys, math, numpy as np, cv2
sys.path[:0] = ['scripts/realsky', 'scripts']
import sky as RS

D2R = math.pi / 180
_cache = {}


def _catalog():
    if 'cat' not in _cache:
        cat = RS.load_catalog()[0]; ra, dec = cat[:, 0] * D2R, cat[:, 1] * D2R
        eq = np.stack([np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)], -1)
        _cache['cat'] = (eq @ RS.RG.T, cat[:, 2], cat[:, 3])           # galactic unit vectors, mag, temperature
        m = cv2.imread(RS.GAIA).astype(np.float32) / 255
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)); m = cv2.GaussianBlur(m, (0, 0), 1.5)
        _cache['glow'] = np.clip((m - 0.08) / 0.92, 0, 1) ** 1.3
    return _cache['cat']


def _bb(T):
    """Approximate blackbody colour (BGR, 0..1) for temperature T (vectorised)."""
    t = np.clip(T, 1000, 40000) / 100
    r = np.where(t <= 66, 1.0, np.clip(1.29293618606 * np.maximum(t - 60, 1e-3) ** -0.1332047592, 0, 1))
    g = np.where(t <= 66, np.clip(0.390081578769 * np.log(t) - 0.631841443788, 0, 1), np.clip(1.12989086089 * np.maximum(t - 60, 1e-3) ** -0.0755148492, 0, 1))
    b = np.where(t >= 66, 1.0, np.where(t <= 19, 0.0, np.clip(0.543206789110 * np.log(np.maximum(t - 10, 1e-3)) - 1.19625408914, 0, 1)))
    return np.stack([b, g, r], -1)


def _basis(fwd):
    l, b = fwd[0] * D2R, fwd[1] * D2R
    f = np.array([math.cos(b) * math.cos(l), math.cos(b) * math.sin(l), math.sin(b)])
    up0 = np.array([0, 0, 1.0]) if abs(f[2]) < 0.95 else np.array([1.0, 0, 0])
    r = np.cross(f, up0); r /= np.linalg.norm(r); u = np.cross(r, f)
    return f, r, u


def render(beta, W=1920, H=1080, fov=100, fwd=(0.0, 0.0), gain=1.0, glow_gain=0.35):
    gvec, mag, T = _catalog(); f, r, u = _basis(fwd)
    beta = min(beta, 1 - 1e-12); gam = 1 / math.sqrt(1 - beta * beta)
    # --- stars: source direction -> observed direction (aberration toward f)
    c = gvec @ f; ct = (c + beta) / (1 + beta * c)                           # cos(theta_obs)
    perp = gvec - c[:, None] * f; pn = np.linalg.norm(perp, axis=1, keepdims=True); perp = perp / np.maximum(pn, 1e-12)
    st = np.sqrt(np.clip(1 - ct * ct, 0, 1)); d = ct[:, None] * f + st[:, None] * perp
    Dop = 1 / (gam * (1 - beta * ct))                                        # Doppler factor
    tf = math.tan(fov * D2R / 2); x = d @ r; y = d @ u; z = d @ f
    ok = z > 1e-6; px = W / 2 + (x / np.maximum(z, 1e-6)) / tf * (W / 2); py = H / 2 - (y / np.maximum(z, 1e-6)) / tf * (W / 2)
    img = np.zeros((H, W, 3), np.float32)
    # --- glow: for every output pixel, find the source direction (inverse aberration) and sample the Gaia map
    gs = 4; gw, gh = W // gs, H // gs
    xs = (np.arange(gw) + .5) / gw * 2 - 1; ys = 1 - (np.arange(gh) + .5) / gh * 2
    X, Y = np.meshgrid(xs * tf, ys * tf * H / W)
    dv = f[None, None] + X[..., None] * r + Y[..., None] * u; dv /= np.linalg.norm(dv, axis=-1, keepdims=True)
    cto = dv @ f; cs = (cto - beta) / (1 - beta * cto)                       # inverse aberration
    pp = dv - cto[..., None] * f; pp /= np.maximum(np.linalg.norm(pp, axis=-1, keepdims=True), 1e-12)
    sv = cs[..., None] * f + np.sqrt(np.clip(1 - cs * cs, 0, 1))[..., None] * pp
    gl = np.degrees(np.arctan2(sv[..., 1], sv[..., 0])); gb = np.degrees(np.arcsin(np.clip(sv[..., 2], -1, 1)))
    m = _cache['glow']; mh, mw = m.shape[:2]
    mx = ((0.5 - gl / 360) * mw).astype(np.float32) % mw; my = ((0.5 - gb / 180) * mh).astype(np.float32)
    glow = cv2.remap(m, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    Dg = 1 / (gam * (1 - beta * cto))
    tint = _bb(5500 * Dg) / _bb(np.full_like(Dg, 5500.0)).clip(0.05)
    glow = glow * np.minimum(Dg ** 2, 30)[..., None] * tint * glow_gain
    img += cv2.resize(glow.astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)
    # --- stars, brightest last
    fl = 10 ** (-0.4 * (mag - 1.0)) * Dop ** 2 * gain
    col = _bb(T * Dop)
    for i in np.argsort(fl):
        if not ok[i] or not (-4 <= px[i] < W + 4 and -4 <= py[i] < H + 4): continue
        a = fl[i]; rad = 0.9 + min(1.3, 0.45 * math.log10(1 + 10 * a))
        cv2.circle(img, (int(px[i] * 16), int(py[i] * 16)), int(rad * 16), tuple(float(v) for v in col[i] * min(1.6, 0.25 + 0.6 * a)), -1, cv2.LINE_AA, shift=4)
    img = img / (1 + img * 0.8)                                                # soft tone map
    return (np.clip(img, 0, 1) ** (1 / 1.15) * 255).astype(np.uint8)


if __name__ == '__main__':
    out = sys.argv[1]; betas = [float(b) for b in sys.argv[2].split(',')]
    ims = [render(b, 960, 540, 110, fwd=(0.0, 0.0)) for b in betas]
    for im, b in zip(ims, betas): cv2.putText(im, f'v = {b}c', (20, 520), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 215, 255), 2, cv2.LINE_AA)
    cv2.imwrite(out, np.vstack([np.hstack(ims[:2]), np.hstack(ims[2:4])]) if len(ims) >= 4 else np.vstack(ims))
