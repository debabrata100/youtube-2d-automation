"""Short 44: what you see while hovering (static observer) above a non-spinning black hole, looking up toward Earth.

Exact Schwarzschild light paths (units r_s = 1). A light ray reaching you at angle psi from straight up (the outward
radial direction) has impact parameter b = r sin(psi) / sqrt(1 - 1/r); it came from the sky direction at polar angle
Phi(psi) from Earth's direction (straight up), in the same azimuth:
    Phi = integral_0^u0 b du / sqrt(1 - b^2 u^2 (1 - u))            (ray heading out, no turning point)
    Phi = that + 2 integral_u0^ut (...)                                (r > 1.5, heading in, bounces at u_t)
Rays with no way out end on the black hole: black. Starlight from far away is blue-shifted by f = 1/sqrt(1 - 1/r).
Stars are splatted one by one (crisp at any compression), with both the direct and the wrap-around image; the faint
Milky Way glow is remapped per pixel.

render(r, W, H) -> float32 BGR linear image (not tone-mapped), plus the pixel of straight up (Earth's direction).
"""
import math, numpy as np, cv2

BC = math.sqrt(27) / 2                                      # critical impact parameter, 3*sqrt(3)/2 r_s
ELEV = 45.0                                                 # camera forward: 30 degrees above the horizontal
HALF_V = 115.0                                              # equidistant fisheye: 115 degrees from centre to top/bottom


def phi_table(f, n=6000):
    """psi grid (rad, from straight up) and Phi(psi) for the rays that reach the sky; psi beyond the last one is black.
    f = 1/sqrt(1 - r_s/r) (passed instead of r, so heights of nanometres above the edge keep their precision)."""
    k = 1.0 / f; u0 = 1 - k * k; r = 1 / u0
    smax_out = 1.0 if r >= 1.5 else min(1.0, BC * k / r)      # sin(psi) limit for outgoing rays that escape
    # outgoing branch: psi from 0 to asin(smax_out); dense near the end (critical rays)
    s = 1 - (1 - np.linspace(0, 1, n)) ** 3
    psi_out = np.arcsin(np.clip(s * smax_out, 0, 1 - 1e-12))
    if r >= 1.5: psi_out = s * (math.pi / 2)
    b = r * np.sin(psi_out) / k
    # Phi = int_0^u0 b du / sqrt(1 - b^2 u^2 (1-u)); substitute u = u0 (1 - (1-x)^2) to soften the end
    x = (np.arange(400) + 0.5) / 400; u = u0 * (1 - (1 - x) ** 2); du = u0 * 2 * (1 - x) / 400
    den = 1 - np.outer(b * b, u * u * (1 - u)); den = np.maximum(den, 1e-14)
    phi_out = (b[:, None] * du[None, :] / np.sqrt(den)).sum(1)
    psi, phi = [psi_out], [phi_out]
    if r > 1.5:                                             # heading in, but outside the critical cone: bounce and escape
        smin = BC * k / r                                    # sin(psi) of the shadow edge (psi measured from up)
        t = 1 - (np.linspace(0, 1, n)[1:]) ** 3              # from straight sideways toward the shadow edge
        sp = smin + (1 - smin) * t
        psi_in = math.pi - np.arcsin(np.clip(sp, 0, 1))     # > 90 degrees
        bi = r * sp / k
        # turning point: largest root below 2/3 of u^2(1-u) = 1/b^2 (bisection)
        lo = np.full_like(bi, u0); hi = np.full_like(bi, 2 / 3)
        for _ in range(60):
            mid = (lo + hi) / 2; f = mid * mid * (1 - mid) - 1 / (bi * bi)
            hi = np.where(f > 0, mid, hi); lo = np.where(f > 0, lo, mid)
        ut = lo
        den = np.maximum(1 - np.outer(bi * bi, u * u * (1 - u)), 1e-14)
        p1 = (bi[:, None] * du[None, :] / np.sqrt(den)).sum(1)
        # int_u0^ut: u = ut - (ut-u0) y^2, du = 2 (ut-u0) y dy ; integrand ~ 1/sqrt(c y^2) cancels y
        y = (np.arange(400) + 0.5) / 400
        uu = ut[:, None] - (ut - u0)[:, None] * y[None, :] ** 2
        g = np.maximum(1 - bi[:, None] ** 2 * uu * uu * (1 - uu), 1e-16)
        p2 = (bi[:, None] / np.sqrt(g) * 2 * (ut - u0)[:, None] * y[None, :] / 400).sum(1)
        psi.append(psi_in); phi.append(p1 + 2 * p2)
    return np.concatenate(psi), np.concatenate(phi)


def camera(W, H, elev=ELEV, half_v=HALF_V, cy=None):
    cy = H / 2 if cy is None else cy
    """Unit view direction per pixel (world: z = up toward Earth) and the pixel of straight up."""
    e = math.radians(elev); F = np.array([math.cos(e), 0, math.sin(e)]); U = np.array([-math.sin(e), 0, math.cos(e)])
    R = np.cross(F, U); sc = math.radians(half_v) / (H / 2)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); dx = xx + .5 - W / 2; dy = yy + .5 - cy
    rho = np.hypot(dx, dy) + 1e-9; th = rho * sc
    d = (np.cos(th)[..., None] * F + np.sin(th)[..., None] * ((dx / rho)[..., None] * R + (-dy / rho)[..., None] * U))
    zen_th = math.pi / 2 - e; zen = (W / 2, cy - zen_th / sc)
    return d.astype(np.float32), (F, U, R, sc, cy), zen


def to_pixel(dirs, cam, W, H):
    F, U, R, sc, cy = cam
    c = np.clip(dirs @ F, -1, 1); th = np.arccos(c)
    pr = dirs @ R; pu = dirs @ U; n = np.hypot(pr, pu) + 1e-12
    x = W / 2 + th / sc * pr / n; y = cy - th / sc * pu / n
    return x, y, th < math.radians(179)


_STARS = None
def stars(n=26000, seed=7):
    """Illustrative star field: random directions, a bright band (the galaxy's disk seen from its centre: Earth lies in
    it), magnitudes and colour temperatures."""
    global _STARS
    if _STARS is None:
        rng = np.random.default_rng(seed)
        v = rng.normal(size=(n, 3)); v /= np.linalg.norm(v, axis=1, keepdims=True)
        m = n // 2; v[:m, 0] *= 0.18; v[:m] /= np.linalg.norm(v[:m], axis=1, keepdims=True)   # half in a disk band (x ~ 0)
        bright = np.minimum(0.05 * (1 + rng.pareto(1.35, n)), 6.0)          # many faint stars, a few bright ones
        T = rng.choice([3500, 4500, 5500, 6500, 8000, 11000], n, p=[.3, .25, .18, .12, .1, .05]).astype(np.float32)
        _STARS = (v.astype(np.float32), bright.astype(np.float32), T)
    return _STARS


def bbc(T):
    t = np.clip(T, 1000, 40000) / 100
    r = np.where(t <= 66, 1.0, np.clip(1.29293618606 * np.maximum(t - 60, 1e-3) ** -0.1332047592, 0, 1))
    g = np.where(t <= 66, np.clip(0.390081578769 * np.log(t) - 0.631841443788, 0, 1),
                 np.clip(1.12989086089 * np.maximum(t - 60, 1e-3) ** -0.0755148492, 0, 1))
    b = np.where(t >= 66, 1.0, np.where(t <= 19, 0.0, np.clip(0.543206789110 * np.log(np.maximum(t - 10, 1e-3)) - 1.19625408914, 0, 1)))
    return np.stack([b, g, r], -1).astype(np.float32)


def render(f, W=1080, H=1920, elev=ELEV, half_v=HALF_V, tint=0.0, cy=None, cache={}):
    cy = H / 2 if cy is None else cy
    key = (W, H, round(elev, 4), round(half_v, 12), round(cy, 2))
    if key not in cache: cache.clear(); cache[key] = camera(W, H, elev, half_v, cy)
    d, cam, zen = cache[key]
    up = elev >= 89.999
    psi_t, phi_t = phi_table(f)
    psimax = psi_t.max()
    # --- glow (illustrative galaxy band + faint sky) remapped per pixel
    if up:                                                  # looking straight up: psi = fisheye angle, exactly
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float64); dx = xx + .5 - W / 2; dy = yy + .5 - cy
        psi = np.hypot(dx, dy) * cam[3]; az = np.arctan2(-dx, -dy)
    else:
        psi = np.arccos(np.clip(d[..., 2], -1, 1)); az = np.arctan2(d[..., 1], d[..., 0])
    lit = psi <= psimax
    order = np.argsort(psi_t); P = np.interp(psi, psi_t[order], phi_t[order])
    S = np.stack([np.sin(P) * np.cos(az), np.sin(P) * np.sin(az), np.cos(P)], -1)
    lane = 1 - 0.65 * np.exp(-(S[..., 0] / 0.035) ** 2)                 # a dark dust lane along the band
    clump = 1 + 0.35 * np.sin(9 * np.arctan2(S[..., 1], S[..., 2])) * np.sin(23 * np.arctan2(S[..., 1], S[..., 2]) + 1.7)
    band = np.exp(-(S[..., 0] / 0.20) ** 2) * 0.085 * lane * clump + 0.008
    img = np.zeros((H, W, 3), np.float32)
    img += (band * lit)[..., None] * np.array([0.55, 0.65, 0.8], np.float32)
    # --- stars: direct image (Phi = Theta) and wrap-around image (Phi = 2 pi - Theta, opposite azimuth)
    v, br, T = stars()
    Th = np.arccos(np.clip(v[:, 2], -1, 1)); sa = np.arctan2(v[:, 1], v[:, 0])
    o2 = np.argsort(phi_t); pp, ps = phi_t[o2], psi_t[o2]
    acc = np.zeros((H, W, 3), np.float32)
    for theta, azi, w in ((Th, sa, 1.0), (2 * np.pi - Th, sa + np.pi, 0.35)):
        ok = theta <= pp.max()
        ps_img = np.interp(theta[ok], pp, ps)
        # point-source magnification: (sin psi dpsi) / (sin Theta dTheta)
        dpdt = np.gradient(ps) / np.maximum(np.gradient(pp), 1e-12); mu = np.interp(theta[ok], pp, dpdt)
        mag = np.clip(np.abs(np.sin(ps_img) * mu / np.maximum(np.abs(np.sin(theta[ok])), 1e-6)), 0, 50)
        if up:
            rr = ps_img / cam[3]; x = W / 2 - rr * np.sin(azi[ok]); y = cy - rr * np.cos(azi[ok]); vis = ps_img < math.radians(170)
        else:
            dirs = np.stack([np.sin(ps_img) * np.cos(azi[ok]), np.sin(ps_img) * np.sin(azi[ok]), np.cos(ps_img)], -1).astype(np.float32)
            x, y, vis = to_pixel(dirs, cam, W, H)
        flux = br[ok] * w * np.clip(mag, 1, 8) ** 0.5
        col = bbc(T[ok] * min(f, 8.0)) * flux[:, None]
        if tint > 0: col = col * (1 - tint) + flux[:, None] * np.array([1.0, 0.55, 0.75], np.float32) * tint   # beyond visible: violet
        xi = np.round(x).astype(int); yi = np.round(y).astype(int)
        m = vis & (xi >= 0) & (xi < W) & (yi >= 0) & (yi < H)
        np.add.at(acc, (yi[m], xi[m]), col[m])
    k = W / 1080.0                                          # splat sizes scale with the output size
    bright = np.where(acc.max(-1, keepdims=True) > 1.2, acc, 0)
    acc = cv2.GaussianBlur(acc, (0, 0), 0.75 * k) * 2.2 + cv2.GaussianBlur(acc, (0, 0), 2.2 * k) * 0.35 \
        + cv2.GaussianBlur(bright, (0, 0), 7 * k) * 0.9                    # a soft glow round the bright ones only
    img += acc
    # blue shift brightens the incoming light; shown on a log scale so it never just clips
    img *= 1 + 0.35 * math.log10(f) ** 1.2 if f > 1 else 1
    if up: zen = (W / 2, cy)
    return img, zen, f, psimax


def tone(img):
    c = img * 0.9; c = (c * (2.51 * c + 0.03)) / (c * (2.43 * c + 0.59) + 0.14)
    return (np.clip(c, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)


if __name__ == '__main__':
    import sys
    for f in [float(a) for a in sys.argv[1:]]:
        im, zen, f, pm = render(f, 540, 960)
        cv2.imwrite(f'/tmp/hv_{f}.jpg', tone(im)); print('f=%.4g' % f, 'sky cone %.3g deg' % math.degrees(pm), zen)
