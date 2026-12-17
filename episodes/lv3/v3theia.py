# v3.3: rock six, Theia, as one continuous 3D shot. exec'd into the plugins namespace after v3tide.py.
# Theia (about Mars-sized, 0.53 Earth radii) closes in on the molten young Earth, hits it at ~45 degrees on the word
# "collision", both worlds melt, molten rock sprays into space, wraps into a spiral arm and disk under Earth's gravity,
# and one clump pulls itself together into the Moon (after Kegerreis et al. 2022, NASA Ames / Durham: a Moon-like
# body can form within hours). Particles follow real central-gravity orbits; the clump also feels its own pull.
_TH_SO = os.path.join(HERE, 'theia3d.so')
if not os.path.exists(_TH_SO) or os.path.getmtime(_TH_SO) < os.path.getmtime(os.path.join(HERE, 'theia3d.c')):
    subprocess.run(['gcc', '-O3', '-march=native', '-ffast-math', '-fopenmp', '-shared', '-fPIC',
                    os.path.join(HERE, 'theia3d.c'), '-o', _TH_SO, '-lm'], check=True)


class _TBody(ctypes.Structure):
    _fields_ = [('c', ctypes.c_float * 3), ('r', ctypes.c_float), ('spin', ctypes.c_float), ('crack_gain', ctypes.c_float),
                ('glow', ctypes.c_float), ('heat_all', ctypes.c_float), ('temp', ctypes.c_float), ('imp', ctypes.c_float * 3),
                ('front', ctypes.c_float), ('ring', ctypes.c_float), ('wound', ctypes.c_float), ('tint', ctypes.c_float * 3),
                ('uoff', ctypes.c_float), ('on', ctypes.c_int)]


class _THScene(ctypes.Structure):
    _fields_ = [('cam', ctypes.c_float * 3), ('fwd', ctypes.c_float * 3), ('right', ctypes.c_float * 3), ('up', ctypes.c_float * 3),
                ('fov', ctypes.c_float), ('sun', ctypes.c_float * 3), ('time', ctypes.c_float), ('b', _TBody * 3)]


_thlib = ctypes.CDLL(_TH_SO)
_thlib.render.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.POINTER(_THScene),
                          ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
_thlib.splat.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.POINTER(_THScene), ctypes.c_void_p, ctypes.c_int, ctypes.c_float]

TH_GM = 16.6                     # Earth radius = 1; a circular orbit at r = 3 takes ~8 sim seconds
TH_RT = .53                      # Theia radius (Mars / Earth)
TH_B = (1 + TH_RT) * math.sin(math.radians(45))
TH_XC = -(1 + TH_RT) * math.cos(math.radians(45))
TH_CDIR = np.array([-1.0, 1.0, 0.0]) / math.sqrt(2)


def sphere_fbm(Wt, Ht, seed, octaves=7, base=3, gain=.55):
    """fBm sampled on the sphere (3D value noise), so equirectangular maps have no seam and no pole pinch."""
    rng = np.random.default_rng(seed)
    lon = (np.arange(Wt) + .5) / Wt * 2 * np.pi - np.pi; lat = np.pi / 2 - (np.arange(Ht) + .5) / Ht * np.pi
    LO, LA = np.meshgrid(lon.astype(np.float32), lat.astype(np.float32))
    X, Y, Z = np.cos(LA) * np.cos(LO), np.cos(LA) * np.sin(LO), np.sin(LA)
    out = np.zeros((Ht, Wt), np.float32); amp = 1.0; tot = 0.0
    for o in range(octaves):
        f = base * 2 ** o; salt = np.uint32(rng.integers(1, 2 ** 31))
        x, y, z = (X + 1) * f + 1, (Y + 1) * f + 1, (Z + 1) * f + 1
        x0, y0, z0 = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32), np.floor(z).astype(np.int32)
        fx, fy, fz = x - x0, y - y0, z - z0
        fx, fy, fz = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy), fz * fz * (3 - 2 * fz)
        v = 0
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    w = (fx if dx else 1 - fx) * (fy if dy else 1 - fy) * (fz if dz else 1 - fz)
                    h = ((x0 + dx).astype(np.uint32) * np.uint32(73856093)) ^ ((y0 + dy).astype(np.uint32) * np.uint32(19349663)) \
                        ^ ((z0 + dz).astype(np.uint32) * np.uint32(83492791)) ^ salt
                    h ^= h >> np.uint32(13); h *= np.uint32(0x5bd1e995); h ^= h >> np.uint32(15)
                    v = v + w * (h.astype(np.float32) / np.float32(2 ** 32) * 2 - 1)
        out += amp * v; tot += amp; amp *= gain
    return out / tot


def _cached_tex(name, fn):
    p = os.path.join('/tmp', name + '.npy')
    if os.path.exists(p): return np.load(p)
    a = fn(); np.save(p + '.tmp.npy', a); os.replace(p + '.tmp.npy', p); return a


@functools.lru_cache(1)
def _th_tex():
    def mk():
        z = lambda a: (a - a.mean()) / (a.std() + 1e-6)
        n1, n2, n3 = z(sphere_fbm(2048, 1024, 71, 7, 2)), z(sphere_fbm(2048, 1024, 72, 7, 4, .6)), z(sphere_fbm(2048, 1024, 73, 6, 12, .6))
        crust = np.clip(.085 + .045 * n1 + .025 * n3, .02, .3)
        ridge = lambda a, w: np.clip(1 - np.abs(a) / w, 0, 1) ** 2.5
        ck = np.clip(ridge(n2, .16) * 1.0 + ridge(n3, .12) * .55 * (n1 > -.3), 0, 1)
        return np.dstack([crust * 1.1, crust * .9, crust * .8, ck])
    a = _cached_tex('theia_tex_v2', mk)
    return (np.ascontiguousarray((np.clip(a[..., :3], 0, 1) * 255).astype(np.uint8)),
            np.ascontiguousarray((np.clip(a[..., 3], 0, 1) * 255).astype(np.uint8)))


def _th_rate(tau):
    """Sim seconds per film second after the hit: slow motion through the impact, then time races ("a few hours")."""
    return .32 + 1.45 * eio((tau - 1.8) / 3.5)


def _th_s(tau):
    if tau <= 0: return 0.0
    xs = np.linspace(0, tau, 400); return float(np.trapezoid([_th_rate(x) for x in xs], xs))


def _th_sim(post, fps=30, N=72000, seed=5):
    """Integrate the debris once; cache the particle positions for every film frame after the hit."""
    key = os.path.join(CACHE if 'CACHE' in globals() else '/tmp', f'theia_sim_v2_{N}_{seed}_{post:.2f}.npz')
    if os.path.exists(key):
        z = np.load(key); return z['P'], z['A'], z['L'], z['T0'], z['G'], z['S']
    rng = np.random.default_rng(seed)
    fr = dict(splash=.36, graze=.24, disk=.30, clump=.10)
    G = rng.choice(4, N, p=list(fr.values()))
    L = np.zeros(N); r0 = np.zeros(N); th = np.zeros(N); vt = np.zeros(N); vr = np.zeros(N); vz = np.zeros(N)
    th0 = math.radians(135)
    for g, (l0, l1, a, b, t0, t1, rr0, rr1, zs) in enumerate([(0, .9, .25, .75, .15, .6, 1.02, 1.12, .25), (.2, 1.4, .80, .97, 0, .25, 1.05, 1.3, .08),
                                                             (.5, 1.6, .98, 1.20, 0, .3, 1.1, 1.4, .05), (1.1, 1.45, 1.16, 1.19, .06, .1, 1.5, 1.62, .02)]):
        m = G == g; k = m.sum()
        L[m] = rng.uniform(l0, l1, k); r0[m] = rng.uniform(rr0, rr1, k)
        vt[m] = rng.uniform(a, b, k); vr[m] = rng.uniform(t0, t1, k); vz[m] = rng.normal(0, zs, k)
    th = th0 - math.radians(72) * (L / 1.6) ** .8 + rng.normal(0, .06, N)
    th[G == 3] = th0 - math.radians(72) * (1.3 / 1.6) ** .8 + rng.normal(0, .05, (G == 3).sum())
    vc = np.sqrt(TH_GM / r0)
    P0 = np.stack([r0 * np.cos(th), r0 * np.sin(th), rng.normal(0, .04, N)], 1)
    cl = G == 3; P0[cl] += rng.normal(0, .07, (cl.sum(), 3))
    tang = np.stack([np.sin(th), -np.cos(th), np.zeros(N)], 1); rad = np.stack([np.cos(th), np.sin(th), np.zeros(N)], 1)
    V0 = (tang * vt[:, None] + rad * vr[:, None]) * vc[:, None]; V0[:, 2] = vz * vc
    T0 = rng.uniform(1.0, 1.45, N); T0[G == 0] += .1
    # film frames after the hit -> sim times
    taus = np.arange(int(post * fps) + 2) / fps; S = np.array([_th_s(x) for x in taus])
    P = np.zeros((N, 3)); Vv = np.zeros((N, 3)); act = np.zeros(N, bool); dead = np.zeros(N, bool)
    out = np.zeros((len(S), N, 3), np.float16); alive = np.zeros((len(S), N), bool)
    s, dt, fi = 0.0, .004, 0
    def accel(P):
        r2 = (P ** 2).sum(1) + 1e-4; return -TH_GM * P / (r2 ** 1.5)[:, None]
    while fi < len(S):
        new = (~act) & (L <= s)
        if new.any(): P[new] = P0[new]; Vv[new] = V0[new]; act |= new
        live = act & ~dead
        A = np.zeros_like(P); A[live] = accel(P[live])
        cm = live & cl
        if s > 1.6 and cm.sum() > 10:                       # the clump's own gravity (soft harmonic pull + damping)
            c0 = P[cm].mean(0); v0 = Vv[cm].mean(0); k = 9.0 * eio((s - 1.6) / 2.5)
            A[cm] += -k * (P[cm] - c0) - 2.8 * (Vv[cm] - v0) * eio((s - 1.6) / 2.5)
            if s > 4.0:                                      # the newborn Moon settles toward a rounder orbit (r ~ 3)
                rc = np.linalg.norm(c0[:2]); rh = np.array([c0[0], c0[1], 0]) / max(rc, 1e-6); th_ = np.array([rh[1], -rh[0], 0])
                vr_ = v0 @ rh; vt_ = v0 @ th_; w = eio((s - 4.0) / 3.0)
                A[cm] += w * (-2.0 * (rc - 3.0) * rh - 1.6 * vr_ * rh + 1.2 * (math.sqrt(TH_GM / max(rc, 1.0)) - vt_) * th_)
        Vv[live] += A[live] * dt; P[live] += Vv[live] * dt
        hit = live & ((P ** 2).sum(1) < .985 ** 2) & ~cl
        dead |= hit
        s += dt
        while fi < len(S) and S[fi] <= s:
            out[fi] = P; alive[fi] = act & ~dead; fi += 1
    np.savez(key + '.tmp.npz', P=out, A=alive, L=L, T0=T0, G=G, S=S); os.replace(key + '.tmp.npz', key)
    return out, alive, L, T0, G, S


def _th_cam_keys(t_size, t_young, t_hit, d):
    def theia_c(u):
        dl = t_hit - u; return np.array([TH_XC - .62 * dl - .03 * dl * dl, TH_B, 0.0])
    k0 = theia_c(0); k1 = theia_c(t_young)
    return [(0.0, k0 + np.array([-2.6, -1.25, .5]), k0 * .35),
            (t_young, k1 + np.array([-2.3, -1.6, .55]), k1 * .3),
            (t_hit - .6, np.array([-1.3, -2.6, 4.4]), np.array([-.45, .45, 0])),
            (t_hit + 2.4, np.array([-1.2, -1.9, 3.7]), np.array([-.25, .55, 0])),
            (t_hit + 6.0, np.array([.2, -4.6, 5.3]), np.array([.1, .3, 0])),
            (d, np.array([1.6, -5.8, 6.3]), np.array([.3, .3, 0]))], theia_c


def theia3d(t, d, t_size=3.4, t_young=5.8, t_hit=9.7, t_moon=15.9, t_hours=21.1, ss=2):
    keys, theia_c = _th_cam_keys(t_size, t_young, t_hit, d)
    for (u0, p0, g0), (u1, p1, g1) in zip(keys, keys[1:]):
        if t <= u1: s_ = eio((t - u0) / (u1 - u0)); break
    else: (u0, p0, g0), (u1, p1, g1), s_ = keys[-2], keys[-1], 1.0
    cam, tgt = p0 + (p1 - p0) * s_, g0 + (g1 - g0) * s_
    if t < keys[1][0]:                                  # ride with Theia over its shoulder
        cam = theia_c(t) + lerp(np.array([-2.6, -1.25, .5]), np.array([-2.3, -1.6, .55]), eio(t / keys[1][0]))
        tgt = theia_c(t) * lerp(.35, .3, eio(t / keys[1][0]))
    tau = t - t_hit; sim_s = _th_s(tau)
    if tau > 0:
        P_, A_, L_, T0_, G_, S_ = _th_sim(d - t_hit + .2)
        cl_ = (G_ == 3) & A_[min(int(tau * 30), len(S_) - 1)]
        mc_ = P_[min(int(tau * 30), len(S_) - 1)][cl_].astype(np.float32).mean(0) if cl_.sum() > 50 else np.zeros(3)
        w_ = .38 * eio((t - (t_moon - 2.5)) / 2.5); tgt = tgt * (1 - w_) + mc_ * w_
        cam = cam + mc_ * w_ * .5
    if tau > 0:                                         # impact shake
        a = .05 * math.exp(-tau / .9); cam = cam + a * np.array([math.sin(tau * 71), math.sin(tau * 53 + 1), math.sin(tau * 37 + 2)])
    C = _look(cam, tgt, 38)
    al, ck = _th_tex()
    S = _THScene(); S.cam[:] = C['cam']; S.fwd[:] = C['f']; S.right[:] = C['r']; S.up[:] = C['u']; S.fov = C['fov']
    sun = np.array([-.5, -.75, .45]); S.sun[:] = sun / np.linalg.norm(sun); S.time = t
    imp = np.array([-.5, .87, 0.0])
    E = S.b[0]; E.c[:] = (0, 0, 0); E.r = 1.0; E.spin = t * .12; E.tint[:] = (1.0, .92, .85); E.uoff = 0; E.on = 1; E.imp[:] = imp
    E.crack_gain = 1.25; E.glow = .45; E.temp = .55; E.heat_all = 0; E.front = -1; E.ring = 0; E.wound = 0
    if tau > 0:
        E.front = .05 + 2.3 * (1 - math.exp(-sim_s / 2.0)); E.ring = math.exp(-sim_s / 1.4); E.wound = math.exp(-sim_s / 3.5)
        E.heat_all = eio((sim_s - 3.0) / 6.0) * .85; E.temp = .6 + .8 * math.exp(-sim_s / 7.0); E.glow = .35 + .6 * math.exp(-sim_s / 5) + .25
    T = S.b[1]; T.tint[:] = (1.05, .78, .62); T.uoff = .37; T.spin = t * .1; T.crack_gain = .85; T.glow = .35; T.temp = .5; T.imp[:] = (1, 0, 0); T.front = -1
    if tau <= 0:
        T.c[:] = theia_c(t); T.r = TH_RT; T.on = 1
    else:
        k = eio(sim_s / 1.25); c0 = theia_c(t_hit); c1 = np.array([-.25, .55, 0])
        T.c[:] = c0 + (c1 - c0) * k; T.r = TH_RT * (1 - k) ** .7; T.on = int(T.r > .02)
        T.heat_all = 1.0; T.temp = 1.3; T.crack_gain = 1.2; T.glow = .9
    Mo = S.b[2]; Mo.on = 0
    f = np.ascontiguousarray(_space() * .75, np.float32)
    parts = None
    if tau > 0:
        P, A, L, T0, G, Ss = _th_sim(d - t_hit + .2)
        fi = min(int(tau * 30), len(Ss) - 1); pos = P[fi].astype(np.float32); al_ = A[fi]
        cl = (G == 3) & al_
        if cl.sum() > 50:
            cc = pos[cl].mean(0); rms = float(np.sqrt(((pos[cl] - cc) ** 2).sum(1).mean()))
            mr = .27 * eio((.42 - rms) / .26)
            if mr > .02:
                Mo.on = 1; Mo.c[:] = cc; Mo.r = mr; Mo.spin = t * .2; Mo.tint[:] = (1, .9, .8); Mo.uoff = .61; Mo.heat_all = 1.0
                Mo.temp = .65 + .5 * math.exp(-max(0, tau - (t_moon - t_hit)) / 4); Mo.crack_gain = .8; Mo.glow = .7; Mo.front = -1; Mo.imp[:] = (1, 0, 0)
        age = np.clip(sim_s - L, 0, None)
        temp = (T0 * np.exp(-age / 16.0) + .3).astype(np.float32)
        bright = np.where(al_, 2.6, 0).astype(np.float32) * np.clip(age / .15, 0, 1)
        bright[(G == 3)] *= (1 - .85 * eio((Mo.r if Mo.on else 0) / .27))
        parts = np.ascontiguousarray(np.column_stack([pos, temp, bright]).astype(np.float32))
    _thlib.render(f.ctypes.data, W, H, ctypes.byref(S), al.ctypes.data, al.shape[1], al.shape[0], ck.ctypes.data, ck.shape[1], ck.shape[0], ss)
    if parts is not None:
        acc = np.zeros((H, W, 3), np.float32)
        _thlib.splat(acc.ctypes.data, W, H, ctypes.byref(S), parts.ctypes.data, len(parts), .011)
        f += acc
    # the flash: a white-hot burst at the contact point, an anamorphic streak
    if tau > -.05:
        q = _proj(C, TH_CDIR * 1.02)
        if q:
            fl = 2.4 * math.exp(-max(tau, 0) / .22) + .45 * math.exp(-max(tau, 0) / 1.2)
            yy, xx = np.ogrid[:H, :W]; r2 = ((xx - q[0]) ** 2 + (yy - q[1]) ** 2).astype(np.float32)
            g = (np.exp(-r2 / (2 * 38 ** 2)) + .3 * np.exp(-r2 / (2 * 170 ** 2))) * fl
            f += g[..., None] * np.array([1.0, .85, .6], np.float32)
    # bloom + streak, then a soft knee
    small = cv2.resize(f, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    br = np.clip(small - .6, 0, None)
    bl = cv2.GaussianBlur(br, (0, 0), 5) * .7 + cv2.GaussianBlur(br, (0, 0), 16) * .6
    st = cv2.blur(np.clip(small - 1.3, 0, None), (61, 1)) * np.array([1.0, .7, .45], np.float32) * .9
    f = f + cv2.resize(bl + st, (W, H), interpolation=cv2.INTER_LINEAR)
    f = np.nan_to_num(f, nan=0.0, posinf=1.0); kn = .75; f = np.where(f > kn, kn + (1 - kn) * (1 - np.exp(-(f - kn) / (1 - kn))), f)
    u8 = f2u(np.clip(f, 0, 1))

    def fn(c):
        if tau < 0:
            a = ramp(t, t_size - .2, t_size + .3) * (1 - ramp(t, t_hit - 1.6, t_hit - 1.1))
            q = _proj(C, theia_c(t)); qe = _proj(C, theia_c(t) + C['u'] * TH_RT)
            if q and qe:
                rp = abs(q[1] - qe[1]); lx = min(max(q[0], 260), W - 260); ly = min(q[1] + rp + 50, H - 170)
                txt(c, 'THEIA', lx, ly, 52, (1.0, .72, .5), a, font=BEBAS); txt(c, 'ABOUT THE SIZE OF MARS', lx, ly + 40, 28, W1, a)
            a = ramp(t, t_young - .2, t_young + .3) * (1 - ramp(t, t_hit - 1.6, t_hit - 1.1))
            q = _proj(C, np.array([0, 0, 1.3]))
            if q: txt(c, 'THE YOUNG EARTH', q[0], max(q[1] - 20, 150), 40, W1, a, font=BEBAS)
        if Mo.on:
            a = ramp(t, t_moon - .1, t_moon + .4)
            q = _proj(C, np.array(Mo.c[:])); qe = _proj(C, np.array(Mo.c[:]) + np.array(C['u']) * (Mo.r + .1))
            if q and a > 0:
                rr = abs(q[1] - qe[1]) + 10 if qe else 30
                ring(c, q[0], q[1], rr, a, lw=3); txt(c, 'OUR MOON', q[0], q[1] - rr - 22, 40, G1, a, font=BEBAS)
        if tau > 0:                                      # hours since the hit
            a = ramp(t, t_moon + 1.0, t_moon + 1.5)
            hrs = 4.0 * min(1.0, sim_s / max(_th_s(t_hours - t_hit), 1e-3))
            box_a = a
            if box_a > 0:
                c.set_source_rgba(0, 0, 0, .45 * box_a); c.rectangle(W - 430, 120, 360, 120); c.fill()
                c.set_source_rgba(*G1, .7 * box_a); c.set_line_width(2); c.rectangle(W - 430, 120, 360, 120); c.stroke()
                txt(c, 'TIME SINCE THE HIT', W - 250, 150, 22, W1, box_a)
                txt(c, f'{hrs:.1f} HOURS' if t < t_hours else 'A FEW HOURS', W - 250, 205, 52, G1, box_a, font=BEBAS)
    return draw(u8, fn)
