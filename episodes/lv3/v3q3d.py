# v3.4 (17 Dec): 3D scenes on the tide3d ray tracer (real Earth + Moon). exec'd after v3theia.py.
# q3d: "So could an asteroid knock it back toward us? Or push it away even faster?"
#   A rock streaks past the camera toward the Moon and freezes a moment before contact; the camera pulls back to
#   reveal Earth while a red path spirals in ("back toward us?"), then rises as a blue path spirals out ("away, faster?").


def _sys_render(C, t, moon, sun=None, spin=None, ss=2, bg=None):
    """Ray-trace Earth (Blue Marble, clouds, atmosphere) and the Moon with the tide3d engine (no tide water)."""
    e, cl, lm, m = _tide_tex()
    f = np.ascontiguousarray(bg if bg is not None else _space() * .9, np.float32)
    sun = np.array(sun if sun is not None else (-.92, -.28, .28)); sun = sun / np.linalg.norm(sun)
    S = _TScene()
    S.cam[:] = C['cam']; S.fwd[:] = C['f']; S.right[:] = C['r']; S.up[:] = C['u']; S.fov = C['fov']
    S.sun[:] = sun; S.spin = t * .25 if spin is None else spin; S.bulge[:] = (1, 0, 0); S.amp = 0; S.water_a = 0
    phi = math.atan2(moon[1], moon[0])
    S.moon[:] = moon; S.moon_r = .32; S.moon_rot = phi; S.cloud_rot = t * .02; S.time = t; S.glow_tip = 0; S.lead_axis[:] = (1, 0, 0)
    _tlib.render(f.ctypes.data, W, H, ctypes.byref(S), e.ctypes.data, e.shape[1], e.shape[0], cl.ctypes.data, cl.shape[1], cl.shape[0],
                 lm.ctypes.data, lm.shape[1], lm.shape[0], m.ctypes.data, m.shape[1], m.shape[0], ss)
    return f


def _bloom(f, thr=.6, k=.8):
    small = cv2.resize(f, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    br = np.clip(small - thr, 0, None); br = cv2.GaussianBlur(br, (0, 0), 6) * k + cv2.GaussianBlur(br, (0, 0), 2) * .4
    return f + cv2.resize(br, (W, H), interpolation=cv2.INTER_LINEAR)


def _keys_interp(keys, t):
    for (u0, p0, g0), (u1, p1, g1) in zip(keys, keys[1:]):
        if t <= u1: s = eio((t - u0) / max(u1 - u0, 1e-6)); return p0 + (p1 - p0) * s, g0 + (g1 - g0) * s
    return keys[-1][1], keys[-1][2]


def _spiral(phi0, r0, r1, sweep, n=120):
    """Points of an orbit that changes size while it goes round (counter-clockwise)."""
    return [((r0 + (r1 - r0) * eio(s)) * math.cos(phi0 + sweep * s), (r0 + (r1 - r0) * eio(s)) * math.sin(phi0 + sweep * s), 0.0)
            for s in np.linspace(0, 1, n)]


def q3d(t, d, t_toward=2.0, t_push=4.0, ss=2):
    D = 4.3; phi = math.radians(25)
    moon = np.array([D * math.cos(phi), D * math.sin(phi), 0.0])
    # the rock: from behind the camera to just short of the Moon's limb, then (almost) frozen
    hit_pt = moon + np.array([-.42, -.22, .05])
    start = moon + np.array([-1.55, -2.0, .38])
    ur = eo(min(t / 1.7, 1.0)) * .985 + .015 * min(max((t - 1.7) / (d - 1.7), 0), 1)
    rock = start + (hit_pt - start) * ur
    keys = [(0.0, moon + np.array([-1.9, -2.6, .65]), moon + np.array([-.15, .15, 0])),
            (1.6, moon + np.array([-1.6, -1.9, .55]), moon + np.array([-.25, 0, 0])),
            (t_toward + .2, np.array([1.2, -6.4, 2.2]), moon * .55),
            (t_push + .3, np.array([.9, -3.6, 8.6]), np.array([.6, 1.6, 0])),
            (d, np.array([.5, -3.2, 9.4]), np.array([.4, 1.7, 0]))]
    cam, tgt = _keys_interp(keys, t)
    C = _look(cam, tgt, 40)
    f = _sys_render(C, t, moon, ss=ss)
    # the rock (sprite on the ray-traced frame), sized by perspective
    q = _proj(C, rock); qe = _proj(C, rock + C['u'] * .07)
    if q and qe:
        rr = max(3, abs(q[1] - qe[1]))
        f = globe(f, rock_tex(7, (.42, .4, .38))[0], q[0], q[1], rr, lon0=t * 90, sun=(-.6, .5, .6), amb=.03, lumpy=.18)
    f = _bloom(f)
    u8 = f2u(np.clip(f, 0, 1))

    def fn(c):
        # trail of the rock
        for k in range(1, 14):
            ta, tb = max(0, t - k * .05), max(0, t - (k - 1) * .05)
            ua = eo(min(ta / 1.7, 1.0)) * .985; ub = eo(min(tb / 1.7, 1.0)) * .985
            pa, pb = _proj(C, start + (hit_pt - start) * ua), _proj(C, start + (hit_pt - start) * ub)
            if pa and pb:
                c.set_source_rgba(1, .85, .6, .5 * (1 - k / 14)); c.set_line_width(max(2, 14 * (1 - k / 16)))
                c.set_line_cap(cairo.LINE_CAP_ROUND); c.move_to(pa[0], pa[1]); c.line_to(pb[0], pb[1]); c.stroke()
        # the current orbit
        a0 = ramp(t, t_toward - .6, t_toward)
        _poly3d(c, C, [(D * math.cos(s), D * math.sin(s), 0) for s in np.linspace(0, 2 * math.pi, 240)], W1, .35 * a0, 2, [6, 9])
        # back toward us (red) / away, faster (blue): futures drawn as they are spoken
        for (r1, col, lab, t0) in [(2.3, (1.0, .35, .3), 'BACK TOWARD US?', t_toward), (6.0, BLUE, 'OR AWAY, EVEN FASTER?', t_push)]:
            a = ramp(t, t0, t0 + .3); grow = eo((t - t0) / 1.4)
            if a <= 0: continue
            pts = _spiral(phi, D, r1, math.radians(95))[: max(2, int(120 * grow))]
            _poly3d(c, C, pts, col, .25 * a, 14)
            _poly3d(c, C, pts, col, .95 * a, 4)
            end = pts[-1]; qq = _proj(C, end); qm = _proj(C, np.array(end) + C['u'] * .32)
            if qq and qq[3]:
                rr = abs(qq[1] - qm[1]) if qm else 20
                c.new_path(); c.set_source_rgba(*col, .35 * a); c.arc(qq[0], qq[1], rr, 0, 2 * math.pi); c.fill()
                c.set_source_rgba(*col, .9 * a); c.set_line_width(2.5); c.arc(qq[0], qq[1], rr, 0, 2 * math.pi); c.stroke()
                txt(c, lab, qq[0], qq[1] - rr - 26, 40, col, a, font=BEBAS)
        a = ramp(t, .9, 1.3) * (1 - ramp(t, t_toward - .3, t_toward))
        if q: txt(c, 'AN ASTEROID', q[0] - 60, q[1] + 90, 34, W1, a, font=BEBAS)
    return draw(u8, fn)


# ---------------------------------------------------------------- 2024 YR4 next to a real 20-storey building
@functools.lru_cache(1)
def _towers_bg():
    """The Pexels photo (Zain Ali, 14894521), left tower cropped off, on the right; its sky, a blurred tree line and
    the lawn extended to the left (like the photo's own out-of-focus background); 16:9, float RGB."""
    im = cv2.imread(os.path.join(ROOT, 'assets/photos/towers-park-people_pexels-14894521.jpg'))[..., ::-1].astype(np.float32) / 255
    im = im[:, int(.205 * im.shape[1]):]                 # crop the left tower away
    Hs = 1050; Ws = int(round(im.shape[1] * Hs / im.shape[0]))
    ph = cv2.resize(im, (Ws, Hs), interpolation=cv2.INTER_AREA)
    y0 = 20; x0 = W - Ws + 10
    out = np.zeros((H, W, 3), np.float32)
    sky = ph[:, -12:-3].mean(1); cut = int(.52 * Hs); sky[cut:] = sky[cut]       # clear sky only (a building sits lower)
    sky = cv2.GaussianBlur(sky[None], (0, 0), 8)[0]
    for y in range(H): out[y, :] = sky[min(Hs - 1, max(0, y - y0))]
    # an out-of-focus canopy and lawn in the photo's own colours (no stretched pixels)
    tree_c = np.median(ph[int(.72 * Hs):int(.85 * Hs), int(.1 * Ws):int(.6 * Ws)].reshape(-1, 3), 0)
    lawn_c = np.median(ph[int(.95 * Hs):, int(.05 * Ws):int(.5 * Ws)].reshape(-1, 3), 0)
    n = TR.fbm(2048, 31, 6, base=5)[:H, :W]; n = (n - n.mean()) / (n.std() + 1e-6)
    xs = np.arange(W)[None, :]; ys = np.arange(H)[:, None]
    top = y0 + .66 * Hs + 40 * np.sin(xs / 97.0) + 30 * np.sin(xs / 41.0 + 1) + 25 * n[200:201, :]
    canopy = np.clip((ys - top) / 26.0, 0, 1)
    lawn_y = y0 + .925 * Hs
    lawn = np.clip((ys - lawn_y) / 14.0, 0, 1)
    tex = (1 + .18 * n[..., None]) * tree_c
    out = out * (1 - canopy[..., None]) + tex * canopy[..., None]
    out = out * (1 - lawn[..., None]) + (lawn_c * (1 + .08 * n[..., None])) * lawn[..., None]
    out = cv2.GaussianBlur(out, (0, 0), 7)
    alpha = np.clip(np.arange(Ws)[None, :] / 70.0, 0, 1)[..., None]
    ys0, ys1 = max(0, y0), min(H, y0 + Hs)
    segp = ph[ys0 - y0:ys1 - y0]; xs1 = min(W, x0 + Ws)
    out[ys0:ys1, x0:xs1] = out[ys0:ys1, x0:xs1] * (1 - alpha[:, :xs1 - x0]) + segp[:, :xs1 - x0] * alpha[:, :xs1 - x0]
    roof = y0 + .092 * Hs; ground = y0 + .93 * Hs
    return out, roof, ground, x0, Ws


@functools.lru_cache(1)
def _yr4_tex():
    """Rock albedo with real crater detail: the LRO Moon map, darkened and mixed with boulder noise."""
    m = M.texture()[0]; m = cv2.resize(m, (2048, 1024), interpolation=cv2.INTER_AREA)
    r = rock_tex(21, (.5, .47, .43))[0]; r = cv2.resize(r, (2048, 1024))
    g = m.mean(2); hp = g - cv2.GaussianBlur(g, (0, 0), 18)          # crater detail only, no dark seas
    out = r * (1 + 2.4 * hp[..., None])
    return np.ascontiguousarray(out.astype(np.float32))


def yr4_vs_tower(t, d, t_in=0.0):
    """2024 YR4 (about 60 m) settles on the lawn beside a real ~20-storey tower, drawn to the same scale."""
    bg, roof, ground, x0, Ws = _towers_bg()
    f = bg.copy()
    tt = t - t_in
    h_px = ground - roof                                  # ~65 m tower
    R = .5 * h_px * 60 / 65
    cx = 520; land = ground - R
    u = eo(min(max(tt, 0) / 1.1, 1.0))
    cy = lerp(-R - 60, land, u)
    landed = tt > 1.1
    if landed:                                            # a soft contact shadow and dust once it settles
        sh = np.zeros((H, W), np.float32); cv2.ellipse(sh, (int(cx), int(ground)), (int(R * .9), int(R * .12)), 0, 0, 360, 1.0, -1)
        sh = cv2.GaussianBlur(sh, (0, 0), 18) * .55 * ramp(tt, 1.1, 1.5)
        f = f * (1 - sh[..., None])
    f = globe(f, _yr4_tex(), cx, cy, R, lon0=40 + tt * 8, lat0=8, sun=(-.6, .3, .74), amb=.12, lumpy=.17, soft=.06)
    f = f * 1.0  # warm key light comes from the texture tint
    # haze: the same air as the photo
    skyc = bg[int(min(H - 1, max(0, cy))), 30]
    m = np.zeros((H, W), np.float32); cv2.circle(m, (int(cx), int(cy)), int(R * 1.05), 1.0, -1); m = cv2.GaussianBlur(m, (0, 0), 3)
    f = f * (1 - .12 * m[..., None]) + skyc * .12 * m[..., None]
    if landed:
        k = tt - 1.1
        if k < 2.5:
            rng = np.random.default_rng(4)
            for i in range(240):
                a = rng.uniform(math.pi * 1.02, math.pi * 1.98); sp = rng.uniform(40, 260)
                px = cx + math.cos(a) * (R * .8 + sp * k); py = ground - abs(math.sin(a)) * sp * k * .35
                f = TR.glow(f, px, py, 10 + 20 * k, (.75, .7, .6), .05 * max(0, 1 - k / 2.5)) if i % 12 == 0 else f
    u8 = f2u(np.clip(f, 0, 1))

    def fn(c):
        a = ramp(tt, 1.3, 1.8)
        # same height: a dashed line from the rock's top to the roof; one ruler between them
        top = land - R
        c.set_source_rgba(*G1, .85 * a); c.set_line_width(2.5); c.set_dash([10, 9])
        c.move_to(cx, top); c.line_to(x0 + Ws * .6, top); c.stroke(); c.set_dash([])
        xr = cx + R + 60
        c.set_line_width(3); c.move_to(xr, top); c.line_to(xr, ground); c.stroke()
        for yy in (top, ground): c.move_to(xr - 14, yy); c.line_to(xr + 14, yy); c.stroke()
        txt(c, '60 M', xr + 22, (top + ground) / 2, 46, G1, a, align='l', font=BEBAS)
        txt(c, 'SAME HEIGHT', (cx + x0) / 2 + 60, top - 26, 30, G1, a * .9, font=BEBAS)
        c.set_source_rgba(0, 0, 0, .45 * a); c.rectangle(0, H - 150, W, 150); c.fill()
        txt(c, '2024 YR4 · ABOUT 60 M', cx, H - 100, 44, G1, a, font=BEBAS)
        txt(c, 'A REAL 20-STOREY BUILDING', x0 + Ws / 2 - 40, H - 100, 40, W1, a, font=BEBAS)
        a2 = ramp(tt, 2.2, 2.7)
        txt(c, 'PEOPLE, FOR SCALE', x0 + Ws * .45, H - 165, 26, W1, a2 * .9, font=BEBAS)
    out = draw(u8, fn)
    return kenburns(out, t, d, 1.0, 1.06, W * .45, H * .55)


# ---------------------------------------------------------------- powers-of-ten: how far did the rock move the Moon?
@functools.lru_cache(1)
def _tile_noise(n=512, seed=3):
    """Periodic 1/f noise (wraps seamlessly), normalised to mean 0 / std 1."""
    rng = np.random.default_rng(seed); kx = np.fft.fftfreq(n)[:, None]; ky = np.fft.fftfreq(n)[None, :]
    k = np.sqrt(kx ** 2 + ky ** 2); k[0, 0] = 1
    spec = (rng.standard_normal((n, n)) + 1j * rng.standard_normal((n, n))) / k ** 1.1
    spec[0, 0] = 0; a = np.real(np.fft.ifft2(spec)).astype(np.float32)
    return (a - a.mean()) / a.std()


def _zoom_surface(R, Lx, cy=H / 2, shift=0.0):
    """Moon surface at any magnification: a limb (parabolic for huge R) with an endlessly self-similar texture.
    R: Moon radius in px; Lx: screen x of the limb on the centre row; shift: extra px the surface has moved right."""
    N = _tile_noise(); frac = math.log2(max(R, 1.0)); acc = np.zeros((H, W), np.float32); wsum = 0.0
    for j in range(int(frac) - 9, int(frac) + 2):
        size = 2 ** (frac - j) * 6.0                       # screen size of this layer's tile
        if not (24 <= size <= 6000): continue
        w = math.sin(math.pi * (math.log2(size / 24) / math.log2(6000 / 24))) ** 2
        sc = size / N.shape[0]; ox, oy = (j * 137.3) % N.shape[0], (j * 71.9) % N.shape[0]
        M_ = np.float32([[sc, 0, Lx + shift - ox * sc], [0, sc, cy - oy * sc]])
        acc += w * cv2.warpAffine(N, M_, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP); wsum += w
    acc /= max(wsum, 1e-6)
    xs = np.arange(W, dtype=np.float64)[None, :] - (Lx + shift); ys = np.arange(H, dtype=np.float64)[:, None] - cy
    dist = xs + ys ** 2 / (2 * R)                           # signed distance to the limb (parabola), px
    alpha = np.clip(.5 - dist, 0, 1).astype(np.float32)
    # sunlit relief: light from the upper left, slopes from the texture
    gx = cv2.Sobel(acc, cv2.CV_32F, 1, 0, ksize=5) / 48; gy = cv2.Sobel(acc, cv2.CV_32F, 0, 1, ksize=5) / 48
    shade = np.clip(.78 - 1.6 * (gx * .7 + gy * .55), .12, 1.6)
    g = np.clip(.48 + .07 * acc, .1, 1.0) * shade
    rim = np.exp(-np.clip(-dist, 0, None) / 6.0).astype(np.float32) * .35     # bright sunlit edge
    surf = np.dstack([g * 1.0 + rim, g * .97 + rim, g * .92 + rim * .9])
    return surf, alpha


def _nice_scale(mpp):
    """A 1-2-5 scale bar between ~140 and ~340 px: (length px, label)."""
    for e in range(-15, 8):
        for m in (1, 2, 5):
            v = m * 10.0 ** e; L = v / mpp
            if 140 <= L <= 340:
                for unit, k in (('KM', 1e3), ('M', 1), ('CM', 1e-2), ('MM', 1e-3), ('µM', 1e-6), ('NM', 1e-9), ('PM', 1e-12)):
                    if v >= k * .999: q = v / k; return L, (f'{q:g} {unit}')
                return L, f'{v:g} M'
    return 200, ''


NUDGE = dict(atom=dict(shift_m=2e-11, gap_px=110, title='BY HOW MUCH?', obj='ONE ATOM', say='THE WHOLE MOON MOVED THIS FAR', after='SO, NOT MUCH'),
             hair=dict(shift_m=1e-4, gap_px=240, title='BY HOW MUCH?', obj='A HUMAN HAIR', say='ROCK 2 MOVES THE MOON THIS FAR', after='THE MOON DRIFTS THIS FAR EVERY DAY, ANYWAY'),
             person=dict(shift_m=3.0, gap_px=330, title='AND THE MOON ITSELF?', obj='A PERSON', say='ROCK 3 WOULD SHIFT IT A FEW METRES', after='ITS NATURAL DRIFT IN ONE HUMAN LIFETIME'),
             pitch=dict(shift_m=105.0, gap_px=470, title='AND ITS ORBIT?', obj='A FOOTBALL PITCH', say="TYCHO'S ROCK MOVED IT THIS FAR", after='SINCE THEN: THOUSANDS OF KM'))


def zoom_nudge(t, d, mode='hair', t_by=1.0, t_obj=3.0, t_after=6.0, t_since=None):
    P_ = NUDGE[mode]; D = 4.3; phi = math.radians(25); moon = np.array([D * math.cos(phi), D * math.sin(phi), 0.0])
    t_dive = max(.05, t_by - .25); t_end = max(t_dive + 1.2, t_obj - .1)
    Lx = globals().get('ZN_LX', 1180.0); R0 = 470.0          # ZN_LX: limb position (vertical Shorts set it)
    Rf = 1.737e6 / (P_['shift_m'] / P_['gap_px'])          # final Moon radius in px so the shift is gap_px wide
    # ---------- phase A: the real Earth-Moon system, a rock hits, the camera pushes toward the Moon
    if t < t_dive:
        u = t / max(t_dive, 1e-3)
        cam = lerp(np.array([1.5, -3.4, 2.0]), moon + np.array([-.9, -1.15, .35]), eio(u)); tgt = lerp(moon * .7, moon, eio(u))
        C = _look(cam, tgt, 40); f = _sys_render(C, t, moon, ss=1)
        q = _proj(C, moon + np.array([-.25, -.15, .1]))
        if q: f = TR.glow(f, q[0], q[1], 30, (1.0, .85, .6), 2.0 * math.exp(-max(0, t - .35) / .3) * (t > .35))
        f = _bloom(f); u8 = f2u(np.clip(f, 0, 1))
        def fnA(c):
            txt(c, P_['title'], W / 2, 120, 50, W1, ramp(t, .2, .6), font=BEBAS)
        return draw(u8, fnA)
    # ---------- phase B/C/D: dive into the Moon's edge, see the shift, (Tycho) fly back out
    s = min(1.0, (t - t_dive) / (t_end - t_dive))
    z = math.log(Rf / R0) * (eio(s) * .85 + s * .15)
    back = 0.0
    if t_since is not None and t > t_since:                # Tycho: fly back out
        back = eio((t - t_since) / 1.5); z = z * (1 - back)
    R = R0 * math.exp(z)
    e_ = eo(min(1, s / .12)) if back == 0 else 1.0
    limb = (1 - e_) * (W / 2 + R) + e_ * Lx                # no cancellation at huge R
    cxm = limb - R
    shown = ramp(t, t_obj - .1, t_obj + .5) * (1 - back)
    shift_px = P_['gap_px'] * shown if back == 0 else 0
    f = u2f(stars(7)) * .55
    if R < 6e4:                                            # the real Moon map while it still has detail
        img = M.render(W, H, cxm, H / 2, R, lon0=-62, lat0=-5, sun=M.sun_phase(40, 25), gain=.95, bg=f2u(f), tex=moon_no_basin())
        f_moon = u2f(img); k = ramp(R, 1.5e4, 6e4)
        if k > 0:
            surf, al = _zoom_surface(R, limb)
            f_moon = f_moon * (1 - k * al[..., None]) + surf * k * al[..., None]
        f = f_moon
    else:
        surf, al = _zoom_surface(R, limb, shift=shift_px)
        if mode == 'atom':                                 # the last steps down: the surface becomes atoms
            ka = ramp(z, math.log(Rf / R0) - 2.5, math.log(Rf / R0) - .4)
            if ka > 0:
                ar = P_['gap_px'] * 5.1                      # one atom (~0.1 nm) is ~5x the shift (0.02 nm)
                yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
                gx = (xx - (limb + shift_px)) / ar + .5; gy = (yy - H / 2) / ar
                dx = gx - np.round(gx); dy = gy - np.round(gy)
                r2 = (dx ** 2 + dy ** 2) * 4.2; ball = np.clip(1 - r2, 0, 1)
                nz = np.sqrt(ball); lit = np.clip(nz * .6 - dx * 1.2 - dy * .9, 0, 1.4) * (ball > 0)
                glow = np.exp(-r2 * 1.5) * .25
                lat = np.dstack([.5 * lit + glow * .6, .58 * lit + glow * .8, .8 * lit + glow])
                surf = surf * (1 - ka) + lat * ka
        f = f * (1 - al[..., None]) + surf * al[..., None]
        if shown > 0:                                       # where the edge was: a ghost
            ga = np.clip(.5 - np.abs(np.arange(W)[None, :] - limb) / 1.5, 0, 1).astype(np.float32)
            f = f + ga[..., None] * np.array([1, .9, .6], np.float32) * .0
    # Tycho: back out to orbit, the Moon drifting away for 108 million years
    if back > .6:
        kb = ramp(back, .6, 1.0); u = ramp(t, t_since + 1.0, d - .3)
        Dn = D + .9 * eio(u)
        mm = np.array([Dn * math.cos(phi + .4 * u), Dn * math.sin(phi + .4 * u), 0])
        C = _look(np.array([.8, -4.2, 6.8]), np.array([.9, 1.4, 0]), 40)
        f3 = _bloom(_sys_render(C, t, mm, ss=1))
        f = f * (1 - kb) + f3 * kb
    u8 = f2u(np.clip(f, 0, 1))
    mpp = 1.737e6 / R

    def fn(c):
        a_t = ramp(t, t_dive - .2, t_dive + .2) * (1 - ramp(t, t_obj - .5, t_obj))
        txt(c, P_['title'], W / 2, 120, 50, W1, max(a_t, 0), font=BEBAS)
        if back < .5:
            L, lab = _nice_scale(mpp); a = 1 - shown * .3
            c.set_source_rgba(1, 1, 1, .9 * a); c.set_line_width(4); c.move_to(120, H - 170); c.line_to(120 + L, H - 170); c.stroke()
            for xx in (120, 120 + L): c.move_to(xx, H - 182); c.line_to(xx, H - 158); c.stroke()
            txt(c, lab, 120 + L / 2, H - 205, 40, W1, a, font=BEBAS)
            zx = 1.737e6 / (R0 * 1.737e6 / 470) if False else R / R0
            txt(c, f'ZOOM × {_bigword(zx)}', 120, H - 120, 30, G1, a * ramp(t, t_dive + .3, t_dive + .6), align='l', font=BEBAS)
        if shown > 0 and back < .3:
            gx0, gx1 = limb, limb + shift_px
            c.set_source_rgba(*W1, .85 * shown); c.set_line_width(3); c.set_dash([10, 8]); c.move_to(gx0, 140); c.line_to(gx0, H - 140); c.stroke(); c.set_dash([])
            txt(c, 'BEFORE', gx0 - 14, 160, 28, W1, shown, align='r', font=BEBAS)
            txt(c, 'AFTER', gx1 + 14, 160, 28, G1, shown, align='l', font=BEBAS)
            yb = 250
            c.set_source_rgba(*G1, shown); c.set_line_width(4); c.move_to(gx0, yb); c.line_to(gx1, yb); c.stroke()
            for xx in (gx0, gx1): c.move_to(xx, yb - 14); c.line_to(xx, yb + 14); c.stroke()
            txt(c, P_['say'], (gx0 + gx1) / 2, yb - 40, 34, G1, shown, font=BEBAS)
            _nudge_object(c, mode, gx0, gx1, shown)
            a2 = ramp(t, t_after - .1, t_after + .4)
            if a2 > 0:
                c.set_source_rgba(0, 0, 0, .55 * a2); c.rectangle(0, H - 120, W, 90); c.fill()
                txt(c, P_['after'], W / 2, H - 75, 44, BLUE if mode != 'atom' else G1, a2, font=BEBAS)
        if back > .6:
            kb = ramp(back, .6, 1.0); u = ramp(t, t_since + 1.0, d - .3)
            yrs = int(108e6 * eio(u)); km = 4100 * eio(u)
            c.set_source_rgba(0, 0, 0, .45 * kb); c.rectangle(W - 560, 120, 480, 150); c.fill()
            txt(c, f'{yrs:,} YEARS', W - 320, 170, 46, W1, kb, font=BEBAS)
            txt(c, f'THE MOON DRIFTS ~{km:,.0f} KM FARTHER', W - 320, 230, 30, G1, kb, font=BEBAS)
    return draw(u8, fn)


def _bigword(x):
    if x < 1e3: return f'{x:,.0f}'
    for v, w in ((1e15, 'QUADRILLION'), (1e12, 'TRILLION'), (1e9, 'BILLION'), (1e6, 'MILLION'), (1e3, 'THOUSAND')):
        if x >= v: return f'{x / v:,.0f} {w}' if x / v < 1000 else f'{x / v:,.0f} {w}'
    return f'{x:,.0f}'


def _nudge_object(c, mode, x0, x1, a):
    """The comparison object, drawn at the same scale as the gap."""
    gap = x1 - x0; cxo = (x0 + x1) / 2
    if mode == 'atom':                                     # circle one real atom of the lattice, at the edge
        ar = NUDGE['atom']['gap_px'] * 5.1; ax = x1 - ar * .5; ay = H / 2
        c.new_path(); c.set_source_rgba(*BLUE, a); c.set_line_width(4); c.arc(ax, ay, ar * .52, 0, 2 * math.pi); c.stroke()
        txt(c, 'ONE ATOM', ax, ay + ar * .52 + 40, 40, BLUE, a, font=BEBAS)
    elif mode == 'hair':                                   # a hair strand exactly as wide as the shift
        g = cairo.LinearGradient(x0, 0, x1, 0)
        for st, col in ((0, (.18, .12, .08)), (.35, (.55, .4, .28)), (.6, (.4, .28, .18)), (1, (.15, .1, .06))): g.add_color_stop_rgba(st, *col, a)
        c.set_source(g); c.rectangle(x0, 300, gap, H - 470); c.fill()
        txt(c, 'A HUMAN HAIR', cxo, H - 140, 36, W1, a, font=BEBAS)
    elif mode == 'person':                                 # a standing person, to the same scale (1.7 m)
        px_per_m = gap / 3.0; hgt = 1.7 * px_per_m; bx = x1 + 140; gy = H - 220
        c.set_source_rgba(1, 1, 1, .9 * a)
        c.arc(bx, gy - hgt + hgt * .07, hgt * .07, 0, 2 * math.pi); c.fill()
        c.rectangle(bx - hgt * .09, gy - hgt * .86, hgt * .18, hgt * .45); c.fill()
        c.rectangle(bx - hgt * .085, gy - hgt * .42, hgt * .07, hgt * .42); c.fill(); c.rectangle(bx + hgt * .015, gy - hgt * .42, hgt * .07, hgt * .42); c.fill()
        txt(c, 'A PERSON · 1.7 M', bx, gy + 34, 30, W1, a, font=BEBAS)
        c.set_source_rgba(*G1, .9 * a); c.set_line_width(3); c.move_to(x0, gy + 4); c.line_to(x1, gy + 4); c.stroke()
        txt(c, '≈ 3 M', cxo, gy + 34, 34, G1, a, font=BEBAS)
    elif mode == 'pitch':                                  # a football pitch, 105 m, in the gap (top view)
        L = gap; Wd = L * 68 / 105; y0 = H / 2 - Wd / 2 + 60
        c.set_source_rgba(.16, .5, .2, .95 * a); c.rectangle(x0, y0, L, Wd); c.fill()
        c.set_source_rgba(1, 1, 1, .9 * a); c.set_line_width(2.5); c.rectangle(x0 + 4, y0 + 4, L - 8, Wd - 8); c.stroke()
        c.move_to(cxo, y0 + 4); c.line_to(cxo, y0 + Wd - 4); c.stroke(); c.arc(cxo, y0 + Wd / 2, Wd * .135, 0, 2 * math.pi); c.stroke()
        for xx, sg in ((x0 + 4, 1), (x0 + L - 4, -1)): c.rectangle(min(xx, xx + sg * L * .157), y0 + Wd / 2 - Wd * .3, L * .157, Wd * .6); c.stroke()
        txt(c, 'A FOOTBALL PITCH · 105 M', cxo, y0 + Wd + 40, 34, W1, a, font=BEBAS)
