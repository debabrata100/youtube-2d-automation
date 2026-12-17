"""Oblique close-up of the lunar surface for impact shots (illustration).

A procedural, cratered height field (crater sizes follow a power law, as on real lunar ground) is lit per frame and
seen by a pinhole camera standing on the ground. Two layers: a fine `near` patch around the impact point and a coarse
`far` patch out to the horizon (the Moon's horizon is sharp: no air). Lighting: Sun (with cast shadows), earthshine
(soft, bluish) and the impact flash as a point light. The crater grows in place; ejecta are ballistic particles thrown
out as an inverted cone (the "ejecta curtain"), hot at first and glowing as they cool.

Units are metres and (film) seconds. Everything is deterministic for a given preset and time."""
import os, math, functools, numpy as np, cv2

W, H = 1920, 1080
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CACHE = os.path.join(ROOT, 'out', 'cache_terrain')


# ------------------------------------------------------------------ height field
def fbm(N, seed, octaves=7, base=4, gain=0.55):
    rng = np.random.default_rng(seed); out = np.zeros((N, N), np.float32); amp = 1.0; tot = 0.0
    for o in range(octaves):
        n = base * 2 ** o
        if n > N // 2: break
        r = rng.standard_normal((n + 3, n + 3)).astype(np.float32)
        big = cv2.resize(r, (N + int(3 * N / n), N + int(3 * N / n)), interpolation=cv2.INTER_CUBIC)
        out += big[:N, :N] * amp; tot += amp; amp *= gain
    return out / tot


def crater_profile(rr, R, depth=0.2, rim=0.04):
    """Height (m) of a simple bowl crater of radius R at normalised distance rr = r / R."""
    D = 2 * R; d = depth * D; hr = rim * D
    inside = -d + (d + hr) * rr ** 2
    outside = hr * np.clip(rr, 1, None) ** -3.0
    k = np.clip((rr - 0.92) / 0.16, 0, 1); k = k * k * (3 - 2 * k)
    return inside * (1 - k) + outside * k


def add_crater(h, alb, x, y, Rpx, px_m, depth=0.2, rim=0.04, fresh=0.0, rays=0.0, seed=0):
    """Add one crater (pixel centre x, y; radius Rpx) to height h (m) and albedo alb, in place."""
    N = h.shape[0]; ro = int(Rpx * (4.5 if fresh > 0 else 3.0)) + 2
    x0, x1, y0, y1 = max(0, int(x) - ro), min(N, int(x) + ro + 1), max(0, int(y) - ro), min(N, int(y) + ro + 1)
    if x1 <= x0 or y1 <= y0: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dx, dy = xx - x, yy - y; rr = np.sqrt(dx * dx + dy * dy) / max(Rpx, 1e-3)
    h[y0:y1, x0:x1] += crater_profile(rr, Rpx * px_m, depth, rim)
    if fresh > 0:
        halo = np.exp(-np.clip(rr - 1, 0, None) / 0.9) * (rr < 4.4)
        a = 1 + fresh * (0.55 * halo + 0.25 * (rr < 1))
        if rays > 0:
            rng = np.random.default_rng(seed); th = np.arctan2(dy, dx)
            ray = np.zeros_like(th)
            for c in rng.uniform(-math.pi, math.pi, 14):
                dth = np.angle(np.exp(1j * (th - c))); ray += np.exp(-(dth / rng.uniform(.03, .08)) ** 2)
            a += rays * fresh * np.clip(ray, 0, 1) * np.exp(-np.clip(rr - 1, 0, None) / 2.2) * (rr > 1)
        alb[y0:y1, x0:x1] *= a


def make_field(N, S, seed, rmax_frac=0.35, rmin_px=2.5, density=0.09, fresh_frac=0.08, albedo=0.30, roughness=0.02):
    """Height (m) and albedo maps for a square patch of half-width S metres at N px."""
    px_m = 2 * S / N
    h = fbm(N, seed, 8) * (S * roughness)
    alb = albedo * (1 + 0.12 * fbm(N, seed + 1, 5, base=3)) * (1 + 0.05 * fbm(N, seed + 2, 8, base=32))
    rng = np.random.default_rng(seed + 7)
    R = rmax_frac * N / 2
    while R >= rmin_px:
        n = rng.poisson(density * (N * N) / (R * R) / 1.5 ** 2 * 0.35)
        for _ in range(n):
            Rk = R * rng.uniform(1.0, 1.5); x, y = rng.uniform(-Rk, N + Rk, 2)
            deg = rng.uniform(0.04, 1.0) ** 2.6                       # most craters are old and softened
            fr = float(rng.random() < fresh_frac) * rng.uniform(.3, .9)
            add_crater(h, alb, x, y, Rk, px_m, depth=0.2 * max(deg, .05), rim=0.04 * max(deg, .1), fresh=fr, rays=0, seed=int(rng.integers(1e9)))
        R /= 1.5
    # boulders: small sharp bumps scattered near the fresher ground
    nb = int(N * N / 900)
    bx, by = rng.uniform(0, N, nb), rng.uniform(0, N, nb); bs = rng.pareto(2.5, nb) * 0.6 + 0.8
    bump = np.zeros((N, N), np.float32)
    for x, y, s in zip(bx, by, bs):
        r = max(1, int(s)); cv2.circle(bump, (int(x), int(y)), r, float(s * px_m * 0.7), -1, cv2.LINE_AA)
    h += cv2.GaussianBlur(bump, (0, 0), .8)
    h += fbm(N, seed + 3, 9, base=64, gain=.7) * px_m * 1.2                          # regolith grain
    alb *= 1 + 0.10 * fbm(N, seed + 4, 9, base=128, gain=.8)
    return h.astype(np.float32), np.clip(alb, 0.05, 0.9).astype(np.float32)


@functools.lru_cache(4)
def field(name, N, S, seed, **kw):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, f'{name}_{N}_{S}_{seed}.npz')
    if os.path.exists(p):
        z = np.load(p); return z['h'], z['a']
    h, a = make_field(N, S, seed, **kw); np.savez(p, h=h, a=a); return h, a


# ------------------------------------------------------------------ lighting
def normals(h, px_m):
    gx = cv2.Sobel(h, cv2.CV_32F, 1, 0, ksize=3) / (8 * px_m); gy = -cv2.Sobel(h, cv2.CV_32F, 0, 1, ksize=3) / (8 * px_m)
    n = 1.0 / np.sqrt(gx * gx + gy * gy + 1)
    return -gx * n, -gy * n, n          # (nx east, ny north, nz up); image rows run north -> south


def sun_shadow(h, px_m, az_deg, el_deg):
    """1 where lit, 0 in cast shadow, for a sun at azimuth az (0 = from +Y/north, 90 = from +X/east) and elevation el."""
    N = h.shape[0]; ang = 90 - az_deg     # rotate so the sun shines from the left (-x) side
    M = cv2.getRotationMatrix2D((N / 2, N / 2), -ang + 180, 1.0)
    hr = cv2.warpAffine(h, M, (N, N), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    g = hr + np.arange(N, dtype=np.float32)[None] * px_m * math.tan(math.radians(el_deg))
    lit = (g >= np.maximum.accumulate(g, axis=1) - 1e-3).astype(np.float32)
    lit = cv2.GaussianBlur(lit, (0, 0), .7)
    Mi = cv2.invertAffineTransform(M)
    return cv2.warpAffine(lit, Mi, (N, N), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def sun_vec(az, el):
    a, e = math.radians(az), math.radians(el)
    return np.array([math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)], np.float32)


# ------------------------------------------------------------------ camera
class Cam:
    def __init__(self, pos, yaw=0.0, pitch=-8.0, fov=70.0, roll=0.0):
        self.C = np.array(pos, np.float64); ps, th = math.radians(yaw), math.radians(pitch)
        self.F = np.array([math.sin(ps) * math.cos(th), math.cos(ps) * math.cos(th), math.sin(th)])
        self.R = np.array([math.cos(ps), -math.sin(ps), 0.0])
        self.U = np.cross(self.R, self.F)
        if roll:
            r = math.radians(roll); R2 = self.R * math.cos(r) + self.U * math.sin(r); self.U = self.U * math.cos(r) - self.R * math.sin(r); self.R = R2
        self.f = (W / 2) / math.tan(math.radians(fov / 2)); self.cx, self.cy = W / 2, H / 2

    def project(self, P):
        """P: (..., 3) world points -> screen x, y, depth."""
        d = np.asarray(P, np.float64) - self.C
        z = d @ self.F; x = self.cx + self.f * (d @ self.R) / np.maximum(z, 1e-6); y = self.cy - self.f * (d @ self.U) / np.maximum(z, 1e-6)
        return x, y, z

    def ground_h(self, S, N):
        """Homography: texture pixel (u, v) of a patch [-S, S]^2 at N px -> screen."""
        F, R, U, C, f = self.F, self.R, self.U, self.C, self.f
        rw = np.array([F[0], F[1], -C @ F]); rx = f * np.array([R[0], R[1], -C @ R]) + self.cx * rw
        ry = -f * np.array([U[0], U[1], -C @ U]) + self.cy * rw
        Hg = np.stack([rx, ry, rw]); k = 2 * S / N
        T = np.array([[k, 0, -S + k / 2], [0, -k, S - k / 2], [0, 0, 1]])
        return Hg @ T

    def below_horizon(self):
        """Mask of screen pixels whose ray meets the ground ahead (roll-aware)."""
        ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
        Dz = self.F[2] + (xs - self.cx) / self.f * self.R[2] - (ys - self.cy) / self.f * self.U[2]
        return Dz < -1e-4


# ------------------------------------------------------------------ the scene
class Scene:
    """A lunar surface around an impact point at the origin."""

    def __init__(self, name, S_near, S_far, seed=1, N_near=2048, N_far=1536, albedo=0.30, **kw):
        self.S, self.Sf = S_near, S_far; self.N, self.Nf = N_near, N_far
        self.h0, self.a0 = field(name + '_n', N_near, S_near, seed, albedo=albedo, **kw)
        hf, af = field(name + '_f', N_far, S_far, seed + 50, albedo=albedo, **kw)
        self.hf, self.af = hf, af
        self.pxm, self.pxmf = 2 * S_near / N_near, 2 * S_far / N_far

    @functools.lru_cache(4)
    def stamp(self, Rf, rays=1.0, seed=3):
        """Height change, albedo factor and melt mask of a fresh crater of radius Rf (m), centred, at this patch's scale."""
        Rp = Rf / self.pxm; n = int(Rp * 9) | 1
        dh = np.zeros((n, n), np.float32); am = np.ones((n, n), np.float32)
        add_crater(dh, am, n / 2, n / 2, Rp, self.pxm, .2, .04, 1.0, rays, seed=seed)
        rng = np.random.default_rng(seed); c = (np.arange(n, dtype=np.float32) + .5 - n / 2) / Rp
        rr = np.sqrt(c[None, :] ** 2 + c[:, None] ** 2)
        crack = np.abs(fbm(n, seed + 9, 6, base=6)); mm = np.clip(1 - rr / .6, 0, 1) ** .6 * np.clip(1.2 - crack * 5, 0, 1)
        return dh, am, mm.astype(np.float32)

    def height_at(self, X, Y):
        u = int((X + self.S) / self.pxm); v = int((self.S - Y) / self.pxm)
        if 0 <= u < self.N and 0 <= v < self.N: return float(self.h0[v, u])
        return 0.0

    def light(self, h, a, pxm, S, sun=None, sun_k=0.0, shadow=None, earth=None, earth_k=0.0, flash_P=None, flash_k=0.0,
              flash_col=(1.0, .93, .82), earth_col=(.62, .74, 1.0), glow=None):
        nx, ny, nz = normals(h, pxm)
        out = np.zeros(h.shape + (3,), np.float32)
        if sun_k > 0:
            s = sun_vec(*sun); ndl = np.clip(nx * s[0] + ny * s[1] + nz * s[2], 0, 1)
            ndl = ndl / (ndl + 0.35 * s[2] + 0.05) * (1 + 0.35 * s[2])           # lunar soil: flatter than Lambert
            if shadow is not None: ndl = ndl * shadow
            ndl = ndl + 0.035                                                          # light bounced from sunlit ground
            out += (ndl * sun_k)[..., None] * np.array((1.0, .98, .95), np.float32)
        if earth_k > 0:
            e = sun_vec(*earth); ndl = np.clip(nx * e[0] + ny * e[1] + nz * e[2], 0, 1) * .8 + .2
            out += (ndl * earth_k)[..., None] * np.array(earth_col, np.float32)
        if flash_k > 0 and flash_P is not None:
            N = h.shape[0]; c = (np.arange(N, dtype=np.float32) + .5) * pxm - S
            X = c[None, :]; Y = -c[:, None]
            lx, ly, lz = flash_P[0] - X, flash_P[1] - Y, flash_P[2] - h
            d2 = lx * lx + ly * ly + lz * lz + 1e-6; inv = 1 / np.sqrt(d2)
            ndl = np.clip((nx * lx + ny * ly + nz * lz) * inv, 0, 1)
            out += (ndl * flash_k / (d2 / flash_P[3] ** 2 + 1))[..., None] * np.array(flash_col, np.float32)
        out *= a[..., None]
        if glow is not None: out += glow
        return out

    def render(self, cam, t_light, crater=None, particles=None, stars=None, exposure=1.0, extra=None):
        """t_light: dict for Scene.light. crater: dict(R=metres, depth, rim, fresh, rays, melt) grown at the origin.
        Returns BGR uint8."""
        h = self.h0; a = self.a0; glow = None
        if crater and crater.get('R', 0) > 0:
            h = self.h0.copy(); a = self.a0.copy()
            dh, am, mm = self.stamp(crater['Rf'], crater.get('rays', 1.0), crater.get('seed', 3))
            sc = crater['R'] / crater['Rf']; n = max(3, int(dh.shape[0] * sc) | 1)
            dh_s = cv2.resize(dh, (n, n), interpolation=cv2.INTER_LINEAR) * sc
            am_s = 1 + (cv2.resize(am, (n, n), interpolation=cv2.INTER_LINEAR) - 1) * crater.get('fresh', .8)
            c0 = self.N // 2 - n // 2; sl = (slice(max(c0, 0), min(c0 + n, self.N)), slice(max(c0, 0), min(c0 + n, self.N)))
            o = max(0, -c0); k = sl[0].stop - sl[0].start
            h[sl] += dh_s[o:o + k, o:o + k]; a[sl] *= am_s[o:o + k, o:o + k]
            if crater.get('melt', 0) > 0:
                glow = np.zeros(h.shape + (3,), np.float32)
                ms = cv2.resize(mm, (n, n), interpolation=cv2.INTER_LINEAR)[o:o + k, o:o + k] * crater['melt']
                glow[sl] = ms[..., None] * np.array((1.0, .38, .1), np.float32) * 2.2
        sh = None
        if t_light.get('sun_k', 0) > 0 and t_light.get('sun') is not None:
            sh = sun_shadow(h, self.pxm, *t_light['sun'])
        near = self.light(h, a, self.pxm, self.S, shadow=sh, glow=glow, **t_light)
        shf = sun_shadow(self.hf, self.pxmf, *t_light['sun']) if t_light.get('sun_k', 0) > 0 and t_light.get('sun') is not None else None
        far = self.light(self.hf, self.af, self.pxmf, self.Sf, shadow=shf, **t_light)
        # project both layers
        Hn, Hf = cam.ground_h(self.S, self.N), cam.ground_h(self.Sf, self.Nf)
        img = np.zeros((H, W, 3), np.float32) if stars is None else stars.astype(np.float32) / 255 * .8
        gmask = cam.below_horizon()
        far_s = cv2.warpPerspective(far, Hf, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        mf = np.ones((self.Nf, self.Nf), np.float32); mf[:2] = 0; mf[-2:] = 0; mf[:, :2] = 0; mf[:, -2:] = 0
        mf_s = cv2.warpPerspective(mf, Hf, (W, H), flags=cv2.INTER_LINEAR) * gmask
        near_s = cv2.warpPerspective(near, Hn, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        N = self.N; mn = np.ones((N, N), np.float32); e = N // 10
        ramp = np.clip(np.minimum(np.arange(N), np.arange(N)[::-1]) / e, 0, 1).astype(np.float32)
        mn = np.minimum(ramp[None, :], ramp[:, None])
        mn_s = cv2.warpPerspective(mn, Hn, (W, H), flags=cv2.INTER_LINEAR) * gmask
        ground = far_s * (1 - mn_s[..., None]) + near_s * mn_s[..., None]
        img = img * (1 - mf_s[..., None]) + ground * mf_s[..., None]
        img = img * exposure
        if particles is not None: img = particles(img, cam)
        if extra is not None: img = extra(img, cam)
        img = img[..., ::-1]
        img = 1 - np.exp(-np.maximum(img, 0) * 1.25)                     # soft film shoulder for the flash
        return np.clip(img * 255 / (1 - math.exp(-1.25)) * .86, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------ ejecta
class Ejecta:
    """Ballistic ejecta from a crater of final radius Rf at the origin; launched during excavation (time tau)."""

    def __init__(self, Rf, n=40000, v0=None, g=12.0, tau=0.5, seed=5, rays=16, hot=0.6):
        rng = np.random.default_rng(seed)
        self.Rf, self.g, self.tau, self.hot = Rf, g, tau, hot
        v0 = v0 or math.sqrt(1.4 * Rf * g)
        u = rng.random(n); r0 = Rf * (0.15 + 0.8 * u ** 0.6)
        self.tl = tau * (r0 / Rf) ** 2.2                          # inner material leaves first
        self.v = np.clip(v0 * (r0 / Rf) ** -1.3, 0, 3.2 * v0) * rng.uniform(.8, 1.15, n)
        el = np.radians(rng.normal(46, 5, n))
        centers = rng.uniform(-math.pi, math.pi, rays); pick = rng.random(n) < .55
        phi = np.where(pick, centers[rng.integers(0, rays, n)] + rng.normal(0, .05, n), rng.uniform(-math.pi, math.pi, n))
        self.r0, self.phi, self.vh, self.vz = r0, phi, self.v * np.cos(el), self.v * np.sin(el)
        self.b = rng.uniform(.4, 1.0, n).astype(np.float32)

    def state(self, t):
        """Positions (x, y, z), alive mask, flight time, for time t since the hit."""
        tt = t - self.tl; alive = tt > 0
        z = self.vz * tt - .5 * self.g * tt * tt; alive &= z > -0.01
        rh = self.r0 + self.vh * np.clip(tt, 0, None)
        return np.stack([rh * np.cos(self.phi), rh * np.sin(self.phi), np.clip(z, 0, None)], -1), alive, tt

    def draw(self, img, cam, t, light=(.25, .3, .4), flash=0.0, size=1.0):
        P, alive, tt = self.state(t)
        if not alive.any(): return img
        P, tt, b = P[alive], tt[alive], self.b[alive]
        x, y, z = cam.project(P)
        ok = (z > .5) & (x > -5) & (x < W + 5) & (y > -5) & (y < H + 5)
        x, y, z, tt, b = x[ok], y[ok], z[ok], tt[ok], b[ok]
        heat = np.clip(1 - tt / self.hot, 0, 1) ** 1.5
        col = (np.array(light, np.float32)[None] * (0.7 + 0.6 * b[:, None]) * (1 + 5 * flash)
               + heat[:, None] * np.array((1.0, .5, .16), np.float32)[None] * 1.6)
        wgt = np.clip(cam.f * 0.03 * size / z, 0.3, 3.0) * b
        Hh, Wh = H // 2, W // 2
        xi, yi = np.clip((x / 2).astype(int), 0, Wh - 1), np.clip((y / 2).astype(int), 0, Hh - 1)
        idx = yi * Wh + xi
        den = np.bincount(idx, wgt, Hh * Wh).reshape(Hh, Wh).astype(np.float32)
        cs = np.stack([np.bincount(idx, wgt * col[:, k], Hh * Wh).reshape(Hh, Wh) for k in range(3)], -1).astype(np.float32)
        den = cv2.GaussianBlur(den, (0, 0), .9); cs = cv2.GaussianBlur(cs, (0, 0), .9)
        alpha = 1 - np.exp(-den * 0.9); colr = cs / np.maximum(den, 1e-6)[..., None]
        hot = cv2.GaussianBlur(cs * (heat.size > 0 and heat.max() > 0), (0, 0), 5) * .25           # glow of hot fragments
        alpha = cv2.resize(alpha, (W, H)); colr = cv2.resize(colr, (W, H)); hot = cv2.resize(hot, (W, H))
        return img * (1 - alpha[..., None]) + colr * alpha[..., None] + hot * .5


# ------------------------------------------------------------------ helpers for shots
def glow(img, x, y, r, col=(1.0, .95, .85), k=1.0):
    """Additive soft glow on a float RGB image (0..1)."""
    if k <= 0 or r <= 0: return img
    R = int(r * 12) + 2; x0, y0 = int(x) - R, int(y) - R
    a0, a1, b0, b1 = max(0, y0), min(H, y0 + 2 * R + 1), max(0, x0), min(W, x0 + 2 * R + 1)
    if a1 <= a0 or b1 <= b0: return img
    yy, xx = np.mgrid[a0:a1, b0:b1].astype(np.float32); d2 = (xx - x) ** 2 + (yy - y) ** 2
    g = (np.exp(-d2 / (2 * r * r)) + .3 * np.exp(-d2 / (2 * (3 * r) ** 2))) * k
    img[a0:a1, b0:b1] += g[..., None] * np.array(col, np.float32)
    return img


def rock(img, cam, P, radius, lit=(.5, .52, .6), seed=2, blur=None):
    """A small rocky sphere at world point P (radius m), lit from above-left; blur: screen streak vector (dx, dy)."""
    x, y, z = cam.project(np.array(P)[None]); x, y, z = float(x[0]), float(y[0]), float(z[0])
    if z <= 0: return img
    r = cam.f * radius / z
    if r < 0.6: return img
    R = int(r * 1.6) + 3; ys, xs = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32)
    X, Y = xs / r, -ys / r; rr = X * X + Y * Y
    rng = np.random.default_rng(seed); bumps = cv2.resize(rng.standard_normal((6, 6)).astype(np.float32), (2 * R + 1, 2 * R + 1), interpolation=cv2.INTER_CUBIC)
    m = (rr < (1 + .12 * bumps)).astype(np.float32); Z = np.sqrt(np.clip(1 - rr, 0, 1))
    sh = np.clip(-.55 * X + .5 * Y + .67 * Z, 0, 1) * .85 + .15
    tex = 0.8 + .25 * cv2.resize(rng.standard_normal((12, 12)).astype(np.float32), (2 * R + 1, 2 * R + 1), interpolation=cv2.INTER_CUBIC)
    spr = (sh * tex)[..., None] * np.array(lit, np.float32); m = cv2.GaussianBlur(m, (0, 0), .7)
    if blur is not None:
        L = int(max(abs(blur[0]), abs(blur[1]))) + 1
        k = np.zeros((2 * L + 1, 2 * L + 1), np.float32); cv2.line(k, (L, L), (int(L + blur[0]), int(L + blur[1])), 1.0, 1); k /= k.sum()
        pad = L; spr = cv2.copyMakeBorder(spr, pad, pad, pad, pad, cv2.BORDER_CONSTANT); m = cv2.copyMakeBorder(m, pad, pad, pad, pad, cv2.BORDER_CONSTANT)
        spr = cv2.filter2D(spr * m[..., None], -1, k); m = cv2.filter2D(m, -1, k); spr = spr / np.maximum(m[..., None], 1e-3); R += pad
    x0, y0 = int(x) - R, int(y) - R
    a0, a1, b0, b1 = max(0, y0), min(H, y0 + 2 * R + 1), max(0, x0), min(W, x0 + 2 * R + 1)
    if a1 <= a0 or b1 <= b0: return img
    mm = m[a0 - y0:a1 - y0, b0 - x0:b1 - x0, None]
    img[a0:a1, b0:b1] = img[a0:a1, b0:b1] * (1 - mm) + spr[a0 - y0:a1 - y0, b0 - x0:b1 - x0] * mm
    return img
