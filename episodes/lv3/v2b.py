# Long video 3 v2, rocks 2-6 (16 Dec 2026). Executed in plugins.py's namespace after v2.py.
import json as _json

DEG = math.pi / 180


# ------------------------------------------------------------------ shared: Earth views, LOLA heights, Moon without Tycho
def body_grid(cx, cy, R, lon0, lat0, roll=0.0):
    """Per-pixel body coordinates of a sphere on screen: (x0, y0, x1, y1), inside mask, lon, lat (radians), edge alpha."""
    x0, x1 = int(max(0, cx - R - 2)), int(min(W, cx + R + 3)); y0, y1 = int(max(0, cy - R - 2)), int(min(H, cy + R + 3))
    xs = (np.arange(x0, x1) + .5 - cx) / R; ys = -(np.arange(y0, y1) + .5 - cy) / R
    X, Y = np.meshgrid(xs, ys); rr = X * X + Y * Y; Z = np.sqrt(np.clip(1 - rr, 0, 1))
    Rm = M.rot(lon0, lat0, roll)
    bx = Rm[0, 0] * X + Rm[0, 1] * Y + Rm[0, 2] * Z; by = Rm[1, 0] * X + Rm[1, 1] * Y + Rm[1, 2] * Z; bz = Rm[2, 0] * X + Rm[2, 1] * Y + Rm[2, 2] * Z
    lon = np.arctan2(bx, bz); lat = np.arcsin(np.clip(by, -1, 1))
    edge = np.clip((1 - np.sqrt(rr)) * R / 1.2, 0, 1) * (rr < 1)
    return (x0, y0, x1, y1), rr < 1, lon, lat, edge, (X, Y, Z)


def unitv(lon, lat): return np.stack([np.cos(lat) * np.sin(lon), np.sin(lat), np.cos(lat) * np.cos(lon)], -1)


SUBSOLAR_2032 = (-50.53, -23.43); SUBLUNAR_2032 = (-163.96, 5.17)      # 22 Dec 2032, 15:19 UTC (our ephemeris)


def earth_lit(img, cx, cy, R, lon0, lat0, sub=SUBSOLAR_2032, night=.12, atm=True, extra=None):
    """Blue Marble Earth lit by the real Sun position `sub` (lon, lat); returns float img and the grid."""
    box, ins, lon, lat, edge, _ = body_grid(cx, cy, R, lon0, lat0)
    x0, y0, x1, y1 = box; tex = earth_tex(); Th, Tw = tex.shape[:2]
    mx = ((np.degrees(lon) + 180) / 360 * Tw - .5).astype(np.float32); my = ((90 - np.degrees(lat)) / 180 * Th - .5).astype(np.float32)
    col = cv2.remap(tex, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    s = unitv(sub[0] * DEG, sub[1] * DEG); n = unitv(lon, lat); ndl = n @ s
    day = np.clip((ndl + .06) / .14, 0, 1)
    out = col * (night + (1 - night) * day * (.35 + .65 * np.clip(ndl, 0, 1)))[..., None]
    if extra is not None: out = extra(out, lon, lat, ndl)
    reg = img[y0:y1, x0:x1]; e = edge[..., None]
    img[y0:y1, x0:x1] = reg * (1 - e) + out * e
    if atm:
        X = (np.arange(x0, x1) + .5 - cx) / R; Y = (np.arange(y0, y1) + .5 - cy) / R
        r = np.sqrt(X[None, :] ** 2 + Y[:, None] ** 2); band = np.exp(-((r - 1.0) / 0.03) ** 2) * (r < 1.06)
        img[y0:y1, x0:x1] += (band * .55)[..., None] * np.array((.35, .6, 1.0), np.float32)
    return img


@functools.lru_cache(1)
def lola():
    d = cv2.imread(ASSET('ldem_16_uint.tif'), cv2.IMREAD_UNCHANGED).astype(np.float32) * 0.5 - 10000.0
    return d                                                  # metres, 16 px/degree, lon -180..180


def lola_profile(lon0, lat0, half_km, n=500, along='ew'):
    d = lola(); Hh, Ww = d.shape; R = 1737.4; ks = np.linspace(-half_km, half_km, n)
    if along == 'ew': lon = lon0 + np.degrees(ks / (R * math.cos(lat0 * DEG))); lat = np.full(n, lat0)
    else: lon = np.full(n, lon0); lat = lat0 + np.degrees(ks / R)
    y = np.clip(((90 - lat) / 180 * Hh).astype(int), 0, Hh - 1); x = (((lon + 180) % 360) / 360 * Ww).astype(int) % Ww
    return ks, d[y, x]


@functools.lru_cache(1)
def lola_colour_tex():
    """False-colour LOLA topography (low = deep blue/purple, high = red/white) as an equirect RGB texture."""
    d = lola(); d = cv2.resize(d, (4096, 2048), interpolation=cv2.INTER_AREA)
    u = np.clip((d + 8000) / 15000, 0, 1)
    stops = [(0, (.18, .05, .35)), (.18, (.1, .2, .75)), (.38, (.15, .6, .85)), (.52, (.25, .72, .35)), (.66, (.9, .85, .3)),
             (.82, (.85, .35, .15)), (1, (.98, .95, .95))]
    out = np.zeros(d.shape + (3,), np.float32)
    for (a, ca), (b, cb) in zip(stops[:-1], stops[1:]):
        m = (u >= a) & (u <= b); k = ((u - a) / (b - a))[m][:, None]
        out[m] = np.array(ca) * (1 - k) + np.array(cb) * k
    hs = cv2.Sobel(d, cv2.CV_32F, 1, 0, ksize=3) * -0.0009 + cv2.Sobel(d, cv2.CV_32F, 0, 1, ksize=3) * -0.0009
    return np.ascontiguousarray(np.clip(out * (1 + np.clip(hs, -.5, .5))[..., None], 0, 1), np.float32)


@functools.lru_cache(1)
def moon_no_tycho():
    """NASA's colour map with Tycho's crater and nearest rays softened away (for 'before Tycho' skies)."""
    tex = M.texture()[0].copy(); Th, Tw = tex.shape[:2]
    lon = (np.arange(Tw) + .5) / Tw * 360 - 180; lat = 90 - (np.arange(Th) + .5) / Th * 180
    L, B = np.meshgrid(lon * DEG, lat * DEG)
    c = unitv(TYCHO[0] * DEG, TYCHO[1] * DEG); ang = np.arccos(np.clip(unitv(L, B) @ c, -1, 1)) / DEG
    blur = cv2.GaussianBlur(tex, (0, 0), 22)
    lum = tex.mean(2, keepdims=True); blum = blur.mean(2, keepdims=True)
    rays = np.clip(lum - blum, 0, None) * (ang < 50)[..., None] * np.exp(-ang / 30)[..., None]
    out = tex - rays * 1.6
    k = np.clip(1 - (ang - 3) / 4, 0, 1)[..., None]
    out = out * (1 - k) + blur * k
    return np.ascontiguousarray(np.clip(out, 0, 1), np.float32)


@functools.lru_cache(1)
def moon_rays_boost():
    tex = M.texture()[0]; blur = cv2.GaussianBlur(tex, (0, 0), 22)
    Th, Tw = tex.shape[:2]; lon = (np.arange(Tw) + .5) / Tw * 360 - 180; lat = 90 - (np.arange(Th) + .5) / Th * 180
    L, B = np.meshgrid(lon * DEG, lat * DEG); c = unitv(TYCHO[0] * DEG, TYCHO[1] * DEG)
    ang = np.arccos(np.clip(unitv(L, B) @ c, -1, 1)) / DEG
    rays = np.clip(tex.mean(2, keepdims=True) - blur.mean(2, keepdims=True), 0, None) * (ang < 52)[..., None]
    return np.ascontiguousarray(np.clip(tex + rays * np.array((2.2, 2.0, 1.6), np.float32), 0, 1), np.float32)


def small_circle(c, lon, lat, ang_deg, cx, cy, R, lon0, lat0, a=1.0, col=G1, lw=3, dash=None, prog=1.0):
    """Draw a circle of angular radius ang_deg around (lon, lat) on the sphere (visible half only)."""
    cen = unitv(lon * DEG, lat * DEG); e1 = np.cross(cen, [0, 1, 0]);
    if np.linalg.norm(e1) < 1e-6: e1 = np.array([1, 0, 0])
    e1 /= np.linalg.norm(e1); e2 = np.cross(cen, e1)
    Rm = M.rot(lon0, lat0).T; pen = False; c.new_path(); c.set_source_rgba(*col, a); c.set_line_width(lw)
    if dash: c.set_dash(dash)
    for k in range(int(361 * prog)):
        th = k * DEG; v = cen * math.cos(ang_deg * DEG) + (e1 * math.cos(th) + e2 * math.sin(th)) * math.sin(ang_deg * DEG)
        w = Rm @ v; x, y = cx + w[0] * R, cy - w[1] * R
        if w[2] > 0:
            (c.line_to if pen else c.move_to)(x, y); pen = True
        else: pen = False
    c.stroke(); c.set_dash([])


# ------------------------------------------------------------------ rock 2: 60 m, what if
R2_SCENE = dict(name='r2', S_near=1500, S_far=15000, seed=12)


def impact_r2(t, d, thit=0.7, scalebar=None, toff=0.0):
    """Rock 2 (60 m) hits in daylight: a 1 km crater. Slow motion."""
    t, d = t + toff, d + toff
    img = impact3d(t, d, thit=thit, Rf=500.0, scene=R2_SCENE, sun=(255, 18), sun_k=1.15, earth_k=.05, flash_k=10.0, flash_d0=600,
                   rock_r=30.0, speed=1300.0, tag='ROCK 2 · 60 M', melt=.8, start=(-900, 500, 1400),
                   cam0=((0, -2300, 820), 0, -18, 66), cam1=((0, -2050, 720), 0, -17, 64))
    if scalebar is not None:
        a = ramp(t, scalebar, scalebar + .4)
        u = eio(t / max(d, 1e-3)); pos = [lerp(a_, b_, u) for a_, b_ in zip((0, -2300, 820), (0, -2050, 720))]
        cam = TR.Cam(pos, 0, lerp(-18, -17, u), lerp(66, 64, u))
        xs, ys, _ = cam.project(np.array([[-500, 0, 0], [500, 0, 0]]))
        def fn(c):
            y = float(max(ys)) + 70
            c.new_path(); c.set_source_rgba(1, 1, 1, .9 * a); c.set_line_width(3)
            c.move_to(xs[0], y); c.line_to(xs[1], y); c.stroke()
            for x in xs: c.move_to(x, y - 14); c.line_to(x, y + 14); c.stroke()
            txt(c, 'A CRATER 1 KM WIDE', (xs[0] + xs[1]) / 2, y + 52, 44, W1, a, font=BEBAS)
        img = draw(img, fn)
    return img


def moonquake(t, d, t0=0.3):
    """The whole Moon rings: ripples spread from the site over our globe, and a seismograph trace."""
    cx, cy, R = 700, 560, 360; site = (20.0, -15.0)
    sh = 6 * math.exp(-max(0, t - t0) * 1.3) * (t > t0)
    img = M.render(W, H, cx + sh * math.sin(t * 61), cy + sh * math.cos(t * 47), R, 0, 0, M.sun_phase(20, 5), gain=1.15, bg=stars())
    def fn(c):
        for k in range(4):
            age = t - t0 - k * .45
            if age <= 0: continue
            ang = min(179, age * 55); a = max(0, 1 - age / 3.2)
            small_circle(c, site[0], site[1], ang, cx, cy, R, 0, 0, a=.8 * a, col=(.55, 1, .6), lw=3)
        x0, y0, w_ = 1220, 560, 560; c.set_source_rgba(0, 0, 0, .55); c.new_path(); c.rectangle(x0 - 20, y0 - 150, w_ + 40, 300); c.fill()
        c.set_source_rgba(.55, 1, .6, .95); c.set_line_width(2); c.new_path(); c.move_to(x0, y0)
        for i in range(int(w_ * min(1, t / d * 1.1))):
            tt = i / w_ * 6; amp = 115 * math.exp(-max(0, tt - .6) * .8) * (tt > .6) + 3
            c.line_to(x0 + i, y0 + amp * math.sin(tt * 37 + math.sin(tt * 5)))
        c.stroke()
        txt(c, 'THE WHOLE MOON SHAKES', x0 + w_ / 2, y0 - 176, 34, (.55, 1, .6), 1, font=BEBAS)
        txt(c, 'MOONQUAKE · ABOUT MAGNITUDE 5', x0 + w_ / 2, y0 + 190, 24, W1, ramp(t, .6, 1.0))
    return draw(img, fn)


def earth_moon_stream(t, d, mode='stream', fifth=False):
    """Moon rock leaving the Moon (right) and reaching the Earth (left) within days; or 1 in 5 pieces hitting Earth."""
    img = sky_f(5, .5)
    ex, ey, ER = 520, 600, 300; mx, my, MR = 1580, 330, 85
    img = earth_lit(img, ex, ey, ER, 120, 15, sub=(150, -10))
    img = f2u(img); img = M.render(W, H, mx, my, MR, 0, 0, M.sun_phase(60, 10), bg=img, gain=1.3, earthshine=.1)
    f = u2f(img); rng = np.random.default_rng(3); N = 1400
    seed_t = rng.uniform(0, 4, N); off = rng.normal(0, 1, (N, 2)); spd = rng.uniform(.18, .32, N)
    hitE = (np.arange(N) % 5 == 0) if fifth else np.ones(N, bool)
    buf = np.zeros((H // 2, W // 2, 3), np.float32)
    for i in range(N):
        age = t - seed_t[i] * .5
        if age < 0: continue
        u = age * spd[i]
        if u > 1.0:
            continue
        if hitE[i]:
            px, py = lerp(mx - MR * .7, ex + ER * .55, u) + off[i, 0] * 40 * math.sin(u * math.pi), lerp(my + MR * .3, ey - ER * .45, u) + off[i, 1] * 30 * math.sin(u * math.pi)
            col = (1.0, .45, .3) if fifth else (.75, .85, 1.0)
        else:
            px, py = mx + (off[i, 0] * 420 + 200) * u, my + off[i, 1] * 300 * u
            col = (.6, .65, .75)
        xi, yi = int(px / 2), int(py / 2)
        if 0 <= xi < W // 2 and 0 <= yi < H // 2: buf[yi, xi] += col
    buf = (cv2.GaussianBlur(buf, (0, 0), .7) * 1.4 + cv2.GaussianBlur(buf, (0, 0), 3) * .5) * (2.2 if fifth else 1.0)
    f = f + cv2.resize(buf, (W, H))
    days = min(4, int(t / max(d, 1) * 5) + 1)
    u8 = f2u(f)
    def fn(c):
        txt(c, 'EARTH', ex, ey - ER - 30, 34, I1, .95, font=BEBAS); txt(c, 'MOON', mx, my + MR + 48, 28, W1, .9, font=BEBAS)
        if not fifth:
            txt(c, f'DAY {days}', 1580, 700, 80, G1, ramp(t, .4, .8), font=BEBAS)
            txt(c, 'MOON ROCK REACHING EARTH', 1580, 744, 24, W1, ramp(t, .4, .8))
        else:
            txt(c, 'FOR THOUSANDS OF YEARS', 1580, 700, 44, G1, ramp(t, .8, 1.2), font=BEBAS)
            txt(c, 'RED: THE PIECES THAT HIT EARTH', 1580, 744, 24, W1, ramp(t, 1.0, 1.4))
    return draw(u8, fn)


def satellites(t, d):
    """Satellites over the Earth peppered by Moon dust; a phone map losing its place."""
    img = sky_f(5, .5); ex, ey, ER = 620, 1150, 820
    img = earth_lit(img, ex, ey, ER, 110, 30, sub=(60, -20))
    rng = np.random.default_rng(5)
    u8 = f2u(img)
    sats = [(260 + k * 180 + 30 * math.sin(k), 260 + 70 * ((k * 7) % 3) + 40 * math.sin(k * 2.1)) for k in range(8)]
    def fn(c):
        for k, (x, y) in enumerate(sats):
            x += t * 22 * (1 if k % 2 else -1)
            c.save(); c.translate(x, y); c.rotate(.3 * math.sin(k))
            c.new_path(); c.set_source_rgba(.85, .82, .7, 1); c.rectangle(-9, -7, 18, 14); c.fill()
            c.set_source_rgba(.2, .35, .7, 1); c.rectangle(-46, -5, 32, 10); c.fill(); c.rectangle(14, -5, 32, 10); c.fill()
            c.restore()
        a = ramp(t, .5, 1.0)
        txt(c, 'WEATHER · TV · NAVIGATION SATELLITES', W / 2, 140, 34, W1, a, font=BEBAS)
    u8 = draw(u8, fn); f = u2f(u8)
    for k, (x, y) in enumerate(sats):                         # dust hits: sparks
        x += t * 22 * (1 if k % 2 else -1)
        for j in range(3):
            tt = (t * 2.5 + rng.uniform()) % 1
            if tt < .25: f = TR.glow(f, x + rng.normal(0, 22), y + rng.normal(0, 12), 2.2, (1.0, .85, .6), 1.4 * (1 - tt / .25))
    n = int(1500 * min(1, t / 2.5)); pts = rng.uniform(0, 1, (n, 2)) * [W, H * .7]
    for x, y in pts:                                          # the dust itself, streaking
        f[int(y), int(x)] += np.array((.35, .38, .45), np.float32)
    return f2u(f)


def phone_map(t, d, glitch=1.2):
    img = satellites(t + 4, d + 4)
    def fn(c):
        x0, y0, pw, ph = 1260, 150, 420, 800
        c.new_path(); c.set_source_rgba(.04, .04, .06, 1); c.rectangle(x0 - 16, y0 - 16, pw + 32, ph + 32); c.fill()
        c.set_source_rgba(.85, .85, .9, 1); c.set_line_width(4); c.rectangle(x0 - 16, y0 - 16, pw + 32, ph + 32); c.stroke()
        c.set_source_rgba(.80, .84, .78, 1); c.rectangle(x0, y0, pw, ph); c.fill()
        c.set_source_rgba(.62, .78, .58, 1); c.rectangle(x0 + 230, y0 + 520, 150, 160); c.fill(); c.rectangle(x0 + 30, y0 + 200, 120, 110); c.fill()
        c.set_source_rgba(1, 1, 1, 1); c.set_line_width(14)
        for k in range(5): c.move_to(x0, y0 + 90 + k * 150); c.line_to(x0 + pw, y0 + 40 + k * 170); c.stroke()
        c.set_line_width(10)
        for k in range(3): c.move_to(x0 + 60 + k * 140, y0); c.line_to(x0 + 30 + k * 150, y0 + ph); c.stroke()
        c.set_source_rgba(.25, .55, 1, .9); c.set_line_width(7); c.move_to(x0 + 80, y0 + ph - 60); c.line_to(x0 + 200, y0 + 420); c.line_to(x0 + 320, y0 + 160); c.stroke()
        jit = (60 * math.sin(t * 19), 40 * math.cos(t * 13)) if t > glitch else (0, 0)
        c.set_source_rgba(.25, .55, 1, .25); c.arc(x0 + 200 + jit[0], y0 + 420 + jit[1], 60 + (40 if t > glitch else 0), 0, 2 * math.pi); c.fill()
        c.set_source_rgba(.2, .5, 1, 1); c.arc(x0 + 200 + jit[0], y0 + 420 + jit[1], 16, 0, 2 * math.pi); c.fill()
        c.set_source_rgba(1, 1, 1, 1); c.set_line_width(3); c.arc(x0 + 200 + jit[0], y0 + 420 + jit[1], 16, 0, 2 * math.pi); c.stroke()
        if t > glitch:
            c.set_source_rgba(.85, .2, .15, .92); c.rectangle(x0 + 20, y0 + 20, pw - 40, 70); c.fill()
            txt(c, 'SEARCHING FOR GPS…', x0 + pw / 2, y0 + 66, 28, W1, 1, bold=True)
    return draw(img, fn)


def best_seats(t, d):
    """Where the Moon was up, at night, at 15:19 UTC on 22 Dec 2032 (our ephemeris), on the real Earth."""
    img = sky_f(5, .5); cx, cy, R = 900, 560, 420
    lon0 = lerp(95, 140, eio(t / d)); lat0 = 8
    sl = unitv(SUBLUNAR_2032[0] * DEG, SUBLUNAR_2032[1] * DEG)
    def extra(out, lon, lat, ndl):
        up = unitv(lon, lat) @ sl; night = 1 - np.clip((ndl + .05) / .15, 0, 1)
        k = np.clip((up + .03) / .3, 0, 1) * night * ramp(t, .5, 1.3)
        return out * (1 - .25 * k[..., None]) + k[..., None] * np.array((1.0, .78, .35), np.float32) * .35
    img = earth_lit(img, cx, cy, R, lon0, lat0, extra=extra)
    u8 = f2u(img)
    marks = [('EAST ASIA', 130, 36), ('AUSTRALIA', 134, -25), ('THE PACIFIC', 175, 5)]
    def fn(c):
        pill(c, 'IF IT HAD HIT · 22 DEC 2032 · 15:19 UTC', W / 2 + 120, 120, 32, G1, ramp(t, .2, .6))
        for k, (s, lo, la) in enumerate(marks):
            x, y, vis = M.project(lo, la, cx, cy, R, lon0, lat0)
            if vis: txt(c, s, x, y, 34, W1, ramp(t, 1.0 + k * .5, 1.4 + k * .5), font=BEBAS)
        txt(c, 'GOLD: NIGHT, WITH THE MOON UP', 1560, 980, 24, G1, ramp(t, 1.2, 1.6))
    return draw(u8, fn)


def crescent_hook(t, d):
    """'Has the Moon ever taken a bigger hit while people were watching?' A crescent; the years roll back to 1178."""
    img = M.render(W, H, 960, 560, lerp(300, 380, eio(t / d)), 0, 0, M.sun_phase(140, -30), earthshine=.12, gain=1.5, bg=stars())
    def fn(c):
        k = eo((t - d * .45) / (d * .5)); yr = int(lerp(2026, 1178, k))
        if t > d * .4:
            txt(c, f'{yr}', W / 2, 980, 110, G1, ramp(t, d * .4, d * .4 + .3), font=BEBAS)
        txt(c, 'WHILE PEOPLE WERE WATCHING?', W / 2, 150, 46, W1, ramp(t, .6, 1.0) * (1 - ramp(t, d - 1.3, d - 1.0)), font=BEBAS)
    return draw(img, fn)


# ------------------------------------------------------------------ size scenes for rocks 3-6
def size_scene2(t, d, kind='town', label='', t_in=1.6):
    t = t - t_in
    img = sky_f(9, .35); gy = 880; sun = (-.75, .45, .5); ra, rb = rock_tex(3)
    if kind == 'town':
        img = _floor(img, gy, (.06, .07, .09)); r = 250; rx = 640
        hgt = _drop(t) * 900
        img = _shadow(img, rx, gy, r * 1.05, 20, .8 * (1 - hgt / 1000))
        rng = np.random.default_rng(6)                        # the town: warm lights on the ground, 2 km wide
        tw0, tw1 = 1000, 1500
        for k in range(1600):
            x = rng.normal((tw0 + tw1) / 2, (tw1 - tw0) / 4.5); y = gy + rng.uniform(4, 70) * rng.uniform(.3, 1)
            if tw0 - 80 < x < tw1 + 80: img = TR.glow(img, x, y, .9, (1.0, .78, .45), rng.uniform(.25, .7))
        img = globe(img, ra, rx, gy - r * .92 - hgt, r, lon0=80, lat0=15, sun=sun, amb=.05, bump=rb, bump_k=2.5, lumpy=.15, lseed=9)
        u8 = f2u(img)
        def fn(c):
            a = ramp(t, .9, 1.3)
            for xx in (tw0, tw1):
                c.new_path(); c.set_source_rgba(1, 1, 1, .8 * a); c.set_line_width(3); c.move_to(xx, gy + 110); c.line_to(xx, gy + 90); c.stroke()
            c.move_to(tw0, gy + 100); c.line_to(tw1, gy + 100); c.stroke()
            txt(c, 'A SMALL TOWN · 2 KM', (tw0 + tw1) / 2, gy + 150, 36, W1, a, font=BEBAS)
            txt(c, 'ROCK 3 · ABOUT 2 KM', rx, gy + 150, 40, G1, a, font=BEBAS)
            if label: txt(c, label, W / 2, 140, 54, G1, ramp(t, .1, .5), bold=True)
        return draw(u8, fn)
    if kind == 'mountain':
        yy = np.arange(H, dtype=np.float32)[:, None, None]                     # dawn sky
        img = img + np.clip(1 - (gy - yy) / 700, 0, 1) ** 2 * np.array((.35, .2, .12), np.float32)[None]
        ppm = 500 / 5895; r = 3000 * ppm; rx = 560; px, ph = 1280, 5895 * ppm
        hgt = _drop(t) * 900
        u8 = f2u(img)
        def mtn(c):
            c.new_path(); c.set_source_rgba(.07, .065, .08, 1)
            c.move_to(px - 1200, gy); c.curve_to(px - 700, gy - ph * .35, px - 330, gy - ph * .92, px - 120, gy - ph)
            c.line_to(px + 150, gy - ph * .985); c.curve_to(px + 380, gy - ph * .9, px + 760, gy - ph * .38, px + 1300, gy); c.close_path(); c.fill()
            c.new_path(); c.set_source_rgba(.92, .93, .97, .95)          # snow cap
            c.move_to(px - 200, gy - ph * .93); c.line_to(px - 120, gy - ph); c.line_to(px + 150, gy - ph * .985); c.line_to(px + 240, gy - ph * .935)
            for k in range(8): c.line_to(px + 240 - k * 55, gy - ph * (.905 + .02 * (k % 2)))
            c.close_path(); c.fill()
        u8 = draw(u8, mtn); f = u2f(u8); f = _floor(f, gy, (.05, .05, .06))
        f = _shadow(f, rx, gy, r * 1.05, 20, .8 * (1 - hgt / 1000))
        f = globe(f, ra, rx, gy - r * .92 - hgt, r, lon0=300, lat0=5, sun=(-.6, .35, .6), amb=.05, bump=rb, bump_k=2.5, lumpy=.15, lseed=11)
        u8 = f2u(f)
        def fn(c):
            a = ramp(t, .9, 1.3); X = px + 420
            c.new_path(); c.set_source_rgba(1, 1, 1, .85 * a); c.set_line_width(3); c.move_to(X, gy - ph); c.line_to(X, gy); c.stroke()
            for y in (gy - ph, gy): c.move_to(X - 14, y); c.line_to(X + 14, y); c.stroke()
            txt(c, '5.9 KM', X + 22, gy - ph / 2, 44, W1, a, align='l', font=BEBAS)
            txt(c, 'ROCK 4 · ABOUT 6 KM', rx, gy + 70, 40, G1, a, font=BEBAS)
            txt(c, 'MOUNT KILIMANJARO', px, gy + 70, 36, W1, a, font=BEBAS)
            if label: txt(c, label, W / 2, 140, 54, G1, ramp(t, .1, .5), bold=True)
        return draw(u8, fn)
    if kind == 'island':
        return sri_lanka(t, d, label)
    if kind == 'planet':
        ea, ee = magma_tex(11, 'earth'); ta, te = magma_tex(21, 'theia')
        a0 = ramp(t, .1, .6)
        img = globe(img, ea, 640, 560, 330 * (.6 + .4 * eo(t / .8)), lon0=t * 6, lat0=8, sun=(-.7, .3, .6), amb=.03, emis=ee, emis_k=.3 * a0)
        img = globe(img, ta, 1350, 560, 176 * (.6 + .4 * eo((t - .3) / .8)), lon0=t * 9, sun=(-.7, .3, .6), amb=.03, emis=te, emis_k=.3 * a0)
        img = img * a0
        u8 = f2u(img)
        def fn(c):
            a = ramp(t, .9, 1.3)
            txt(c, 'THE YOUNG EARTH', 640, 960, 38, I1, a, font=BEBAS); txt(c, 'THEIA · ABOUT THE SIZE OF MARS', 1350, 960, 38, G1, a, font=BEBAS)
            if label: txt(c, label, W / 2, 140, 54, G1, ramp(t, .1, .5), bold=True)
        return draw(u8, fn)
    return compare(t, d, kind=kind, label=label)


@functools.lru_cache(1)
def sri_lanka_bg():
    """Real Blue Marble crop around Sri Lanka, upscaled, with a crisp coastline from its land mask."""
    tex = cv2.imread(ASSET('world.topo.bathy.200412.3x5400x2700.jpg')); Hh, Ww = tex.shape[:2]
    lo0, lo1, la0, la1 = 74.0, 87.0, 1.0, 14.2
    x0, x1 = int((lo0 + 180) / 360 * Ww), int((lo1 + 180) / 360 * Ww); y0, y1 = int((90 - la1) / 180 * Hh), int((90 - la0) / 180 * Hh)
    crop = tex[y0:y1, x0:x1].astype(np.float32)
    big = cv2.resize(crop, (W, H), interpolation=cv2.INTER_CUBIC)
    b, g, r = cv2.split(cv2.GaussianBlur(big, (0, 0), 3))
    land = ((g + r) / 2 > b * .95).astype(np.float32)
    land = cv2.GaussianBlur(land, (0, 0), 2.5); land = np.clip((land - .5) * 6 + .5, 0, 1)
    sea = np.array((70, 30, 8), np.float32)[None, None] * (0.8 + .2 * big.mean(2, keepdims=True) / 80)
    out = big * land[..., None] * 1.15 + sea * (1 - land[..., None])
    kmpx = W / ((lo1 - lo0) * 111.0 * math.cos(8 * DEG))
    return np.clip(out, 0, 255).astype(np.uint8), kmpx, (lo0, lo1, la0, la1)


def sri_lanka(t, d, label=''):
    bg, kmpx, (lo0, lo1, la0, la1) = sri_lanka_bg()
    img = kenburns(bg, t, d, 1.0, 1.05)
    f = u2f(img); ra, rb = rock_tex(3)
    r = 130 * kmpx; rx, ry = 560, 540
    f = TR.glow(f, rx + 40, ry + 60, r * .5, (0, 0, 0), 0) if False else f
    f = globe(f, ra, rx, ry - _drop(t, .3, .6) * 900, r, lon0=40, lat0=10, sun=(-.6, .5, .6), amb=.05, bump=rb, bump_k=2.5, lumpy=.13, lseed=12)
    u8 = f2u(f)
    sx, sy = (80.7 - lo0) / (lo1 - lo0) * W, (la1 - 7.8) / (la1 - la0) * H
    def fn(c):
        a = ramp(t, .9, 1.3)
        txt(c, 'ROCK 5 · PERHAPS 260 KM', rx, ry + r + 60, 40, G1, a, font=BEBAS)
        txt(c, 'SRI LANKA · ABOUT 225 KM WIDE', sx, sy + 330, 36, W1, a, font=BEBAS)
        txt(c, 'REAL SATELLITE MAP · SAME SCALE', W - 60, 1000, 22, (.85, .85, .9), a, align='r')
        if label: txt(c, label, W / 2, 140, 54, G1, ramp(t, .1, .5), bold=True)
    return draw(u8, fn)


# ------------------------------------------------------------------ rock 3: the monks of 1178
def _abbey(c, gy, a=1.0):
    c.new_path(); c.set_source_rgba(.02, .02, .035, a)
    c.rectangle(0, gy, W, H - gy); c.fill()
    x = 160                                                       # a long nave with a crossing tower and twin west towers
    c.rectangle(x, gy - 170, 620, 170); c.fill()
    c.move_to(x - 10, gy - 170); c.line_to(x + 310, gy - 250); c.line_to(x + 630, gy - 170); c.close_path(); c.fill()
    c.rectangle(x + 250, gy - 380, 120, 380); c.fill()
    for k in range(4): c.rectangle(x + 250 + k * 32, gy - 400, 18, 22); c.fill()
    for xx in (x - 60, x + 640):
        c.rectangle(xx, gy - 300, 80, 300); c.fill(); c.move_to(xx - 6, gy - 300); c.line_to(xx + 40, gy - 380); c.line_to(xx + 86, gy - 300); c.close_path(); c.fill()
    c.set_source_rgba(1, .75, .4, .55 * a)
    for k in range(6): c.rectangle(x + 40 + k * 95, gy - 120, 14, 40); c.fill()


def _monk(c, x, gy, s=1.0, look=0.0, a=1.0):
    c.new_path(); c.set_source_rgba(.01, .01, .02, a)
    c.move_to(x - 34 * s, gy); c.curve_to(x - 30 * s, gy - 90 * s, x - 22 * s, gy - 150 * s, x - 14 * s, gy - 170 * s)
    c.curve_to(x - 20 * s, gy - 205 * s, x + 6 * s, gy - 230 * s + look * 8, x + 16 * s, gy - 200 * s + look * 6)
    c.curve_to(x + 20 * s, gy - 180 * s, x + 18 * s, gy - 160 * s, x + 16 * s, gy - 150 * s)
    c.curve_to(x + 24 * s, gy - 100 * s, x + 30 * s, gy - 60 * s, x + 34 * s, gy); c.close_path(); c.fill()


def monks_scene(t, d):
    """18 June 1178: five monks watch a thin crescent Moon low in the west after sunset (illustration)."""
    sky, _, _ = roof_sky('dusk'); img = kenburns(sky, t, d, 1.0, 1.04, 1300, 420)
    mx, my, mR = 1300, 420, 70
    img = M.render(W, H, mx, my, mR, 0, 0, M.sun_phase(150, -40), earthshine=.12, gain=1.9, bg=img, roll=-25)
    img = add_glow(img, mx + 30, my + 30, 40, (190, 215, 255), .12)
    gy = 900
    def fn(c):
        _abbey(c, gy)
        for k, x in enumerate((900, 990, 1065, 1150, 1230)): _monk(c, x, gy, 1.0 + .05 * (k % 2), look=1.0)
        txt(c, '18 JUNE 1178 · ENGLAND', W / 2, 130, 52, G1, ramp(t, .3, .7), font=BEBAS)
        txt(c, 'FIVE MONKS WATCH A THIN CRESCENT MOON', W / 2, 180, 26, W1, ramp(t, .6, 1.0))
    return draw(img, fn)


def horn_split(t, d, t0=1.2):
    """Close on the crescent: 'its upper horn split in two, and fire and sparks sprang out' (their words, illustrated)."""
    sky, _, _ = roof_sky('dusk'); img = (sky.astype(np.float32) * .6).astype(np.uint8)
    mx, my, mR = 960, 600, 380
    img = M.render(W, H, mx, my, mR, 0, 0, M.sun_phase(150, -40), earthshine=.10, gain=1.9, bg=img, roll=-25)
    f = u2f(img)
    sv = M.sun_phase(150, -40); pp = np.array([-sv[1], sv[0]]); pp /= np.linalg.norm(pp)
    if pp[1] < 0: pp = -pp
    hx, hy = mx + mR * pp[0] * .97, my - mR * pp[1] * .97        # the upper horn tip
    if t > t0:
        h = t - t0
        gap = min(1, h / .5)
        rng = np.random.default_rng(4); N = 900
        ang = rng.uniform(-2.9, -.3, N); sp = rng.uniform(80, 520, N); born = rng.uniform(0, 3, N)
        for a_, s_, b_ in zip(ang, sp, born):
            age = h - b_ * .6
            if age <= 0 or age > 1.6: continue
            px, py = hx + math.cos(a_) * s_ * age, hy + math.sin(a_) * s_ * age + 120 * age * age
            k = (1 - age / 1.6)
            if 0 <= px < W and 0 <= py < H: f[int(py), int(px)] += np.array((1.0, .7, .3), np.float32) * 1.6 * k
        f[:] = f + cv2.GaussianBlur(f * (f > 1.0), (0, 0), 4) * .4
        f = TR.glow(f, hx, hy, 22 + 10 * math.sin(h * 11) ** 2, (1.0, .72, .35), 1.4 * min(1, h / .3))
    u8 = f2u(f)
    def fn(c):
        txt(c, '"THE UPPER HORN SPLIT IN TWO"', W / 2, 130, 50, G1, ramp(t, .3, .7), font=BEBAS)
        txt(c, "THE MONKS' ACCOUNT · GERVASE OF CANTERBURY'S CHRONICLE", W / 2, 176, 24, W1, ramp(t, .6, 1.0))
    return draw(u8, fn)


def gb_crater(t, d):
    """Our globe turns to the crater people later linked to the monks: 22 km wide, just over the Moon's edge."""
    u = eio(t / d); R = lerp(420, 1500, u); lon0 = lerp(30, 95, u); lat0 = lerp(10, 33, u)
    cx, cy = 960, 560
    img = M.render(W, H, cx, cy, R, lon0, lat0, M.sun_phase(45, 10), gain=.85, bg=stars())
    x, y, vis = M.project(*GB, cx, cy, R, lon0, lat0)
    def fn(c):
        a = ramp(t, d * .55, d * .55 + .4)
        if vis: ring(c, x, y, max(22, 22 / 1737 * R * 2.5), a, lw=3)
        txt(c, 'BORN IN 1178?', x, y - 70, 44, G1, a, font=BEBAS)
        txt(c, 'A CRATER 22 KM WIDE', x, y + 90, 30, W1, ramp(t, d * .65, d * .65 + .4))
    return draw(img, fn)


def earth_storm(t, d):
    """A week-long meteor storm the whole world would see: the night side of the real Earth, streaked by meteors."""
    img = sky_f(5, .5); cx, cy, R = 960, 560, 420; lon0 = 40 + t * 6
    img = earth_lit(img, cx, cy, R, lon0, 20, sub=(lon0 + 100, 10), night=.16)
    rng = np.random.default_rng(int(t * 30) % 1000)
    n = int(60 + 260 * min(1, t / 3))
    for k in range(n):
        a = rng.uniform(0, 2 * math.pi); rr = R * math.sqrt(rng.uniform()) * .97
        px, py = cx + rr * math.cos(a), cy + rr * math.sin(a)
        L = rng.uniform(6, 26)
        cv2.line(img, (int(px), int(py)), (int(px - L * .5), int(py - L)), (1.0, .95, .8), 1, cv2.LINE_AA)
    img = img + cv2.GaussianBlur(np.clip(img - .9, 0, None), (0, 0), 3) * 2
    u8 = f2u(img)
    def fn(c):
        day = min(7, int(t / d * 8) + 1)
        txt(c, f'DAY {day} OF 7', 1600, 700, 72, G1, ramp(t, .3, .6), font=BEBAS)
        txt(c, 'A METEOR STORM SEEN WORLDWIDE', 1600, 744, 24, W1, ramp(t, .3, .6))
    return draw(u8, fn)


ARCHIVES = [('CHINA', 120.2, 30.3), ('KOREA', 126.6, 37.9), ('JAPAN', 135.8, 35.0), ('BAGHDAD', 44.4, 33.3), ('CAIRO', 31.2, 30.0),
            ('EUROPE', 2.3, 48.9)]


def archives_map(t, d):
    """Places that kept careful sky records in the 1100s: no meteor storm written down anywhere."""
    tex = cv2.imread(ASSET('world.topo.bathy.200412.3x5400x2700.jpg'))
    lo0, lo1, la0, la1 = -20.0, 150.0, 5.0, 65.0; Hh, Ww = tex.shape[:2]
    x0, x1 = int((lo0 + 180) / 360 * Ww), int((lo1 + 180) / 360 * Ww); y0, y1 = int((90 - la1) / 180 * Hh), int((90 - la0) / 180 * Hh)
    m = cv2.resize(tex[y0:y1, x0:x1], (W, int(W * (y1 - y0) / (x1 - x0))), interpolation=cv2.INTER_AREA)
    oy = (m.shape[0] - H) // 2
    base = m[max(0, oy):max(0, oy) + H] if m.shape[0] >= H else cv2.copyMakeBorder(m, -oy, H - m.shape[0] + oy, 0, 0, cv2.BORDER_CONSTANT)
    base = (base.astype(np.float32) * .45).astype(np.uint8)
    img = kenburns(base, t, d, 1.0, 1.04)
    sx = lambda lo: (lo - lo0) / (lo1 - lo0) * W; sy = lambda la: (la1 - la) / (la1 - la0) * m.shape[0] - max(0, oy)
    def fn(c):
        txt(c, 'SKY WATCHERS WHO KEPT RECORDS IN 1178', W / 2, 120, 46, W1, ramp(t, .2, .6), font=BEBAS)
        for k, (s, lo, la) in enumerate(ARCHIVES):
            a = ramp(t, .5 + k * .35, .8 + k * .35); x, y = sx(lo), sy(la)
            c.new_path(); c.set_source_rgba(*G1, a); c.arc(x, y, 9, 0, 2 * math.pi); c.fill()
            txt(c, s, x, y - 22, 28, W1, a, font=BEBAS)
            if t > .9 + k * .35:
                ox, oy = {'CHINA': (-60, 60), 'KOREA': (-30, -95), 'JAPAN': (90, 40)}.get(s, (0, 42))
                c.save(); c.translate(x + ox, y + oy); c.rotate(-.12)
                c.set_source_rgba(*R1, a); c.set_line_width(3); c.rectangle(-78, -20, 156, 40); c.stroke()
                txt(c, 'NO STORM', 0, 10, 24, R1, a, bold=True); c.restore()
    return draw(img, fn)


def age_ruler(t, d):
    """Log-scale time ruler: today, 1178, then 1 to 10 million years ago, where the crater's age really sits."""
    img = M.render(W, H, 1500, 900, 1100, 95, 33, M.sun_phase(25, 10), gain=.75, bg=stars())
    img = (img.astype(np.float32) * .55).astype(np.uint8)
    x0, x1, y = 160, 1760, 560
    X = lambda yrs: x0 + (x1 - x0) * (math.log10(max(yrs, 1)) / 7.3)
    sweep = eo(t / (d * .6))
    def fn(c):
        c.new_path(); c.set_source_rgba(1, 1, 1, .7); c.set_line_width(3); c.move_to(x0, y); c.line_to(x0 + (x1 - x0) * sweep, y); c.stroke()
        for yrs, lab in ((1, 'TODAY'), (848, '1178'), (1e3, ''), (1e4, ''), (1e5, ''), (1e6, '1 MILLION'), (1e7, '10 MILLION')):
            x = X(yrs)
            if x > x0 + (x1 - x0) * sweep + 1: continue
            c.new_path(); c.set_source_rgba(1, 1, 1, .8); c.move_to(x, y - 16); c.line_to(x, y + 16); c.stroke()
            if lab: txt(c, lab, x, y + 56, 30, W1 if lab != '1178' else G1, 1, font=BEBAS)
        a = ramp(t, d * .55, d * .55 + .5)
        c.new_path(); c.set_source_rgba(*G1, .35 * a); c.rectangle(X(1e6), y - 40, X(1e7) - X(1e6), 80); c.fill()
        txt(c, "THE CRATER'S REAL AGE", (X(1e6) + X(1e7)) / 2, y - 64, 34, G1, a, font=BEBAS)
        txt(c, 'YEARS AGO · LOG SCALE', W / 2, 820, 24, (.85, .85, .9), .9)
        if t > d * .7:
            txt(c, 'NOT 1178', X(848), y - 64, 34, R1, ramp(t, d * .7, d * .7 + .4), font=BEBAS)
    return draw(img, fn)


def shimmer(t, d):
    """The likely answer: a thin, low Moon seen through rough air seems to split and sparkle."""
    sky, _, _ = roof_sky('dusk'); img = sky.copy()
    mx, my, mR = 960, 660, 230
    img = M.render(W, H, mx, my, mR, 0, 0, M.sun_phase(128, -35), earthshine=.07, gain=1.8, bg=img, roll=-25)
    img = add_glow(img, mx + 80, my + 60, 60, (200, 210, 255), .15)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    amp = 9 + 5 * math.sin(t * 2)
    dx = amp * np.sin(yy / 11.0 + t * 9) * np.sin(xx / 47.0 + t * 3) + amp * .6 * np.sin(yy / 5.0 - t * 13)
    dy = amp * .7 * np.sin(xx / 13.0 + t * 7)
    img = cv2.remap(img, xx + dx, yy + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    img = soft_text_band(img, 100, 200, .3)
    def fn(c):
        c.new_path(); c.set_source_rgba(.02, .02, .035, 1); c.rectangle(0, 900, W, 180); c.fill()
        txt(c, 'LOW MOON · ROUGH AIR', W / 2, 130, 56, G1, ramp(t, .3, .7), font=BEBAS)
        txt(c, 'IT CAN SEEM TO SPLIT, FLICKER AND SPARK', W / 2, 176, 26, W1, ramp(t, .6, 1.0))
    return draw(img, fn)


def roof_fire(t, d, fire_at=2.0, **kw):
    """The rooftop storm, with big fireballs added (heads, colour, long trains)."""
    img = roof(t, d, **kw)
    if t < fire_at: return img
    f = u2f(img); rng = np.random.default_rng(17); n = 26
    births = rng.uniform(fire_at - .5, d, n); ang = rng.uniform(.25, 1.2, n); sx = rng.uniform(200, 1700, n); sy = rng.uniform(80, 400, n)
    for b, a_, x_, y_ in zip(births, ang, sx, sy):
        age = t - b
        if not (0 <= age < 1.1): continue
        hx, hy = x_ + math.cos(a_) * 520 * age, y_ + math.sin(a_) * 520 * age
        k = math.sin(min(age / 1.1, 1) * math.pi)
        for j in range(30):
            q = j / 30; f = TR.glow(f, hx - math.cos(a_) * 260 * q * min(1, age * 2), hy - math.sin(a_) * 260 * q * min(1, age * 2), 2 + 3 * (1 - q),
                                    (.75, 1.0, .8) if j < 4 else (1.0, .8, .55), .35 * k * (1 - q))
        f = TR.glow(f, hx, hy, 7, (.85, 1.0, .9), 1.4 * k)
    u8 = f2u(f)
    def fn(c):
        txt(c, 'FOR MOST OF A YEAR', 1600, 210, 34, W1, ramp(t, fire_at, fire_at + .4), font=BEBAS)
        txt(c, '×1,000 BIG FIREBALLS', 1600, 260, 48, G1, ramp(t, fire_at + .3, fire_at + .7), font=BEBAS)
    return draw(u8, fn)


def roof_tycho(t, d, at=2.0, kind='east', mx=1100, my=520, mR=110):
    """The full Moon over the roof; Tycho ringed: 'one of them, you've already seen'."""
    img = roof(t, d, kind=kind, mx=mx, my=my, mR=mR, phase=0, z=(1.0, 1.0))
    x, y, _ = M.project(*TYCHO, mx, my, mR)
    img = draw(img, lambda c: (ring(c, x, y, 20, ramp(t, at, at + .3), prog=eo((t - at) / .5), lw=3),
                               txt(c, 'TYCHO', x + 30, y + 8, 30, G1, ramp(t, at + .3, at + .6), align='l', font=BEBAS)))
    return kenburns(img, t, d, 1.0, 1.08, mx, my)


# ------------------------------------------------------------------ rock 4: Tycho
def _dino_land(c, gy, a=1.0, sauropod_x=1350):
    c.new_path(); c.set_source_rgba(.015, .02, .02, a); c.rectangle(0, gy, W, H - gy); c.fill()
    rng = np.random.default_rng(3)                              # ferns and cycads
    for k in range(26):
        x = rng.uniform(-50, W + 50); h_ = rng.uniform(40, 170); n = 7
        for j in range(n):
            th = math.pi * (0.15 + .7 * j / (n - 1))
            c.new_path(); c.set_line_width(4); c.move_to(x, gy)
            c.curve_to(x + math.cos(th) * h_ * .5, gy - math.sin(th) * h_ * .9, x + math.cos(th) * h_ * .9, gy - math.sin(th) * h_ * .8, x + math.cos(th) * h_ * 1.2, gy - math.sin(th) * h_ * .45)
            c.stroke()
    for x, h_ in ((180, 340), (420, 260), (1720, 300)):         # tree ferns
        c.new_path(); c.rectangle(x - 7, gy - h_, 14, h_); c.fill()
        for j in range(9):
            th = j / 8 * math.pi; c.new_path(); c.set_line_width(5); c.move_to(x, gy - h_)
            c.curve_to(x + math.cos(th) * 60, gy - h_ - 60, x + math.cos(th) * 120, gy - h_ - 20, x + math.cos(th) * 150, gy - h_ + 50); c.stroke()
    x = sauropod_x; c.new_path()                                 # a long-necked sauropod
    c.move_to(x - 260, gy - 90); c.curve_to(x - 200, gy - 210, x + 120, gy - 230, x + 190, gy - 150)
    c.curve_to(x + 260, gy - 260, x + 300, gy - 420, x + 360, gy - 470); c.curve_to(x + 395, gy - 490, x + 420, gy - 470, x + 410, gy - 455)
    c.curve_to(x + 360, gy - 430, x + 320, gy - 300, x + 260, gy - 120)
    c.curve_to(x + 230, gy - 80, x + 190, gy - 70, x + 170, gy - 70)
    c.line_to(x + 160, gy); c.line_to(x + 120, gy); c.line_to(x + 115, gy - 60); c.line_to(x - 120, gy - 60); c.line_to(x - 125, gy); c.line_to(x - 165, gy)
    c.line_to(x - 175, gy - 80); c.curve_to(x - 400, gy - 60, x - 560, gy - 20, x - 640, gy - 10); c.curve_to(x - 520, gy - 40, x - 360, gy - 70, x - 260, gy - 90)
    c.close_path(); c.fill()


def dino_sky(t, d, flash_at=None, mx=760, my=330, mR=120, label=True, tycho=False):
    """108 million years ago: a night landscape with ferns and a sauropod under the Moon; Tycho's flash."""
    yy = np.arange(H, dtype=np.float32)[:, None, None]
    sky = u2f(stars(12)) * .7 + np.clip((yy - 150) / 750, 0, 1) ** 1.5 * np.array((.13, .2, .3), np.float32)[None]
    img = f2u(sky)
    img = M.render(W, H, mx, my, mR, 0, 0, M.sun_phase(8, 0), gain=1.2, bg=img, tex=None if tycho else moon_no_tycho())
    if flash_at is not None and t >= flash_at:
        x, y, _ = M.project(*TYCHO, mx, my, mR); h = t - flash_at
        img = add_glow(img, x, y, 6 + 14 * min(h, .5), (255, 252, 240), 2.5 * math.exp(-h * .9) + .2)
    gy = 900
    def fn(c):
        _dino_land(c, gy)
        if label:
            txt(c, '108 MILLION YEARS AGO', W / 2, 130, 60, G1, ramp(t, .3, .7), font=BEBAS)
            if flash_at is not None: txt(c, "TYCHO'S FLASH", mx, my + mR + 60, 34, W1, ramp(t, flash_at + .3, flash_at + .7), font=BEBAS)
    out = draw(img, fn)
    return kenburns(out, t, d, 1.0, 1.12, mx, my) if label else out


def tycho_profile(t, d):
    """Zoom onto Tycho (NASA's colour map, LOLA relief) with its real cross-section from NASA's height data."""
    u = eio(min(t / (d * .6), 1)); R = lerp(900, 5200, u)
    lon0, lat0 = TYCHO[0], TYCHO[1] - lerp(0, 1.5, u); cx, cy = 960, 330
    img = M.render(W, H, cx, cy, R, lon0, lat0, M.sun_phase(78, -15), gain=.8, earthshine=.04, bg=stars())
    ks, hs = lola_profile(*TYCHO, 75, 400, 'ew'); hs = hs - hs.max()
    a = ramp(t, d * .45, d * .45 + .5)
    def fn(c):
        x0, x1, y0, ph = 360, 1560, 640, 170
        c.new_path(); c.set_source_rgba(0, 0, 0, .6 * a); c.rectangle(x0 - 40, y0 - 40, x1 - x0 + 80, ph + 110); c.fill()
        c.set_source_rgba(*G1, a); c.set_line_width(3); c.new_path()
        for k, (kx, hy) in enumerate(zip(ks, hs)):
            X = x0 + (kx + 75) / 150 * (x1 - x0); Y = y0 - hy / 5000 * ph
            (c.line_to if k else c.move_to)(X, Y)
        c.stroke()
        txt(c, 'REAL PROFILE · NASA LRO HEIGHT DATA (VERTICAL ×7)', (x0 + x1) / 2, y0 + ph + 52, 20, (.85, .85, .9), a)
        xl, xr = x0 + (-42.5 + 75) / 150 * (x1 - x0), x0 + (42.5 + 75) / 150 * (x1 - x0)
        c.set_source_rgba(1, 1, 1, .85 * a); c.set_line_width(2); c.new_path(); c.move_to(xl, y0 - 24); c.line_to(xr, y0 - 24); c.stroke()
        txt(c, '85 KM', (xl + xr) / 2, y0 - 34, 30, W1, a, font=BEBAS)
        X = x1 + 10; c.new_path(); c.move_to(X, y0); c.line_to(X, y0 + 4700 / 5000 * ph); c.stroke()
        txt(c, '4.7 KM', X + 12, y0 + ph * .5, 30, W1, a, align='l', font=BEBAS)
        x, y, _ = M.project(*TYCHO, cx, cy, R, lon0, lat0)
        ring(c, x, y, 42.5 / 1737.4 * R * 1.05, ramp(t, d * .3, d * .3 + .4), lw=3)
    return draw(img, fn)


def tycho_rays2(t, d):
    """Tycho's real rays (NASA's colour map) brighten, out to a 1,500 km circle."""
    cx, cy = 960, 560; R = lerp(480, 520, eio(t / d)); lon0, lat0 = -8, -20
    base = M.render(W, H, cx, cy, R, lon0, lat0, M.sun_phase(4, 0), gain=.9, bg=stars())
    hot = M.render(W, H, cx, cy, R, lon0, lat0, M.sun_phase(4, 0), gain=.9, bg=stars(), tex=moon_rays_boost())
    k = .5 + .5 * math.sin(max(0, t - .6) * 3.2) if t > .6 else 0
    img = cv2.addWeighted(base, 1 - k * .8, hot, k * .8, 0)
    def fn(c):
        a = ramp(t, 1.2, 1.6)
        small_circle(c, TYCHO[0], TYCHO[1], 1500 / 1737.4 / DEG, cx, cy, R, lon0, lat0, a=.8 * a, col=G1, lw=3, dash=[12, 8], prog=eo((t - 1.2) / 1.0))
        x, y, _ = M.project(*TYCHO, cx, cy, R, lon0, lat0); ring(c, x, y, 14, ramp(t, .2, .5), lw=2)
        txt(c, 'RAYS UP TO 1,500 KM', 1560, 300, 44, G1, a, font=BEBAS)
        txt(c, "REAL: NASA'S MAP, RAYS BRIGHTENED", 1560, 340, 22, W1, a)
    return draw(img, fn)


def chip_scene(t, d):
    """The full Moon with Tycho ringed, beside a stone chip in a windscreen."""
    cx, cy, R = 600, 560, 400
    img = M.render(W, H, cx, cy, R, 0, 0, M.sun_phase(3, 0), gain=.95, bg=stars())
    x, y, _ = M.project(*TYCHO, cx, cy, R)
    f = u2f(img)
    gx, gy_, gr = 1420, 560, 300                                 # the windscreen chip (our drawing)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); m = ((xx - gx) ** 2 + (yy - gy_) ** 2) < gr * gr
    glass = np.array((.10, .14, .18), np.float32) + (1 - yy / H)[..., None] * np.array((.08, .1, .14), np.float32)
    f = np.where(m[..., None], glass, f)
    u8 = f2u(f); a = ramp(t, .8, 1.3)
    def fn(c):
        ring(c, x, y, 26, ramp(t, .3, .6), lw=3); txt(c, 'TYCHO', x, y + 64, 34, G1, ramp(t, .4, .8), font=BEBAS)
        txt(c, 'NEAR THE BOTTOM', x, y - 44, 26, W1, ramp(t, .5, .9))
        c.save(); c.new_path(); c.arc(gx, gy_, gr, 0, 2 * math.pi); c.clip()
        rng = np.random.default_rng(9); c.set_source_rgba(.92, .95, 1, .85 * a)
        for k in range(22):
            th = k / 22 * 2 * math.pi + rng.uniform(-.1, .1); L = rng.uniform(60, 250) * eo((t - .8) / .8); c.set_line_width(rng.uniform(1, 2.6))
            c.new_path(); c.move_to(gx, gy_); px, py = gx, gy_
            for s in range(6):
                px += math.cos(th + rng.uniform(-.25, .25)) * L / 6; py += math.sin(th + rng.uniform(-.25, .25)) * L / 6; c.line_to(px, py)
            c.stroke()
        c.set_source_rgba(1, 1, 1, .9 * a); c.arc(gx, gy_, 18, 0, 2 * math.pi); c.fill(); c.restore()
        c.new_path(); c.set_source_rgba(.75, .78, .82, 1); c.set_line_width(4); c.arc(gx, gy_, gr, 0, 2 * math.pi); c.stroke()
        txt(c, 'LIKE A STONE CHIP IN A WINDSCREEN', gx, gy_ + gr + 60, 30, W1, a, font=BEBAS)
    return kenburns(draw(u8, fn), t, d, 1.0, 1.12, 1000, 560)


def roof_to_dino(t, d, at=0.4, dur=2.6):
    """One continuous shot: the rooftop dissolves into the dinosaurs' world; the Moon stays where it is."""
    mx, my, mR = 1100, 470, 110
    A_ = roof(t, d, kind='east', mx=mx, my=my, mR=mR, phase=0, z=(1.0, 1.0))
    k = eio((t - at) / dur)
    if k <= 0: return A_
    B_ = dino_sky(t, d, None, mx=mx, my=my, mR=mR, label=False, tycho=True)
    img = cv2.addWeighted(A_, 1 - k, B_, k, 0)
    return draw(img, lambda c: txt(c, 'THE SAME MOON · 108 MILLION YEARS AGO', W / 2, 130, 46, G1, ramp(t, at + dur * .6, at + dur * .6 + .4), font=BEBAS))


# ------------------------------------------------------------------ rock 5: the far side
def far_turn2(t, d):
    u = eio(t / d); lon0 = lerp(0, 175, u); lat0 = lerp(0, -25, u)
    img = M.render(W, H, 960, 560, 420, lon0, lat0, M.sun_phase(0), gain=1.0, bg=stars())
    def fn(c):
        txt(c, 'THE NEAR SIDE', W / 2, 1010, 34, W1, 1 - ramp(t, d * .3, d * .45), font=BEBAS)
        txt(c, 'THE FAR SIDE · NEVER SEEN FROM EARTH', W / 2, 1010, 34, G1, ramp(t, d * .6, d * .75), font=BEBAS)
    return draw(img, fn)


def far_hit(t, d, thit=1.6):
    """Illustration: a rock about 260 km wide strikes the far side; a shock ring sweeps across the globe."""
    cx, cy, R = 900, 600, 430; lon0, lat0 = -175, -30
    img = M.render(W, H, cx, cy, R, lon0, lat0, M.sun_phase(55, 20), gain=.82, bg=stars(), tex=moon_no_basin())
    f = u2f(img); h = t - thit
    sx, sy, _ = M.project(*SPA, cx, cy, R, lon0, lat0)
    if h < 0:
        u = eo(t / thit); rr = 130 / 1737.4 * R
        f = globe(f, rock_tex(5, (.4, .38, .36))[0], lerp(1900, sx + 40, u), lerp(-100, sy - 30, u), rr, lon0=t * 20, sun=(-.6, .5, .6), amb=.03, lumpy=.15)
    else:
        f = TR.glow(f, sx, sy, 50 + 120 * min(h, 1), (1.0, .85, .6), 3.5 * math.exp(-h / .5) + .3 * math.exp(-h / 3))
    u8 = f2u(f)
    def fn(c):
        if h > 0:
            for k in range(3):
                age = h - k * .35
                if age > 0: small_circle(c, SPA[0], SPA[1], min(41, age * 30), cx, cy, R, lon0, lat0, a=max(0, 1 - age / 3) * .9, col=(1, .75, .4), lw=4 - k)
        txt(c, 'ILLUSTRATION · THE FAR SIDE', W / 2, 1010, 26, W1, .8)
    return draw(u8, fn)


@functools.lru_cache(1)
def moon_no_basin():
    """Our colour map with the far side's darker basin floor lifted a little (before the hit)."""
    tex = M.texture()[0].copy(); Th, Tw = tex.shape[:2]
    lon = (np.arange(Tw) + .5) / Tw * 360 - 180; lat = 90 - (np.arange(Th) + .5) / Th * 180
    L, B = np.meshgrid(lon * DEG, lat * DEG); ang = np.arccos(np.clip(unitv(L, B) @ unitv(SPA[0] * DEG, SPA[1] * DEG), -1, 1)) / DEG
    k = np.clip(1 - ang / 40, 0, 1)[..., None] * .5
    return np.ascontiguousarray(tex * (1 - k) + cv2.GaussianBlur(tex, (0, 0), 30) * 1.15 * k, np.float32)


@functools.lru_cache(1)
def lola_bump():
    """LOLA heights as a bump map (texture-sized) for low-sun relief."""
    return np.ascontiguousarray(cv2.resize(lola(), (4096, 2048), interpolation=cv2.INTER_AREA) / 900.0, np.float32)


@functools.lru_cache(1)
def lola_grey_tex():
    g = np.full((2048, 4096, 3), .62, np.float32); return g


def basin_lola(t, d, ce6=False, wedge=False, profile=True, date_at=4.5):
    """NASA's LRO height map: v3.4 moves the camera. Shot 1: a low sun rakes the real relief while the globe turns and
    the camera dives toward the basin; the false colour fades in. Shot 2 (Chang'e-6): close on the landing site, the
    terminator sweeping across. Shot 3 (wedge): pull back to the whole globe."""
    u = eio(t / d)
    if not ce6 and not wedge:
        cx, cy, R = lerp(860, 700, u), lerp(560, 600, u), lerp(400, 560, u); lon0, lat0 = lerp(-150, -172, u), lerp(-10, -34, u)
        sun = (lerp(-.95, -.55, u), .2, lerp(.25, .8, u)); kc = ramp(t, 3.5, 5.5)
    elif ce6:
        cx, cy, R = lerp(700, 620, u), lerp(600, 640, u), lerp(560, 720, u); lon0, lat0 = lerp(-172, -160, u), lerp(-34, -44, u)
        sun = (lerp(-.9, .3, u), .25, lerp(.35, .9, u)); kc = .8
    else:
        cx, cy, R = lerp(620, 760, u), lerp(640, 560, u), lerp(720, 430, u); lon0, lat0 = lerp(-160, -170, u), lerp(-44, -30, u)
        sun = (-.3, .2, .93); kc = 1.0
    sun = tuple(np.array(sun) / np.linalg.norm(sun))
    grey = M.render(W, H, cx, cy, R, lon0, lat0, sun, gain=1.05, earthshine=0, bg=stars(), tex=lola_grey_tex(), soil=False, bump=lola_bump())
    colr = M.render(W, H, cx, cy, R, lon0, lat0, sun, gain=1.15, earthshine=0, bg=stars(), tex=lola_colour_tex(), soil=False, bump=lola_bump())
    img = cv2.addWeighted(grey, 1 - kc, colr, kc, 0)
    a = ramp(t, .4, .9)
    def fn(c):
        small_circle(c, SPA[0], SPA[1], 41.2, cx, cy, R, lon0, lat0, a=.9 * a, col=W1, lw=3, dash=[14, 9], prog=eo((t - .4) / 1.0))
        txt(c, "REAL HEIGHTS · NASA LRO (LOLA)", cx, 1010, 22, (.85, .85, .9), .9)
        if profile and not ce6 and not wedge:
            ks, hs = lola_profile(SPA[0], SPA[1], 1500, 500, 'ns')
            x0, x1, y0 = 1260, 1840, 640
            c.new_path(); c.set_source_rgba(0, 0, 0, .55 * a); c.rectangle(x0 - 30, y0 - 230, x1 - x0 + 60, 400); c.fill()
            c.set_source_rgba(*G1, a); c.set_line_width(3); c.new_path()
            for k, (kx, hy) in enumerate(zip(ks, hs)):
                X = x0 + (kx + 1500) / 3000 * (x1 - x0); Y = y0 - hy / 8000 * 160
                (c.line_to if k else c.move_to)(X, Y)
            c.stroke()
            txt(c, 'REAL PROFILE ACROSS THE BASIN', (x0 + x1) / 2, y0 - 180, 26, W1, a, font=BEBAS)
        if ce6:
            x, y, vis = M.project(*CE6, cx, cy, R, lon0, lat0)
            b = ramp(t, .8, 1.2)
            c.new_path(); c.set_source_rgba(1, 1, 1, b); c.arc(x, y, 8, 0, 2 * math.pi); c.fill(); ring(c, x, y, 24, b, lw=3)
            txt(c, "CHANG'E-6 · 2024", x + 34, y + 10, 34, W1, b, align='l', font=BEBAS)
            txt(c, 'FIRST ROCKS FROM INSIDE IT', 1500, 420, 36, W1, ramp(t, 1.5, 1.9), font=BEBAS)
            txt(c, '2025: DATED TO 4.25 BILLION YEARS', 1500, 470, 36, G1, ramp(t, date_at, date_at + .4), font=BEBAS)
        if wedge:
            b = ramp(t, .6, 1.0); c.new_path(); c.set_line_width(10)
            c.set_source_rgba(1, 1, 1, .25 * b); c.arc(cx, cy, R + 40, 0, 2 * math.pi); c.stroke()
            c.set_source_rgba(*G1, .95 * b); c.arc(cx, cy, R + 40, -math.pi / 2 - .72, -math.pi / 2 + .72 * (2 * eo((t - .6) / .8) - 1)); c.stroke()
            txt(c, 'A SCAR ALMOST A QUARTER OF THE WAY AROUND', 1450, 470, 34, W1, b, font=BEBAS)
            txt(c, 'THE MOON DID NOT BREAK', 1450, 520, 40, G1, ramp(t, 1.4, 1.8), font=BEBAS)
    return draw(img, fn)


def pull_to_earth(t, d, q='TO BREAK A WORLD?', sub='SOMETHING FAR BIGGER'):
    """'What would it take to break a world? Something far bigger.' The Moon shrinks; the young Earth fills the frame."""
    u = eio(t / d)
    img = sky_f(7, .5)
    ea, ee = magma_tex(11, 'earth')
    if u > .35:
        k = eio((u - .35) / .65)
        img = globe(img, ea, lerp(2400, 1300, k), 560, lerp(200, 520, k), lon0=t * 4, sun=(-.8, .3, .5), amb=.02, emis=ee, emis_k=.25 * k)
    f = img
    u8 = f2u(f)
    u8 = M.render(W, H, lerp(960, 420, u), 560, lerp(380, 90, u), 0, 0, M.sun_phase(30, 5), gain=1.2, bg=u8)
    def fn(c):
        txt(c, q, W / 2, 140, 60, G1, ramp(t, .3, .7), font=BEBAS)
        txt(c, sub, W / 2, 200, 34, W1, ramp(t, d * .45, d * .45 + .4), font=BEBAS)
    return draw(u8, fn)
