# v3.2: the spacetime sheet ("rubber sheet" picture of gravity) for LV3's orbit story. exec'd into the plugins namespace
# after v3new.py. On the sheet a closer orbit sits lower in Earth's funnel and a farther one higher up the slope,
# so "where the Moon goes" can be seen. Illustration, not to scale.

FAB_K, FAB_S = 1.5, .8
RE_W, RM_W = .62, .2                                   # Earth and Moon radii (world units)
FAB_LABEL = 'ILLUSTRATION · THE "RUBBER SHEET" PICTURE OF GRAVITY · NOT TO SCALE'


def fab_surf(x, y, ms, t=0.0, ripples=()):
    z = np.zeros_like(np.asarray(x, np.float64))
    for mx, my, m in ms: z = z - m * FAB_K / np.sqrt((x - mx) ** 2 + (y - my) ** 2 + FAB_S ** 2)
    for rx, ry, t0, amp in ripples:                     # a ripple running out from an impact
        a = t - t0
        if a <= 0: continue
        r = np.sqrt((x - rx) ** 2 + (y - ry) ** 2)
        z = z + amp * math.exp(-a * .9) * np.sin(3.2 * r - 9.0 * a) * np.exp(-.12 * r) * (r < 4.2 * a + .5)
    return z


class FCam:
    def __init__(self, az, el, D, tgt=(0.0, 0.0, -1.6), f=1350.0, cy=.6):
        tgt = np.array(tgt, float)
        self.C = tgt + D * np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
        fw = tgt - self.C; self.fw = fw / np.linalg.norm(fw)
        rt = np.cross(self.fw, [0, 0, 1.0]); self.rt = rt / np.linalg.norm(rt); self.up = np.cross(self.rt, self.fw)
        self.f, self.cy = f, cy

    def proj(self, X, Y, Z):
        dx, dy, dz = X - self.C[0], Y - self.C[1], Z - self.C[2]
        x = dx * self.rt[0] + dy * self.rt[1] + dz * self.rt[2]; y = dx * self.up[0] + dy * self.up[1] + dz * self.up[2]
        z = dx * self.fw[0] + dy * self.fw[1] + dz * self.fw[2]
        return W / 2 + self.f * x / z, H * self.cy - self.f * y / z, z


@functools.lru_cache(2)
def _fab_backdrop():
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    top = np.array((.13, .16, .23), np.float32); mid = np.array((.07, .09, .14), np.float32); low = np.array((.03, .04, .07), np.float32)
    g = np.where(yy < .35, top + (mid - top) * (yy / .35), mid + (low - mid) * ((yy - .35) / .65))
    g = np.broadcast_to(g, (H, W, 3)).copy() + _nebula() * .5
    rng = np.random.default_rng(3)
    for _ in range(700):
        x, y = rng.integers(0, W), rng.integers(0, int(H * .4)); g[y, x] += rng.uniform(.15, .6)
    return g


@functools.lru_cache(2)
def _fab_tex():
    ea, ee = magma_tex(11, 'earth'); ta, te = magma_tex(31, 'theia')
    small = lambda a: cv2.resize(a, (ea.shape[1], ea.shape[0]), interpolation=cv2.INTER_AREA)
    return dict(molten=(ea, ee), theia=(ta * .9 + .05, te), moon=small(M.texture()[0]), earth=small(earth_tex()))


def fab_ring(cam, ms, r, t=0.0, ripples=(), cx=0.0, cy=0.0, n=160, lift=.03):
    a = np.linspace(0, 2 * math.pi, n); X = cx + r * np.cos(a); Y = cy + r * np.sin(a)
    sx, sy, sz = cam.proj(X, Y, fab_surf(X, Y, ms, t, ripples) + lift)
    return list(zip(sx, sy))


def fab_pt(cam, ms, x, y, h=0.0, t=0.0, ripples=()):
    z = float(fab_surf(np.array([x]), np.array([y]), ms, t, ripples)[0]) + h
    return cam.proj(x, y, z)


PART_GAIN = [1.0]


def fab_render(t, cam, ms, bodies, parts=None, ripples=(), flashes=(), fn=None, part_gain=1.0):
    """bodies: dicts(kind, x, y, R, spin, emis, glow); parts: (X, Y, h, rgb); flashes: (x, y, k, r). Returns BGR uint8."""
    PART_GAIN[0] = part_gain
    img = _fab_backdrop()
    L, n, S = 11.0, 33, 170
    s = np.linspace(-L, L, S); lines = []
    for k in np.linspace(-L, L, n):
        for X, Y in ((np.full(S, k), s), (s, np.full(S, k))):
            lines.append(cam.proj(X, Y, fab_surf(X, Y, ms, t, ripples)))
    u8 = np.ascontiguousarray((np.clip(img[..., ::-1], 0, 1) * 255).astype(np.uint8))

    def gridfn(c):
        c.set_line_width(1.5)
        for sx, sy, sz in lines:
            a = np.clip(1 - (sz - 5.0) / 15.0, 0, 1) * .5
            for j in range(S - 1):
                if sz[j] <= .5 or a[j] <= .01: continue
                c.set_source_rgba(.62, .75, .95, a[j]); c.move_to(sx[j], sy[j]); c.line_to(sx[j + 1], sy[j + 1]); c.stroke()
    f = draw(u8, gridfn)[..., ::-1].astype(np.float32) / 255.0
    tex = _fab_tex(); placed = []
    for b in bodies:
        z = float(fab_surf(np.array([b['x']]), np.array([b['y']]), ms, t, ripples)[0]) + b['R'] * .85
        sx, sy, sz = cam.proj(b['x'], b['y'], z); placed.append((sz, b, sx, sy, cam.f * b['R'] / sz))
    if parts is not None and len(parts[0]):
        X, Y, Hh, col = parts
        sx, sy, sz = cam.proj(X, Y, fab_surf(X, Y, ms, t, ripples) + Hh + .05)
        keep = np.ones(len(sx), bool)
        for bz, b, bx, by, bR in placed:
            keep &= ~((sz > bz) & ((sx - bx) ** 2 + (sy - by) ** 2 < bR ** 2))
        buf = np.zeros((H // 2, W // 2, 3), np.float32); xi = (sx[keep] / 2).astype(int); yi = (sy[keep] / 2).astype(int)
        m = (xi >= 0) & (xi < W // 2) & (yi >= 0) & (yi < H // 2); cc = np.asarray(col, np.float32)
        for k in range(3):
            w = cc[keep][m, k] if cc.ndim == 2 else cc[k]
            np.add.at(buf[..., k], (yi[m], xi[m]), w * .9 * PART_GAIN[0])
        buf = cv2.GaussianBlur(buf, (0, 0), .8) + cv2.GaussianBlur(buf, (0, 0), 6) * .6
        f += cv2.resize(buf, (W, H))
    for sz, b, x, y, R in sorted(placed, key=lambda p: -p[0]):
        k = b['kind']; spin = b.get('spin', t * 10)
        if k in ('molten', 'theia'):
            al, em = tex[k]
            f = globe(f, al, x, y, R, lon0=spin, lat0=15, sun=(-.6, .45, .6), amb=.06, emis=em, emis_k=b.get('emis', .9), soft=.08)
            if b.get('glow'): f = TR.glow(f, x, y, R * .9, (1.0, .5, .2), b['glow'])
        elif k == 'earth':
            f = globe(f, tex['earth'], x, y, R, lon0=spin, lat0=15, sun=(-.6, .45, .6), amb=.05, atm=(.35, .55, 1.0), atm_k=.7, soft=.08)
        elif k == 'moon':
            cool = b.get('cool', 1.0); al = tex['moon'] if cool >= 1 else tex['molten'][0] * (1 - cool) + tex['moon'] * cool
            f = globe(f, al, x, y, R, lon0=spin, sun=(-.6, .45, .6), amb=.06, emis=tex['molten'][1] if cool < 1 else None,
                      emis_k=.8 * (1 - cool), soft=.1, atm=b.get('tint'), atm_k=.9 if b.get('tint') else 0)
        else:
            f = globe(f, rock_tex(5, (.42, .4, .38))[0], x, y, R, lon0=spin, sun=(-.6, .45, .6), amb=.05, lumpy=.15)
    for x, y, k, r in flashes: f = TR.glow(f, x, y, r, (1.0, .82, .55), k)
    br = np.clip(f - .8, 0, None); f += cv2.resize(cv2.GaussianBlur(cv2.resize(br, (W // 4, H // 4)), (0, 0), 8), (W, H)) * .8
    out = np.ascontiguousarray((np.clip(f, 0, 1) * 255).astype(np.uint8)[..., ::-1])
    return draw(out, fn) if fn else out


def _fab_cam(t, d, az0=-1.95, el=.64, D=8.4, dD=0.0, f=1350.0):
    return FCam(az0 + .03 * t, el, D + dD * eio(t / max(d, 1e-3)), tgt=(0.0, 0.0, -.9), f=f, cy=.55)


def _moon_xy(r, ang): return r * math.cos(ang), r * math.sin(ang)


def _omega(r): return 1.1 * (2.4 / r) ** 1.5           # Kepler: lower orbits go round faster


def _polyline(c, pts, col, a, lw=3, dash=None):
    if a <= 0 or len(pts) < 2: return
    c.set_source_rgba(*col, a); c.set_line_width(lw); c.set_dash(dash or []); c.move_to(*pts[0])
    for p in pts[1:]: c.line_to(*p)
    c.stroke(); c.set_dash([])


# ------------------------------------------------------------------ 1. the Moon in Earth's funnel: leaving / question / ending / forward
def fab_orbit(t, d, mode='leaving', r0=2.4):
    cam = _fab_cam(t, d, dD=.6)
    if mode == 'leaving' and d > 6:                         # v3.4: a long shot gets a real camera move (orbit, rise, pull back)
        u = eio(t / d); cam = FCam(-2.35 + .09 * t, lerp(.46, .74, u), lerp(7.0, 9.0, u), tgt=(0.0, 0.0, -.9), f=1350.0, cy=.55)
    if mode == 'forward':
        u = eio(min(t / (d * .85), 1)); r = 1.15 + (r0 - 1.15) * (1 - (1 - u) ** 2)
        ang = .4 - 6.0 * u ** .7; mR = RM_W * (1.25 - .25 * u)
    else:
        r = r0 + (.06 * t if mode in ('leaving', 'ending') else 0.0); ang = .4 - _omega(r) * t * .5; mR = RM_W
    mx, my = _moon_xy(r, ang)
    ms = [(0.0, 0.0, 1.0), (mx, my, .12)]
    earth = dict(kind='molten' if (mode == 'forward' and u < .55) else 'earth', x=0.0, y=0.0, R=RE_W, spin=t * (60 if mode == 'forward' else 12),
                 emis=.9 * (1 - (u if mode == 'forward' else 1)))
    moon = dict(kind='moon', x=mx, y=my, R=mR, spin=t * 8, cool=(u if mode == 'forward' else 1.0))

    def fn(c):
        if mode != 'forward': _polyline(c, fab_ring(cam, ms, r0), BLUE, .35, 2, [8, 10])
        _polyline(c, fab_ring(cam, ms, r), G1, .85, 3)
        if mode in ('leaving', 'ending'):
            gauge(c, 'THE MOON DRIFTS AWAY', '+3.8 CM', 'EVERY YEAR', ramp(t, .4, .8))
            fingernail(c, 1700, 610, .7, ramp(t, 1.4, 1.8))
            txt(c, 'ABOUT AS FAST AS', 1700, 515, 28, W1, ramp(t, 1.4, 1.8)); txt(c, 'YOUR FINGERNAILS GROW', 1700, 760, 34, G1, ramp(t, 1.6, 2.0), font=BEBAS)
            txt(c, 'A WIDER ORBIT SITS HIGHER ON THE SLOPE', 560, 1000, 30, W1, ramp(t, 2.4, 2.8) * .9)
            if mode == 'ending': pill(c, 'NO ROCK OUT THERE CAN BRING IT BACK', 960, 120, 34, G1, ramp(t, .6, 1.0))
        if mode == 'question':
            down = [fab_pt(cam, ms, mx * s, my * s, .08)[:2] for s in np.linspace(1.0, .55, 12)]
            up = [fab_pt(cam, ms, mx * s, my * s, .08)[:2] for s in np.linspace(1.0, 1.6, 12)]
            a1, a2 = ramp(t, .3, .7), ramp(t, 1.3, 1.7)
            _polyline(c, down, G1, a1, 7); _arrow(c, *down[-2], *down[-1], G1, a1, 7, 26)
            _polyline(c, up, BLUE, a2, 7); _arrow(c, *up[-2], *up[-1], BLUE, a2, 7, 26)
            txt(c, 'BACK TOWARD US?', down[5][0] - 40, down[5][1] + 70, 42, G1, a1, align='r', font=BEBAS)
            txt(c, 'OR AWAY FASTER?', up[-1][0] + 30, up[-1][1] + 14, 42, BLUE, a2, align='l', font=BEBAS)
            txt(c, 'ON THE SHEET: LOWER = CLOSER · HIGHER = FARTHER', 960, 110, 36, W1, ramp(t, 2.2, 2.6), font=BEBAS)
        if mode == 'forward':
            gauge(c, 'SINCE THE MOON WAS BORN', f'{4.5 * u:.1f} BILLION', 'YEARS OF CLIMBING AWAY', ramp(t, .2, .5))
            p = fab_pt(cam, ms, mx, my, .3)
            txt(c, 'BORN >10× CLOSER, DEEP IN THE FUNNEL', p[0], p[1] - 90, 32, G1, ramp(t, .1, .4) * (1 - ramp(t, 2.0, 2.5)), font=BEBAS)
    return fab_render(t, cam, ms, [earth, moon], fn=fn)


# ------------------------------------------------------------------ 2. the trick: head-on sinks it, from behind lifts it
def fab_trick(t, d, t1=2.5, t2=6.0, r0=2.4):
    cam = _fab_cam(t, d, D=8.2)
    def rr(tt):
        r = r0
        if tt > t1 + .6: r -= .55 * eo(min((tt - t1 - .6) / 1.2, 1))
        if tt > t2 + .6: r += 1.05 * eo(min((tt - t2 - .6) / 1.4, 1))
        return r
    r = rr(t)
    ang = .9 - _omega(r) * t * .45
    mx, my = _moon_xy(r, ang); ms = [(0.0, 0.0, 1.0), (mx, my, .12)]
    tx, ty = -math.sin(ang), math.cos(ang)                 # the Moon's direction of travel (clockwise motion = -tangent)
    bodies = [dict(kind='earth', x=0.0, y=0.0, R=RE_W, spin=t * 12), dict(kind='moon', x=mx, y=my, R=RM_W, spin=t * 8)]
    flashes = []
    for t0, sgn in ((t1, -1), (t2, 1)):                    # head-on rock comes from ahead; the second from behind
        h = t - t0
        if -0.6 < h < .6:
            if h < 0:
                u = eo((h + .6) / .6); dist = 2.2 * (1 - u)
                bodies.append(dict(kind='rock', x=mx - sgn * tx * dist, y=my - sgn * ty * dist, R=.07, spin=t * 90))
            else:
                p = fab_pt(cam, ms, mx, my, RM_W); flashes.append((p[0], p[1], 2.6 * math.exp(-h / .2), 18 + 40 * h))

    def fn(c):
        _polyline(c, fab_ring(cam, ms, r0), W1, .3, 2, [8, 10])
        if t > t1 + .6: _polyline(c, fab_ring(cam, ms, r0 - .55), G1, .85 * ramp(t, t1 + .8, t1 + 1.2), 3)
        if t > t2 + .6: _polyline(c, fab_ring(cam, ms, r0 + .5), BLUE, .85 * ramp(t, t2 + .8, t2 + 1.2), 3)
        txt(c, 'HEAD-ON: THE MOON SLOWS DOWN', 1440, 170, 40, G1, ramp(t, t1 + .9, t1 + 1.3), font=BEBAS)
        txt(c, 'AND SINKS CLOSER', 1440, 220, 40, G1, ramp(t, t1 + 1.1, t1 + 1.5), font=BEBAS)
        txt(c, 'FROM BEHIND: IT SPEEDS UP', 1440, 300, 40, BLUE, ramp(t, t2 + .9, t2 + 1.3), font=BEBAS)
        txt(c, 'AND CLIMBS AWAY', 1440, 350, 40, BLUE, ramp(t, t2 + 1.1, t2 + 1.5), font=BEBAS)
        txt(c, 'THE CHANGES ARE EXAGGERATED', 1440, 1000, 26, W1, ramp(t, t1 + 1.0, t1 + 1.4) * .8)
    return fab_render(t, cam, ms, bodies, flashes=flashes, fn=fn)


# ------------------------------------------------------------------ 3. rock 2's debris climbs out of the Moon's dip and rolls down to Earth
@functools.lru_cache(4)
def _debris_sim(d, hit=.4, mx=2.3, my=-.6, n=3500, seed=9):
    rng = np.random.default_rng(seed); dt = 1 / 30.0; nf = int(d * 30) + 2
    pos = np.tile([mx, my], (n, 1)).astype(np.float64); esc = rng.random(n) < .35
    toE = math.atan2(-my, -mx); ang = np.where(esc, toE + rng.normal(0, .6, n), rng.uniform(0, 2 * math.pi, n))
    sp = np.where(esc, rng.uniform(.5, 1.1, n), rng.uniform(.3, .9, n)); vel = np.stack([np.cos(ang), np.sin(ang)], 1) * sp[:, None]
    _ = 0                                  # these get out of the Moon's pull
    h = rng.uniform(0, .2, n); vh = rng.uniform(.4, 2.0, n)
    out = np.full((nf, n, 3), np.nan, np.float32); alive = np.ones(n, bool)
    for f in range(nf):
        tt = f * dt
        if tt < hit: continue
        dm = np.array([mx, my]) - pos; rm = np.linalg.norm(dm, axis=1) + 1e-6
        de = -pos; re = np.linalg.norm(de, axis=1) + 1e-6
        acc = de / re[:, None] * (2.2 / (re ** 2 + .3))[:, None] * esc[:, None]
        acc += dm / rm[:, None] * (3.0 / (rm ** 2 + .05))[:, None] * (~esc)[:, None]
        acc += -.6 * vel * (~esc)[:, None] - .35 * vel * esc[:, None]
        vel[alive] += acc[alive] * dt; pos[alive] += vel[alive] * dt
        vh[alive] -= 5 * dt; h[alive] = np.maximum(h[alive] + vh[alive] * dt, .03); vh[alive & (h <= .03)] *= -.3
        hitE = alive & esc & (re < RE_W * .95); hitM = alive & ~esc & (rm < RM_W * .9) & (tt > hit + .5)
        alive &= ~(hitE | hitM)
        out[f, alive, :2] = pos[alive]; out[f, alive, 2] = h[alive]
    return out, esc


def fab_debris(t, d, hit=.4):
    cam = _fab_cam(t, d, az0=-2.1, D=8.0, dD=.4); mx, my = 2.3, -.6
    ms = [(0.0, 0.0, 1.0), (mx, my, .12)]
    out, esc = _debris_sim(round(d, 2), hit, mx, my); f_ = min(int(t * 30), len(out) - 1); p = out[f_]; ok = ~np.isnan(p[:, 0])
    hot = max(0.0, 1 - (t - hit) / 3); col = np.where(esc[ok][:, None], [[1.0, .55 + .3 * (1 - hot), .3]], [[.75, .72, .7]])
    flashes = []
    if t > hit:
        q = fab_pt(cam, ms, mx, my, RM_W); flashes.append((q[0], q[1], 2.4 * math.exp(-(t - hit) / .25), 25))
    bodies = [dict(kind='earth', x=0.0, y=0.0, R=RE_W, spin=t * 12), dict(kind='moon', x=mx, y=my, R=RM_W, spin=t * 4)]
    if t < hit:
        u = eo(t / hit); bodies.append(dict(kind='rock', x=mx + 2.5 * (1 - u), y=my - 1.2 * (1 - u), R=.06, spin=t * 80))

    def fn(c):
        pe = fab_pt(cam, ms, 0, 0, RE_W * 2.2); pm = fab_pt(cam, ms, mx, my, RM_W * 2.5)
        txt(c, "OUT OF THE MOON'S DIP", pm[0], pm[1] - 40, 34, W1, ramp(t, hit + .8, hit + 1.2), font=BEBAS)
        txt(c, 'DOWN INTO EARTH\'S FUNNEL', pe[0], pe[1] - 50, 34, (1, .72, .4), ramp(t, hit + 2.6, hit + 3.0), font=BEBAS)
    return fab_render(t, cam, ms, bodies, parts=(p[ok, 0], p[ok, 1], p[ok, 2], col), flashes=flashes, fn=fn, part_gain=4.0)


# ------------------------------------------------------------------ 4. the answer: rock 5 head-on, today; then the drift undone
def fab_answer(t, d, hit=.9, mode='answer', r0=2.4, r1=1.8, labels=True):
    cam = _fab_cam(t, d, D=8.4, dD=-.6)
    if mode == 'answer':
        r = r0 - (r0 - r1) * eo(max(0.0, t - hit) / 1.4)
    else:                                                  # 'undone': the same drop, read as years of drift running backwards
        r = r0 - (r0 - r1) * eio(min(t / (d * .7), 1))
    ang = .7 - _omega(r) * t * .5; mx, my = _moon_xy(r, ang); ms = [(0.0, 0.0, 1.0), (mx, my, .12)]
    tx, ty = -math.sin(ang), math.cos(ang)
    bodies = [dict(kind='earth', x=0.0, y=0.0, R=RE_W, spin=t * 12), dict(kind='moon', x=mx, y=my, R=RM_W, spin=t * 8)]
    flashes, ripples = [], []
    if mode == 'answer':
        h = t - hit
        if h < 0:
            u = eo(min(t / hit, 1)); dist = 3.0 * (1 - u)
            bodies.append(dict(kind='rock', x=mx + tx * dist, y=my + ty * dist, R=.12, spin=t * 60))
        else:
            q = fab_pt(cam, ms, mx, my, RM_W); flashes.append((q[0], q[1], 3.0 * math.exp(-h / .25), 30 + 60 * min(h, .5)))
            ripples = [(mx, my, hit, .18)]

    def fn(c):
        _polyline(c, fab_ring(cam, ms, r0, t, ripples), BLUE, .35, 2, [8, 10])
        _polyline(c, fab_ring(cam, ms, r, t, ripples), G1, .85, 3)
        if mode == 'answer' and labels:
            gauge(c, 'ROCK 5, HEAD-ON, TODAY', 'THOUSANDS OF KM', 'CLOSER TO US', ramp(t, hit + 1.0, hit + 1.4))
            p = fab_pt(cam, ms, r0 * .72, -r0 * .7, .1)
            txt(c, 'THE OLD ORBIT', p[0], p[1] + 40, 26, BLUE, ramp(t, hit + 1.2, hit + 1.6) * .9)
        elif mode == 'undone':
            yrs = int(50e6 * eio(min(t / (d * .7), 1)))
            gauge(c, 'DRIFT UNDONE IN ONE MOMENT', f'{yrs:,} YRS', 'MORE THAN 50 MILLION YEARS', ramp(t, .2, .5))
            pill(c, 'DID YOU GUESS ROCK 5?', 960, 980, 40, G1, ramp(t, d - 2.4, d - 2.0))
    out = fab_render(t, cam, ms, bodies, ripples=ripples, flashes=flashes, fn=fn)
    return shake(out, t, hit, amp=12) if mode == 'answer' else out


# ------------------------------------------------------------------ 5. knocked free, or into us?
def fab_escape(t, d, t0=.6, r0=2.4):
    cam = _fab_cam(t, d, D=9.2, dD=.8)
    ang0 = .7 - _omega(r0) * t * .5; mx, my = _moon_xy(r0, ang0)
    ms = [(0.0, 0.0, 1.0)]; bodies = [dict(kind='earth', x=0.0, y=0.0, R=RE_W, spin=t * 12), dict(kind='moon', x=mx, y=my, R=RM_W, spin=t * 8)]
    h = max(0.0, t - t0); trails = {'free': [], 'into': []}
    def free_xy(hh):                                       # spirals out, over the rim, away
        r = r0 + 1.4 * hh ** 1.6; a = ang0 - .5 * hh; return _moon_xy(r, a)
    def into_xy(hh):                                       # loses its speed and spirals down to Earth
        r = max(RE_W + RM_W * .6, r0 * (1 - eo(min(hh / 3.2, 1))) + (RE_W + RM_W * .6) * eo(min(hh / 3.2, 1)))
        a = ang0 + 1.2 - 2.6 * hh; return _moon_xy(r, a)
    flashes = []
    if t > t0:
        fx, fy = free_xy(h); ix, iy = into_xy(h)
        if fx * fx + fy * fy < 12 ** 2: bodies.append(dict(kind='moon', x=fx, y=fy, R=RM_W, spin=t * 8, tint=(.4, .65, 1.0)))
        if h < 3.2: bodies.append(dict(kind='moon', x=ix, y=iy, R=RM_W, spin=t * 8, tint=(1.0, .45, .35)))
        else:
            q = fab_pt(cam, ms, 0, 0, RE_W); flashes.append((q[0], q[1], 2.5 * math.exp(-(h - 3.2) / .3), 40))
        for k in range(1, 40):
            hh = h - k * .06
            if hh <= 0: break
            trails['free'].append(free_xy(hh)); trails['into'].append(into_xy(hh) if hh < 3.2 else into_xy(3.2))

    def fn(c):
        _polyline(c, fab_ring(cam, ms, r0), W1, .35, 2, [8, 10])
        for key, col in (('free', BLUE), ('into', (1.0, .45, .35))):
            pts = [fab_pt(cam, ms, x, y, .1)[:2] for x, y in trails[key]]
            _polyline(c, pts, col, .8, 3)
        txt(c, 'KNOCKED FREE: OVER THE RIM', 1460, 180, 40, BLUE, ramp(t, t0 + .8, t0 + 1.2), font=BEBAS)
        txt(c, 'OR INTO US: DOWN THE FUNNEL', 1460, 240, 40, (1.0, .5, .4), ramp(t, t0 + 1.4, t0 + 1.8), font=BEBAS)
        txt(c, 'TWO WHAT-IFS · NEITHER CAN HAPPEN WITH ANY ROCK NEAR US', 960, 1000, 28, W1, ramp(t, t0 + 2.4, t0 + 2.8) * .85)
    return fab_render(t, cam, ms, bodies, flashes=flashes, fn=fn)


# ------------------------------------------------------------------ 6. Theia, and the Moon gathering from the debris
FT_HIT, FT_DUR = 4.0, 20.0


def _ft_theia(tau):
    u = min(tau / FT_HIT, 1.0); r = RE_W + .33 + (6.2 - RE_W - .33) * (1 - u) ** 1.6; a = 2.5 - 3.2 * u ** .85
    return np.array([r * math.cos(a), r * math.sin(a)])


def _ft_moon_r(tau): return 2.0 + .5 * eio((tau - 10.0) / 8.0)


@functools.lru_cache(1)
def _ft_sim():
    rng = np.random.default_rng(7); N = 5200; dt = 1 / 30.0; nf = int(FT_DUR * 30) + 1
    hit = _ft_theia(FT_HIT - 1e-3); nrm = hit / np.linalg.norm(hit); tan = np.array([-nrm[1], nrm[0]])
    ang = rng.normal(0, .75, N); sp = rng.uniform(1.4, 4.2, N)
    vel = (nrm[None] * np.cos(ang)[:, None] + tan[None] * np.sin(ang)[:, None]) * sp[:, None] - tan[None] * rng.uniform(.6, 1.6, N)[:, None]
    pos = nrm[None] * RE_W * 1.05 + rng.normal(0, .05, (N, 2)); h = rng.uniform(0, .3, N); vh = rng.uniform(.5, 2.5, N)
    alive = np.zeros(N, bool); born = rng.uniform(0, .25, N); GM = 3.6
    out = np.full((nf, N, 3), np.nan, np.float32); moon = np.zeros((nf, 3)); mass = 0.0; absorbed = np.zeros(nf, int); seed_a = None
    for f in range(nf):
        tau = f * dt
        if tau < FT_HIT: continue
        alive |= (tau - FT_HIT >= born) & ~np.isnan(pos[:, 0]) & (alive | (tau - FT_HIT < born + dt * 1.5))
        r = np.linalg.norm(pos, axis=1) + 1e-6; rh = pos / r[:, None]
        acc = -GM * rh / (r ** 2 + .35 ** 2)[:, None]
        vc = np.sqrt(GM * r ** 2 / (r ** 2 + .35 ** 2) / r); th = np.stack([rh[:, 1], -rh[:, 0]], 1)
        acc += (.9 if tau < 8.5 else 1.6) * (th * vc[:, None] - vel); acc += -1.2 * (r - 2.0)[:, None] * rh * (tau > 6.0)
        if tau >= 8.0:
            if seed_a is None: seed_a = math.atan2(*np.mean(pos[alive][:, ::-1], 0)) if alive.any() else 0.0
            mr = _ft_moon_r(tau); ma = seed_a - (tau - 8.0) * 1.5 * (2.0 / mr) ** 1.5; mp = np.array([mr * math.cos(ma), mr * math.sin(ma)])
            dv = mp[None] - pos; dd = np.linalg.norm(dv, axis=1) + 1e-6
            acc += dv / dd[:, None] * ((1.0 + 7.0 * eio((tau - 8.0) / 3.0)) / (dd ** 2 + .25))[:, None]
            cap = alive & (dd < .12 + RM_W * min(1, mass / (N * .5)) ** (1 / 3) + .1 * eio((tau - 8.5) / 2.5))
            absorbed[f] = cap.sum(); mass += cap.sum(); alive &= ~cap; pos[cap] = np.nan; moon[f] = [mp[0], mp[1], mass]
        act = alive & ~np.isnan(pos[:, 0])
        vel[act] += acc[act] * dt; pos[act] += vel[act] * dt
        vh[act] -= 6.0 * dt; h[act] = np.maximum(h[act] + vh[act] * dt, .05); vh[act & (h <= .05)] *= -.25
        gone = act & ((np.linalg.norm(pos, axis=1) < RE_W * .95) | (np.linalg.norm(pos, axis=1) > 9)); alive &= ~gone; pos[gone] = np.nan
        out[f, alive, :2] = pos[alive]; out[f, alive, 2] = h[alive]
    return out, moon, absorbed


def fab_theia(t, d, hit_at=2.0, hours_at=None):
    tau = t - hit_at + FT_HIT
    parts, moon, absorbed = _ft_sim(); fi = int(min(max(tau, 0), FT_DUR) * 30)
    cam = FCam(-1.95 + .03 * tau, .68, 7.6 + 2.0 * eio((tau - 8.0) / 8.0), tgt=(0.0, 0.0, -1.0), f=1350.0, cy=.56)
    ms = [(0.0, 0.0, 1.0 + .5 * ramp(tau, FT_HIT, FT_HIT + 1.0))]
    ER = RE_W * (1 + .12 * ramp(tau, FT_HIT, FT_HIT + 1))
    glowk = 1.2 * math.exp(-max(0, tau - FT_HIT) / 1.6) if tau > FT_HIT else 0
    bodies = [dict(kind='molten', x=0.0, y=0.0, R=ER, spin=tau * 25, emis=.9 + glowk, glow=.12 + .5 * glowk)]
    if tau < FT_HIT:
        tp = _ft_theia(tau); ms.append((tp[0], tp[1], .55)); bodies.append(dict(kind='theia', x=tp[0], y=tp[1], R=.33, spin=tau * 30, emis=.5))
    if tau >= 8.0 and moon[fi, 2] > 0:
        mR = max(.06, RM_W * min(1.0, moon[fi, 2] / (parts.shape[1] * .5)) ** (1 / 3)); ms.append((moon[fi, 0], moon[fi, 1], .12))
        bodies.append(dict(kind='moon', x=moon[fi, 0], y=moon[fi, 1], R=mR, spin=tau * 10, cool=ramp(tau, 9.0, 14.0)))
    ripples = [(*(_ft_theia(FT_HIT - 1e-3) * .6), FT_HIT, .35)] if tau > FT_HIT else []
    flashes = []
    if tau >= FT_HIT:
        hp = _ft_theia(FT_HIT - 1e-3) * .75; q = fab_pt(cam, ms, hp[0], hp[1], .4, tau, ripples)
        flashes.append((q[0], q[1], 2.2 * math.exp(-(tau - FT_HIT) / .3), 30 + 90 * min(tau - FT_HIT, .8)))
    p = parts[fi]; ok = ~np.isnan(p[:, 0]); hot = max(0.0, 1 - (tau - FT_HIT) / 6.0)
    col = np.array((1.0, .55 + .3 * (1 - hot), .25 + .55 * (1 - hot)), np.float32)

    def fn(c):
        lab = [(.3, FT_HIT - .3, 'THEIA', 1), (.3, FT_HIT - .3, 'YOUNG EARTH', 0), (9.2, FT_DUR, 'THE MOON', 2)]
        for a0, a1, s, k in lab:
            al = ramp(tau, a0, a0 + .4) * (1 - ramp(tau, a1 - .4, a1))
            if al <= 0 or k >= len(bodies): continue
            b = bodies[k] if k < 2 else bodies[-1]
            if k == 2 and b['kind'] != 'moon': continue
            q = fab_pt(cam, ms, b['x'], b['y'], b['R'] * 2.2, tau, ripples); txt(c, s, q[0], q[1] - 20, 36, W1, al, font=BEBAS)
        txt(c, 'A RING OF MOLTEN ROCK', 960, 150, 48, G1, ramp(tau, 5.4, 5.8) * (1 - ramp(tau, 8.6, 9.0)), font=BEBAS)
        if hours_at is not None:
            txt(c, 'MAYBE WITHIN HOURS', 960, 150, 48, G1, ramp(t, hours_at, hours_at + .4), font=BEBAS)
    out = fab_render(tau, cam, ms, bodies, parts=(p[ok, 0], p[ok, 1], p[ok, 2], col), ripples=ripples, flashes=flashes, fn=fn)
    return shake(out, tau, FT_HIT, amp=20)
