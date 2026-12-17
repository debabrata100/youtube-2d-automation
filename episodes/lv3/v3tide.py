# v3.3: the tides in 3D. exec'd into the plugins namespace after v3fabric.py.
# A ray-traced Earth (NASA Blue Marble, procedural clouds and city lights, atmosphere) wrapped in a translucent
# water shell that swells into two tidal bulges. Earth's spin drags the bulge ahead of the Moon; its pull tugs the
# Moon forward, into a wider orbit. Tide height and the Moon's distance are hugely exaggerated (labelled).
import ctypes, subprocess

_TIDE_SO = os.path.join(HERE, 'tide3d.so')
if not os.path.exists(_TIDE_SO) or os.path.getmtime(_TIDE_SO) < os.path.getmtime(os.path.join(HERE, 'tide3d.c')):
    subprocess.run(['gcc', '-O3', '-march=native', '-ffast-math', '-fopenmp', '-shared', '-fPIC',
                    os.path.join(HERE, 'tide3d.c'), '-o', _TIDE_SO, '-lm'], check=True)


class _TScene(ctypes.Structure):
    _fields_ = [('cam', ctypes.c_float * 3), ('fwd', ctypes.c_float * 3), ('right', ctypes.c_float * 3), ('up', ctypes.c_float * 3),
                ('fov', ctypes.c_float), ('sun', ctypes.c_float * 3), ('spin', ctypes.c_float), ('bulge', ctypes.c_float * 3),
                ('amp', ctypes.c_float), ('water_a', ctypes.c_float), ('moon', ctypes.c_float * 3), ('moon_r', ctypes.c_float),
                ('moon_rot', ctypes.c_float), ('cloud_rot', ctypes.c_float), ('time', ctypes.c_float), ('glow_tip', ctypes.c_float),
                ('lead_axis', ctypes.c_float * 3)]


_tlib = ctypes.CDLL(_TIDE_SO)
_tlib.render.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.POINTER(_TScene)] + \
    [ctypes.c_void_p, ctypes.c_int, ctypes.c_int] * 4 + [ctypes.c_int]


@functools.lru_cache(1)
def _tide_tex():
    p = ASSET('world.topo.bathy.200412.3x5400x2700.jpg')
    e = cv2.imread(p)[..., ::-1]
    e = np.ascontiguousarray(cv2.resize(e, (4096, 2048), interpolation=cv2.INTER_AREA))
    ef = e.astype(np.int16)
    land = ~((ef[..., 2] > ef[..., 0] + 18) & (ef[..., 2] >= ef[..., 1]))          # blue = ocean in Blue Marble bathy
    land = cv2.GaussianBlur(land.astype(np.float32), (0, 0), 1.2)
    def mk():
        z = lambda a: (a - a.mean()) / (a.std() + 1e-6)
        c1 = z(sphere_fbm(2048, 1024, 41, 7, 3)); c2 = z(sphere_fbm(2048, 1024, 43, 6, 16, .6))
        lat = np.abs(np.linspace(-1, 1, 1024))[:, None]
        band = .35 + .4 * np.exp(-((lat - .62) / .12) ** 2) + .25 * np.exp(-(lat / .1) ** 2)
        cl = np.clip((c1 * .5 + c2 * .25 + band - .78) * 1.6, 0, 1) ** 1.3 * .7
        ci = z(sphere_fbm(2048, 1024, 44, 6, 40, .7))
        return np.dstack([cl, np.clip((ci - 1.6) * 1.5, 0, 1)])
    a = _cached_tex('tide_tex_v3', mk)
    cl = np.ascontiguousarray((a[..., 0] * 255).astype(np.uint8))
    lights = cv2.resize(a[..., 1], (4096, 2048)) * land * (cv2.GaussianBlur(land, (0, 0), 6) > .9)
    lm = np.ascontiguousarray(np.dstack([np.clip(land * 255, 0, 255), np.clip(lights * 255, 0, 255)]).astype(np.uint8))
    m = M.texture()[0]
    m = np.ascontiguousarray((np.clip(cv2.resize(m, (2048, 1024), interpolation=cv2.INTER_AREA), 0, 1) * 255).astype(np.uint8))
    return e, cl, lm, m


def _look(cam, tgt, fov=38):
    f = np.array(tgt, float) - np.array(cam, float); f /= np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); u = np.cross(r, f)
    return dict(cam=np.array(cam, float), f=f, r=r, u=u, fov=math.radians(fov))


def _proj(C, p):
    """World point -> (x, y, depth, visible-not-behind-Earth)."""
    q = np.array(p, float) - C['cam']; z = q @ C['f']
    if z <= .05: return None
    th = math.tan(C['fov'] / 2); asp = W / H
    x = (q @ C['r']) / z / (th * asp); y = (q @ C['u']) / z / th
    d = q / np.linalg.norm(q); o = C['cam']; b = o @ d; c = o @ o - 1.0; h = b * b - c
    hid = False
    if h > 0:
        t0 = -b - math.sqrt(h)
        if 0 < t0 < np.linalg.norm(q) - 1e-3: hid = True
    return (W / 2 + x * W / 2, H / 2 - y * H / 2, z, not hid)


def _poly3d(c, C, pts, col, a, lw=3, dash=None, glow=False):
    """Stroke a 3D polyline, skipping parts hidden behind the Earth."""
    if a <= 0: return
    c.set_source_rgba(*col, a); c.set_line_width(lw); c.set_dash(dash or []); c.set_line_cap(cairo.LINE_CAP_ROUND)
    pen = False
    for p in pts:
        q = _proj(C, p)
        if q is None or not q[3]: pen = False; continue
        if pen: c.line_to(q[0], q[1])
        else: c.move_to(q[0], q[1]); pen = True
    c.stroke(); c.set_dash([])


def _tide_state(t, t_spin, t_tug, d):
    """Everything that moves, as a function of shot time."""
    # Earth spin: steady, then visibly fast while the narration says "Earth's spin"
    steps = np.linspace(0, t, 200) if t > 0 else np.zeros(1)
    rate = .28 + 1.35 * np.array([eio((s - t_spin + .4) / 1.2) for s in steps])
    spin = float(np.trapezoid(rate, steps)) if t > 0 else 0.0
    amp = .03 + .17 * eio((t - .2) / 2.4)                                   # the tide rises
    lag = math.radians(30) * eio((t - t_spin) / 1.6)                        # dragged ahead
    tug = eio((t - t_tug) / 3.0)
    D = 4.3 + .45 * tug                                                       # wider orbit (exaggerated)
    # v3.5 physics fix: the Moon orbits at a steady rate, and once it is lifted into the wider orbit it goes round a
    # little SLOWER (Kepler: angular speed ~ D^-1.5). v3.4 sped it up after the tug, which is backwards.
    Ds = 4.3 + .45 * np.array([eio((x - t_tug) / 3.0) for x in steps])
    phi = math.radians(-8) + (float(np.trapezoid(.06 * (4.3 / Ds) ** 1.5, steps)) if t > 0 else 0.0)
    moon = np.array([D * math.cos(phi), D * math.sin(phi), 0.0])
    bul = np.array([math.cos(phi + lag), math.sin(phi + lag), 0.0])
    return dict(spin=spin, amp=amp, lag=lag, tug=tug, D=D, phi=phi, moon=moon, bul=bul)


def _tide_cam(t, d):
    """Close and low over the bulge on the limb, rising to a three-quarter view of Earth, Moon and the orbit."""
    keys = [(0.0, -122, 4, 2.55, .42), (.32, -118, 12, 3.6, .45), (.62, -104, 34, 6.6, .45), (1.0, -96, 52, 9.0, .42)]
    u = min(max(t / d, 0), 1)
    for (u0, a0, e0, r0, k0), (u1, a1, e1, r1, k1) in zip(keys, keys[1:]):
        if u <= u1: s = eio((u - u0) / (u1 - u0)); break
    az, el, dist, k = lerp(a0, a1, s), lerp(e0, e1, s), lerp(r0, r1, s), lerp(k0, k1, s)
    az, el = math.radians(az), math.radians(el)
    tgt = np.array([4.3 * k, .2 + .6 * k, 0.0]) * min(1, .45 + u)
    cam = tgt * .25 + dist * np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
    return _look(cam, tgt, 36)


def tide3d(t, d, t_reason=3.0, t_spin=6.0, t_tug=9.0, ss=2):
    e, cl, lm, m = _tide_tex()
    st = _tide_state(t, t_spin, t_tug, d); C = _tide_cam(t, d)
    f = np.ascontiguousarray(_space() * .9, np.float32)
    sun = np.array([-.92, -.28, .28]); sun /= np.linalg.norm(sun)
    S = _TScene()
    S.cam[:] = C['cam']; S.fwd[:] = C['f']; S.right[:] = C['r']; S.up[:] = C['u']; S.fov = C['fov']
    S.sun[:] = sun; S.spin = st['spin']; S.bulge[:] = st['bul']; S.amp = st['amp']; S.water_a = ramp(t, 0, .6)
    S.moon[:] = st['moon']; S.moon_r = .32; S.moon_rot = st['phi']; S.cloud_rot = t * .02; S.time = t
    S.glow_tip = ramp(t, t_tug - .3, t_tug + .6); S.lead_axis[:] = st['bul']
    _tlib.render(f.ctypes.data, W, H, ctypes.byref(S), e.ctypes.data, e.shape[1], e.shape[0], cl.ctypes.data, cl.shape[1], cl.shape[0],
                 lm.ctypes.data, lm.shape[1], lm.shape[0], m.ctypes.data, m.shape[1], m.shape[0], ss)
    # bloom
    small = cv2.resize(f, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    br = np.clip(small - .55, 0, None); br = cv2.GaussianBlur(br, (0, 0), 9) * .9 + cv2.GaussianBlur(br, (0, 0), 3) * .5
    f = f + cv2.resize(br, (W, H), interpolation=cv2.INTER_LINEAR)
    u8 = f2u(np.clip(f, 0, 1))
    moon, bul, D, phi = st['moon'], st['bul'], st['D'], st['phi']
    a_tip = 1.0 + st['amp']

    def fn(c):
        # 1. the tide rises: both bulges labelled
        a1 = ramp(t, .9, 1.4) * (1 - ramp(t, t_spin - .6, t_spin - .1))
        for sgn in (1, -1):
            q = _proj(C, bul * (a_tip + .12) * sgn); qc = _proj(C, np.zeros(3))
            if q and qc and math.hypot(q[0] - qc[0], q[1] - qc[1]) > 40:
                ring(c, q[0], q[1], 16, a1, lw=3)
                txt(c, 'HIGH TIDE', q[0], q[1] - 34, 32, BLUE, a1, font=BEBAS)
        # 2. "the very reason the Moon is leaving": the Earth-Moon line
        a2 = ramp(t, t_reason, t_reason + .5)
        _poly3d(c, C, [moon * s for s in np.linspace(0, 1, 40)], W1, .35 * a2, 2, [6, 8])
        # 3. spin drags the bulge ahead
        a3 = ramp(t, t_spin - .3, t_spin + .3)
        for k in range(3):
            a0 = st['spin'] * .6 + k * 2.094
            _poly3d(c, C, [(1.28 * math.cos(a0 + s), 1.28 * math.sin(a0 + s), 0) for s in np.linspace(0, 1.3, 30)], W1, .75 * a3, 4)
            q0 = _proj(C, (1.28 * math.cos(a0 + 1.3), 1.28 * math.sin(a0 + 1.3), 0)); q1 = _proj(C, (1.28 * math.cos(a0 + 1.38), 1.28 * math.sin(a0 + 1.38), 0))
            if q0 and q1 and q0[3]: _arrow(c, q0[0], q0[1], q1[0], q1[1], W1, .75 * a3, 4, 16)
        q = _proj(C, (0, 0, 1.45))
        if q: txt(c, 'EARTH SPINS', q[0], q[1] - 20, 34, W1, a3 * (1 - ramp(t, t_tug, t_tug + .4)), font=BEBAS)
        a4 = ramp(t, t_spin + .6, t_spin + 1.1)
        _poly3d(c, C, [bul * s for s in np.linspace(1.0, 2.6, 20)], BLUE, .85 * a4, 3)
        tipq = _proj(C, bul * a_tip)
        q = _proj(C, bul * 2.8)
        if q: txt(c, 'THE BULGE RUNS AHEAD OF THE MOON', q[0] + 26, q[1] + 44, 32, BLUE, a4 * (1 - ramp(t, t_tug - .5, t_tug - .1)), align='l', font=BEBAS)   # v3.5: clear of the Moon
        # 4. the bulge tugs the Moon forward, into a wider orbit
        a5 = ramp(t, t_tug, t_tug + .5)
        if a5 > 0 and tipq:
            mq = _proj(C, moon)
            if mq:
                for k in range(26):                                   # a stream of pull flowing to the Moon
                    s = ((t * .55 + k / 26) % 1.0)
                    p = bul * a_tip * (1 - s) + moon * s + np.array([0, 0, .25 * math.sin(math.pi * s)])
                    pq = _proj(C, p)
                    if pq and pq[3]:
                        c.new_path(); c.set_source_rgba(*G1, a5 * .9 * math.sin(math.pi * s)); c.arc(pq[0], pq[1], 4.5, 0, 2 * math.pi); c.fill()
                tg = np.array([-math.sin(phi), math.cos(phi), 0]); fq = _proj(C, moon + tg * 1.1)
                if fq: _arrow(c, mq[0], mq[1], fq[0], fq[1], G1, a5, 6, 22)
                txt(c, 'ITS PULL TUGS THE MOON FORWARD', mq[0], mq[1] - 70, 34, G1, a5, font=BEBAS)
        a6 = ramp(t, t_tug + .8, t_tug + 1.3)
        ring_pts = lambda r, n=160, p=1.0: [(r * math.cos(phi - 2 * math.pi * p * s), r * math.sin(phi - 2 * math.pi * p * s), 0) for s in np.linspace(0, 1, n)]
        _poly3d(c, C, ring_pts(4.3), W1, .35 * a6, 2, [6, 10])
        _poly3d(c, C, ring_pts(D, p=eo((t - t_tug - .8) / 2.0)), G1, .9 * a6, 3)
        txt(c, 'INTO A WIDER ORBIT · +3.8 CM A YEAR', W / 2, 990, 42, G1, ramp(t, t_tug + 1.4, t_tug + 1.9), font=BEBAS)
    return draw(u8, fn)
