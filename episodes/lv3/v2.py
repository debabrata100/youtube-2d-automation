# Long video 3 v2 shots ("every visual speaks"). Executed inside plugins.py's namespace (see the end of plugins.py),
# so it can use moon(), txt(), pill(), ring(), add_glow(), stars(), M, A, ... and replace older shot functions by name.
import terrain as TR

ASSET = lambda n: asset_path(n)
BEBAS = 'Bebas Neue'


# ------------------------------------------------------------------ textures and a general sphere renderer
@functools.lru_cache(1)
def earth_tex():
    p = ASSET('world.topo.bathy.200412.3x5400x2700.jpg')
    im = cv2.imread(p)[..., ::-1] if p else np.full((1024, 2048, 3), (40, 70, 130), np.uint8)
    return np.ascontiguousarray(cv2.resize(im, (2048, 1024), interpolation=cv2.INTER_AREA).astype(np.float32) / 255)


@functools.lru_cache(4)
def rock_tex(seed=3, tone=(0.52, 0.5, 0.47)):
    """Equirectangular albedo and bump for a rocky body (a boulder or asteroid)."""
    Wt, Ht = 1024, 512
    f = TR.fbm(Wt, seed, 7, base=4)[:Ht] * .5 + TR.fbm(Wt, seed + 1, 9, base=32, gain=.7)[:Ht] * .25
    bump = TR.fbm(Wt, seed + 2, 8, base=6)[:Ht] * 3.0
    rng = np.random.default_rng(seed)
    for _ in range(140):                                   # pits
        x, y, r = rng.uniform(0, Wt), rng.uniform(Ht * .1, Ht * .9), rng.pareto(2.2) * 4 + 3
        cv2.circle(bump, (int(x), int(y)), int(r), -1.5, -1, cv2.LINE_AA)
    bump = cv2.GaussianBlur(bump, (0, 0), 1.5)
    wx = np.clip(np.abs(np.arange(Wt) - Wt / 2) / (Wt / 2), 0, 1)[None] ** 4      # cross-fade the wrap seam
    f = f * (1 - wx) + np.roll(f, Wt // 2, 1) * wx; bump = bump * (1 - wx) + np.roll(bump, Wt // 2, 1) * wx
    alb = (np.array(tone, np.float32)[None, None] * (0.8 + 0.5 * f[..., None])).clip(0, 1)
    return np.ascontiguousarray(alb, np.float32), bump.astype(np.float32)


@functools.lru_cache(1)
def beach_tex():
    Wt, Ht = 1024, 512; cols = [(.92, .2, .18), (1, 1, 1), (.15, .45, .9), (1, .85, .15), (1, 1, 1), (.2, .7, .35)]
    t = np.zeros((Ht, Wt, 3), np.float32)
    for k in range(6): t[:, k * Wt // 6:(k + 1) * Wt // 6] = cols[k]
    t[:Ht // 9] = 1; t[-Ht // 9:] = 1
    return t


@functools.lru_cache(2)
def magma_tex(seed=11, kind='earth'):
    """Young molten world: dark crust albedo + glowing crack emission (equirect)."""
    Wt, Ht = 1024, 512
    f = TR.fbm(Wt, seed, 7, base=5)[:Ht]; g = TR.fbm(Wt, seed + 3, 8, base=9, gain=.6)[:Ht]
    base = (0.16, 0.13, 0.12) if kind == 'earth' else (0.36, 0.22, 0.15)
    alb = np.array(base, np.float32)[None, None] * (0.75 + 0.6 * (f[..., None] * .5 + .5))
    cracks = np.exp(-(np.abs(g) / 0.05) ** 2) + 0.6 * np.exp(-(np.abs(f) / 0.03) ** 2)
    emis = np.clip(cracks, 0, 1)[..., None] * np.array((1.0, .38, .08), np.float32)
    return np.ascontiguousarray(alb, np.float32), np.ascontiguousarray(emis, np.float32)


def globe(img, tex, cx, cy, R, lon0=0.0, lat0=0.0, roll=0.0, sun=(-.7, .3, .6), amb=0.02, emis=None, emis_k=0.0,
          bump=None, bump_k=1.0, atm=None, atm_k=0.0, night_k=0.0, soft=0.12, spin=0.0, lumpy=0.0, lseed=1):
    """Draw a lit sphere with an equirect texture onto float RGB img (0..1). Returns img."""
    x0, x1 = int(max(0, cx - R - 2)), int(min(W, cx + R + 3)); y0, y1 = int(max(0, cy - R - 2)), int(min(H, cy + R + 3))
    if x1 <= x0 or y1 <= y0 or R < .5: return img
    xs = (np.arange(x0, x1) + .5 - cx) / R; ys = -(np.arange(y0, y1) + .5 - cy) / R
    X, Y = np.meshgrid(xs, ys)
    if lumpy > 0:                                           # an irregular, rocky outline
        th = np.arctan2(Y, X); rng = np.random.default_rng(lseed); fr = np.ones_like(th)
        for k in range(2, 7): fr += lumpy / k * rng.uniform(.5, 1) * np.sin(k * th + rng.uniform(0, 6.3))
        X, Y = X / fr, Y / fr
    rr = X * X + Y * Y; inside = rr < 1; Z = np.sqrt(np.clip(1 - rr, 0, 1))
    Rm = M.rot(lon0 + spin, lat0, roll)
    bx = Rm[0, 0] * X + Rm[0, 1] * Y + Rm[0, 2] * Z; by = Rm[1, 0] * X + Rm[1, 1] * Y + Rm[1, 2] * Z; bz = Rm[2, 0] * X + Rm[2, 1] * Y + Rm[2, 2] * Z
    lon = np.arctan2(bx, bz); lat = np.arcsin(np.clip(by, -1, 1)); Th, Tw = tex.shape[:2]
    mx = ((np.degrees(lon) + 180) / 360 * Tw - .5).astype(np.float32); my = ((90 - np.degrees(lat)) / 180 * Th - .5).astype(np.float32)
    col = cv2.remap(tex, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    s = np.array(sun, np.float32); s /= np.linalg.norm(s)
    ndl = X * s[0] + Y * s[1] + Z * s[2]
    if bump is not None:
        bh = cv2.remap(bump, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        gx = cv2.Sobel(bh, cv2.CV_32F, 1, 0, ksize=3); gy = -cv2.Sobel(bh, cv2.CV_32F, 0, 1, ksize=3)
        ndl = ndl - (gx * s[0] + gy * s[1]) * bump_k / max(R, 1) * 6
    u = np.clip((ndl + soft) / (2 * soft + 1e-3), 0, 1); lit = u * u * (3 - 2 * u) * np.clip(ndl * .8 + .2, 0, 1) + amb
    out = col * lit[..., None]
    if emis is not None and emis_k > 0:
        e = cv2.remap(emis, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP); out = out + e * emis_k
    if night_k > 0:
        out = out + col * (night_k * (1 - np.clip(ndl * 6 + .5, 0, 1)))[..., None]
    edge = np.clip((1 - np.sqrt(rr)) * R / 1.2, 0, 1)[..., None]
    reg = img[y0:y1, x0:x1]
    img[y0:y1, x0:x1] = np.where(inside[..., None], reg * (1 - edge) + out * edge, reg)
    if atm is not None and atm_k > 0:                       # thin atmosphere rim on the lit side
        r = np.sqrt(rr); band = np.exp(-((r - 1.0) / 0.035) ** 2) * (r < 1.08)
        litside = np.clip((X * s[0] + Y * s[1]) / np.maximum(r, 1e-3) * .8 + .45, 0, 1)
        img[y0:y1, x0:x1] += (band * litside * atm_k)[..., None] * np.array(atm, np.float32)
    return img


def f2u(img): return np.clip(img * 255, 0, 255).astype(np.uint8)[..., ::-1].copy()
def u2f(img): return img[..., ::-1].astype(np.float32) / 255


def sky_f(seed=3, k=.6):
    return u2f(stars(seed)) * k


def kenburns(img, t, d, z0, z1, fx=W / 2, fy=H / 2):
    z = lerp(z0, z1, eio(t / max(d, 1e-3)))
    return cv2.warpAffine(img, np.float32([[z, 0, (1 - z) * fx], [0, z, (1 - z) * fy]]), (W, H), flags=cv2.INTER_LINEAR)


def soft_text_band(img, y0, y1, k=.45):
    """Darken a horizontal band so text over a bright picture stays readable."""
    g = np.ones((H, 1, 1), np.float32); yy = np.arange(H)[:, None, None]
    g = 1 - k * np.clip(1 - np.abs(yy - (y0 + y1) / 2) / ((y1 - y0) / 2 + 60), 0, 1)
    return (img.astype(np.float32) * g).astype(np.uint8)


# ------------------------------------------------------------------ real footage: NASA's telescope view of the 2013 flash
FLASH_XY = (1138, 341); TEL = (664, 128, 1265, 466)          # telescope inset in video_composite_1080p10 (x0, y0, x1, y1)


@functools.lru_cache(1)
def tel_frames():
    F = _frames('video_composite_1080p10.mp4')
    if F is None: return None
    x0, y0, x1, y1 = TEL; out = []
    for f in F[0]:
        c = f[y0:y1, x0:x1].astype(np.float32)
        c = (c - 38) * 1.55                                   # stretch the grey telescope frame
        out.append(cv2.resize(np.clip(c, 0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_CUBIC))
    return out


def footage(t, d, start=0.5, speed=1 / 3, z0=1.0, z1=1.35, mode='open', timer=False):
    """NASA's real telescope video of the 17 March 2013 flash, cropped to the telescope view and slowed, frames blended."""
    fr = tel_frames()
    if fr is None: return _placeholder(t, d, "NASA's telescope video of the 2013 flash")
    x0, y0, x1, y1 = TEL; sx, sy = W / (x1 - x0), H / (y1 - y0)
    fx, fy = (FLASH_XY[0] - x0) * sx, (FLASH_XY[1] - y0) * sy
    vt = start + t * speed; i = vt * 10; a = int(i); b = min(a + 1, len(fr) - 1); w = i - a
    a = min(a, len(fr) - 1)
    img = cv2.addWeighted(fr[a], 1 - w, fr[b], w, 0)
    z = lerp(z0, z1, eio(t / max(d, 1e-3)))
    img = cv2.warpAffine(img, np.float32([[z, 0, (1 - z) * fx], [0, z, (1 - z) * fy]]), (W, H), flags=cv2.INTER_CUBIC)
    ffx, ffy = fx * z + (1 - z) * fx, fy * z + (1 - z) * fy
    bright = max(0.0, min(1.0, (vt - 0.55) / 0.05)) * (1 if vt < 1.45 else max(0.0, 1 - (vt - 1.45) / 1.2))
    img = add_glow(img, ffx, ffy, 9 * z, (255, 252, 240), 0.9 * bright)
    def fn(c):
        if mode == 'open':
            a1 = ramp(t, .1, .4)
            ring(c, ffx, ffy, 70, a1, prog=eo((t - .1) / .5), lw=4)
            txt(c, 'REAL FOOTAGE', 90, 120, 72, W1, ramp(t, .5, .8), align='l', font=BEBAS)
            txt(c, 'NASA TELESCOPE · 17 MARCH 2013 · SLOWED 3×', 92, 168, 28, G1, ramp(t, .6, .9), align='l')
            txt(c, 'THE FLASH', ffx, ffy - 92, 34, G1, a1)
        else:
            a1 = ramp(t, .1, .4); ring(c, ffx, ffy, 64, a1, lw=3)
            txt(c, "THE MOON'S NIGHT SIDE", 90, 120, 56, W1, a1, align='l', font=BEBAS)
            txt(c, 'LIT ONLY BY SUNLIGHT BOUNCED OFF EARTH', 92, 162, 26, GREY and (.85, .85, .9), a1, align='l')
            if timer:
                el = max(0.0, min(vt - 0.6, 1.0)); a2 = ramp(t, .2, .5)
                txt(c, f'{el:0.1f} S', ffx, ffy + 130, 64, G1, a2, font=BEBAS)
                txt(c, 'A NEW STAR, FOR ONE SECOND', ffx, ffy + 170, 26, W1, ramp(t, 1.0, 1.4))
    return draw(img, fn)


def pullback(t, d, tag_at=1.3):
    """From the flash out to the whole Moon (our globe: NASA's colour map), the site ringed with its size."""
    u = eio(min(t / (d * .85), 1)); R = lerp(2300, 360, u)
    lon0, lat0 = -24.33 * (1 - u) * .9, 20.71 * (1 - u) * .9
    img = M.render(W, H, 960, 540, R, lon0, lat0, M.sun_phase(118, -5), earthshine=0.26, gain=1.35, bg=stars())
    x, y, _ = M.project(*FLASH_SITE, 960, 540, R, lon0, lat0)
    k = math.exp(-t * 1.2)
    img = add_glow(img, x, y, 6 + 4 * k, (255, 252, 240), 1.2 * k + .25)
    def fn(c):
        a = ramp(t, .4, .8); ring(c, x, y, 44, a, lw=3)
        pill(c, 'A ROCK ABOUT 30 CM WIDE', x, y - 90, 30, G1, ramp(t, tag_at, tag_at + .35))
        txt(c, 'MARE IMBRIUM', x, y + 80, 26, W1, ramp(t, 2.0, 2.4) * .9)
    return draw(img, fn)


# ------------------------------------------------------------------ YR4: the real Webb image and the orbit plot
def webb(t, d):
    p = ASSET('webb_2024YR4_nircam_miri.png')
    if not p: return _placeholder(t, d, "Webb's image of 2024 YR4")
    im = _still('webb_2024YR4_nircam_miri.png')
    # the NIRCam close-up panel (top right), below its own label; find the asteroid's dot in it
    pan = im[200:990, 2012:3015]
    g = cv2.GaussianBlur(pan.mean(2).astype(np.float32), (0, 0), 6); py_, px_ = np.unravel_index(g.argmax(), g.shape)
    sc = W / pan.shape[1]; pan = cv2.resize(pan, (W, int(pan.shape[0] * sc)), interpolation=cv2.INTER_CUBIC)
    oy = (pan.shape[0] - H) // 2; pan = pan[oy:oy + H]
    pan = np.clip(pan.astype(np.float32) * 1.25, 0, 255).astype(np.uint8)
    dx, dy = px_ * sc, py_ * sc - oy
    img = kenburns(pan, t, d, 1.0, 1.25, dx, dy)
    def fn(c):
        a = ramp(t, .3, .7); ring(c, dx, dy, 110, a, prog=eo((t - .3) / .5), lw=3)
        txt(c, '2024 YR4', dx, dy - 140, 60, G1, a, font=BEBAS)
        txt(c, 'REAL PHOTO', 90, 120, 64, W1, ramp(t, .1, .4), align='l', font=BEBAS)
        txt(c, 'WEBB TELESCOPE · 8 MARCH 2025 · ABOUT 60 M WIDE', 92, 162, 26, G1, ramp(t, .2, .5), align='l')
    return draw(img, fn)


def yr4_plot(t, d, mode='cloud', t_shrink=0.0):
    """Illustration: Earth, the Moon's orbit, where the Moon will be on 22 Dec 2032, and YR4's possible positions."""
    img = sky_f(5, .45) + (_nebula() if '_nebula' in globals() else 0)
    ex, ey = 560, 640; orb = 520
    img = globe(img, earth_tex(), ex, ey, 115, lon0=120, lat0=10, sun=(-.6, .35, .7), atm=(.35, .55, 1.0), atm_k=.8, amb=.03)
    mx, my = ex + orb * math.cos(math.radians(-24)), ey + orb * math.sin(math.radians(-24))
    img = f2u(img)
    def fn(c):
        c.set_source_rgba(.6, .75, 1, .35); c.set_line_width(2); c.set_dash([10, 10]); c.new_path(); c.arc(ex, ey, orb, 0, 2 * math.pi); c.stroke(); c.set_dash([])
        txt(c, 'EARTH', ex, ey + 160, 28, I1, .95); txt(c, "THE MOON'S ORBIT", ex - 330, ey - 420, 24, I1, .75)
    img = draw(img, fn)
    img = M.render(W, H, mx, my, 62, 0, 0, M.sun_phase(70, 10), bg=img, gain=1.4, earthshine=.1)
    rng = np.random.default_rng(5); N = 1600
    along = rng.normal(0, 1, N); across = rng.normal(0, 1, N)
    dirv = np.array([-0.42, -0.91]); perp = np.array([0.91, -0.42])
    s = 1.0 if mode == 'cloud' else max(0.0, 1 - eo((t - t_shrink) / 2.2))
    miss = np.array([mx, my]) + perp * 120
    if mode == 'cloud':
        sweep = eo(t / 2.0)
        pts = np.array([mx, my])[None] + (along[:, None] * 300 + (1 - sweep) * 500) * dirv[None] + across[:, None] * perp[None] * 70
    else:
        pts = miss[None] + (along[:, None] * dirv[None] * 300 + across[:, None] * perp[None] * 70) * s + (np.array([mx, my]) - miss)[None] * s
    ov = img.copy()
    for (x, y) in pts: cv2.circle(ov, (int(x), int(y)), 3, (70, 90, 255), -1, cv2.LINE_AA)
    img = cv2.addWeighted(ov, .85, img, .15, 0)
    if mode == 'miss' and s < 0.05:
        cv2.circle(img, (int(miss[0]), int(miss[1])), 7, (90, 110, 255), -1, cv2.LINE_AA); img = add_glow(img, miss[0], miss[1], 6, (255, 120, 90), .6)
    def fn2(c):
        if mode == 'cloud':
            pill(c, '4% CHANCE OF HITTING THE MOON (JUNE 2025)', 1350, 200, 32, R1, ramp(t, .8, 1.2))
            txt(c, 'RED DOTS: WHERE 2024 YR4 COULD BE ON 22 DEC 2032', 1350, 270, 24, W1, ramp(t, 1.2, 1.6))
        else:
            a = ramp(t, t_shrink + 2.0, t_shrink + 2.4)
            pill(c, 'IT MISSES · NASA, 5 MARCH 2026', 1350, 200, 34, (0.55, 1, 0.6), a)
            txt(c, 'PASSES ABOUT 21,200 KM FROM THE MOON', 1350, 270, 26, W1, a)
            txt(c, 'MEASURED WITH THE WEBB TELESCOPE, FEB 2026', 1350, 312, 22, (.85, .85, .88), a)
            if a > 0:
                c.set_source_rgba(.55, 1, .6, .8 * a); c.set_line_width(2); c.new_path(); c.move_to(mx, my); c.line_to(*miss); c.stroke()
                txt(c, '21,200 KM', (mx + miss[0]) / 2 + 80, (my + miss[1]) / 2, 22, (.55, 1, .6), a, align='l')
        txt(c, 'MOON', mx, my + 95, 24, W1, .9)
    img = draw(img, fn2)
    return kenburns(img, t, d, 1.0, 1.14, mx, my)


# ------------------------------------------------------------------ size comparisons, rebuilt as lit scenes
def _floor(img, gy, col=(.10, .10, .12)):
    yy = np.arange(H, dtype=np.float32)[:, None, None]
    g = np.clip((yy - gy) / (H - gy), 0, 1)
    floor = np.array(col, np.float32)[None, None] * (1.25 - .5 * g)
    return np.where(yy >= gy, floor, img)


def _shadow(img, cx, gy, rx, ry, k=.75):
    sh = np.zeros((H, W), np.float32); cv2.ellipse(sh, (int(cx), int(gy)), (int(rx), max(1, int(ry))), 0, 0, 360, 1.0, -1, cv2.LINE_AA)
    sh = cv2.GaussianBlur(sh, (0, 0), max(2, ry * .6)); return img * (1 - k * sh[..., None])


def _drop(t, t0=.15, dur=.55):
    """Falls in from above and settles with a small bounce: returns 0..1 height factor (1 = above, 0 = resting)."""
    u = (t - t0) / dur
    if u <= 0: return 1.0
    if u < 1: return 1 - u * u
    v = (u - 1) * 3.2
    return max(0.0, .07 * math.sin(min(v, 1) * math.pi)) if v < 1 else 0.0


def size_scene(t, d, kind='beachball', label='', sub='', t_in=0.0):
    t = t - t_in
    img = sky_f(9, .35); gy = 880
    img = _floor(img, gy)
    rock_alb, rock_b = rock_tex(3)
    sun = (-.75, .45, .5)
    if kind == 'beachball':
        r = 165; rx, bx = 720, 1220
        hgt = _drop(t) * 900
        img = _shadow(img, rx, gy, r * 1.05 * (1 - hgt / 1400), 18, .8 * (1 - hgt / 1000))
        hb = _drop(t, .35, .55) * 900
        img = _shadow(img, bx, gy, r * 1.05 * (1 - hb / 1400), 18, .8 * (1 - hb / 1000))
        img = globe(img, beach_tex(), bx, gy - r - hb, r, lon0=30, lat0=15, roll=-10, sun=sun, amb=.08, soft=.2)
        img = globe(img, rock_alb, rx, gy - r * .93 - hgt, r, lon0=40, lat0=10, sun=sun, amb=.05, bump=rock_b, bump_k=2.0, lumpy=.14, lseed=2)
        u8 = f2u(img)
        def fn(c):
            a = ramp(t, .9, 1.3)
            c.set_source_rgba(1, 1, 1, .85 * a); c.set_line_width(3); c.new_path()
            X = 960 + 15; c.move_to(X, gy - 2 * r); c.line_to(X, gy); c.stroke()
            for yy in (gy - 2 * r, gy): c.move_to(X - 14, yy); c.line_to(X + 14, yy); c.stroke()
            txt(c, '30 CM', X, gy - 2 * r - 22, 40, W1, a, font=BEBAS)
            txt(c, 'ROCK 1 · 40 KG', rx, gy + 70, 40, G1, a, font=BEBAS)
            txt(c, 'A BEACH BALL', bx, gy + 70, 36, W1, a, font=BEBAS)
            if label: txt(c, label, W / 2, 140, 54, G1, ramp(t, .1, .5), bold=True)
        return draw(u8, fn)
    if kind == 'building':
        ppm = 8.6; r = 30 * ppm; rx = 700; tx0, tw, th = 1120, 26 * ppm, 60 * ppm
        hgt = _drop(t, .2, .6) * 900
        img = _shadow(img, rx + 60, gy, r * 1.1, 22, .8 * (1 - hgt / 1000))
        img = _shadow(img, tx0 + tw / 2 + 50, gy, tw * .7, 16, .7)
        img = globe(img, rock_alb, rx, gy - r * .92 - hgt, r, lon0=200, lat0=20, sun=sun, amb=.05, bump=rock_b, bump_k=2.5, lumpy=.16, lseed=4)
        u8 = f2u(img)
        def fn(c):
            # a 20-storey tower block at night, lit windows
            c.new_path(); c.set_source_rgba(.07, .08, .1, 1); c.rectangle(tx0, gy - th, tw, th); c.fill()
            c.set_source_rgba(.2, .22, .26, 1); c.rectangle(tx0 - 4, gy - th - 6, tw + 8, 8); c.fill()
            rng = np.random.default_rng(4)
            for fl in range(20):
                for k in range(7):
                    if rng.random() < .62:
                        c.set_source_rgba(1, .82, .48, rng.uniform(.45, .9)); c.rectangle(tx0 + 14 + k * (tw - 24) / 7, gy - th + 10 + fl * th / 20, (tw - 24) / 7 * .55, th / 20 * .48); c.fill()
            a = ramp(t, 1.0, 1.4)
            c.set_source_rgba(1, 1, 1, .85 * a); c.set_line_width(3); X = tx0 + tw + 46
            c.new_path(); c.move_to(X, gy - th); c.line_to(X, gy); c.stroke()
            for yy in (gy - th, gy): c.move_to(X - 14, yy); c.line_to(X + 14, yy); c.stroke()
            txt(c, '60 M', X + 22, gy - th / 2, 44, W1, a, align='l', font=BEBAS)
            txt(c, '2024 YR4 · ABOUT 60 M', rx, gy + 70, 40, G1, a, font=BEBAS)
            txt(c, 'A 20-STOREY BUILDING', tx0 + tw / 2, gy + 70, 36, W1, a, font=BEBAS)
            if label: txt(c, label, W / 2, 140, 54, G1, ramp(t, .1, .5), bold=True)
        return draw(u8, fn)
    return compare(t, d, kind=kind, label=label, sub=sub)


# ------------------------------------------------------------------ rock 1: the speed, no air, the impact
def race(t, d, t0=0.9):
    """Two lanes, 25 km long, one real second: the rock crosses; the bullet moves 1 km."""
    img = sky_f(4, .3); u8 = f2u(img)
    L0, L1 = 200, 1720; lanes = (430, 650)
    el = min(max(t - t0, 0.0), 1.0)
    rx = L0 + (L1 - L0) * el; bx = L0 + (L1 - L0) * el / 25
    rock_alb, rock_b = rock_tex(3)
    def lanes_fn(c):
        for y in lanes:
            c.new_path(); c.set_source_rgba(1, 1, 1, .08); c.rectangle(L0 - 40, y - 60, L1 - L0 + 80, 120); c.fill()
            c.set_source_rgba(1, 1, 1, .35); c.set_line_width(2)
            for k in range(26):
                x = L0 + (L1 - L0) * k / 25; hh = 18 if k % 5 == 0 else 8
                c.move_to(x, y + 60); c.line_to(x, y + 60 - hh); c.stroke()
            for k in (0, 5, 10, 15, 20, 25): txt(c, f'{k} KM', L0 + (L1 - L0) * k / 25, y + 94, 20, (.8, .8, .85), .8)
        txt(c, 'ROCK 1 · 25 KM/S', L0 - 30, lanes[0] - 80, 34, G1, 1, align='l', font=BEBAS)
        txt(c, 'RIFLE BULLET · ABOUT 1 KM/S', L0 - 30, lanes[1] - 80, 34, W1, 1, align='l', font=BEBAS)
        txt(c, f'{el:0.2f} S', W / 2, 230, 80, W1, 1, font=BEBAS)
        txt(c, 'ONE SECOND OF REAL TIME', W / 2, 272, 24, (.85, .85, .9), .9)
        # bullet: brass body with a copper tip
        y = lanes[1]; c.new_path(); c.set_source_rgba(.85, .66, .3, 1); c.rectangle(bx - 46, y - 9, 34, 18); c.fill()
        c.set_source_rgba(.78, .45, .25, 1); c.move_to(bx - 12, y - 9); c.curve_to(bx + 4, y - 9, bx + 12, y - 3, bx + 14, y); c.curve_to(bx + 12, y + 3, bx + 4, y + 9, bx - 12, y + 9); c.close_path(); c.fill()
        if el >= 1.0:
            a = ramp(t, t0 + 1.1, t0 + 1.5)
            pill(c, '25 KM IN ONE SECOND', L1 - 120, lanes[0] - 120, 30, G1, a)
            pill(c, 'ONLY 1 KM', bx + 60, lanes[1] + 150, 28, W1, a)
    u8 = draw(u8, lanes_fn)
    f = u2f(u8)
    streak = 0 if (el <= 0 or el >= 1) else 70
    if streak:                               # motion blur of a solid rock (no glow, no trail)
        lay = np.zeros_like(f); lay = globe(lay, rock_alb, rx, lanes[0], 34, lon0=t * 900, sun=(-.6, .5, .6), amb=.06, lumpy=.12)
        m = np.zeros((H, W), np.float32); cv2.circle(m, (int(rx), lanes[0]), 34, 1.0, -1, cv2.LINE_AA)
        k = np.zeros((1, streak), np.float32); k[0, :] = 1 / streak
        y0_, y1_ = lanes[0] - 50, lanes[0] + 50
        lb = cv2.filter2D(lay[y0_:y1_], -1, k, anchor=(streak - 1, 0)); mb = cv2.filter2D(m[y0_:y1_], -1, k, anchor=(streak - 1, 0))
        f[y0_:y1_] = f[y0_:y1_] * (1 - mb[..., None]) + lb
    else:
        f = globe(f, rock_alb, rx, lanes[0], 34, lon0=t * 900, sun=(-.6, .5, .6), amb=.06, bump=rock_b, bump_k=1.5, lumpy=.12)
    out = f2u(f)
    if t > t0 + 1.0:                                       # after the race: a slow push toward the finish line
        out = kenburns(out, t - t0 - 1.0, 5.0, 1.0, 1.10, L1 - 80, lanes[0] + 60)
    return out


def no_air(t, d, thit=2.6):
    """Split screen: on Earth, air slows and burns a meteor; on the Moon, nothing does (real Earth and Moon maps)."""
    R = 2700; cy = H + R - 330
    left = sky_f(6, .5)[:, :W // 2].copy(); right = sky_f(7, .5)[:, W // 2:].copy()
    L = np.zeros((H, W, 3), np.float32); L[:, :W // 2] = left
    L = globe(L, earth_tex(), W // 4, cy, R, lon0=-160, lat0=-82, sun=(-.3, .55, .78), amb=.02, atm=(.35, .6, 1.0), atm_k=.8, soft=.05)
    yy, xx = np.mgrid[0:H, 0:W // 2].astype(np.float32); r = np.sqrt((xx - W // 4) ** 2 + (yy - cy) ** 2)
    air = np.exp(-np.clip(r - R, 0, None) / 55) * (r >= R - 1)
    L[:, :W // 2] += air[..., None] * np.array((.25, .5, 1.0), np.float32) * .42
    Rimg = M.render(W, H, 3 * W // 4, cy, R, 10, -12, M.sun_phase(55, 60), gain=0.95, earthshine=.05, bg=f2u(np.zeros((H, W, 3), np.float32)))
    Rf = u2f(Rimg); Rf[:, :W // 2] = 0; Rf[:, W // 2:] = np.where(Rf[:, W // 2:].sum(2, keepdims=True) > 0.002, Rf[:, W // 2:], right)
    img = L * (np.arange(W) < W // 2)[None, :, None] + Rf * (np.arange(W) >= W // 2)[None, :, None]
    u = min(max(t / thit, 0), 1)
    for side in (0, 1):
        x0 = side * W // 2; sx, sy = x0 + W // 2 - 140, 90; ex_, ey_ = x0 + W // 4 - 90, H - 330 - 4
        px, py = lerp(sx, ex_, u), lerp(sy, ey_, u)
        if side == 0:
            burn = max(0.0, (u - .45) / .55)              # reaches the air a little under half way
            if burn < .82:
                tl = min(1.0, burn * 1.4)
                for k in range(60):                        # glowing trail behind the head
                    q = k / 60; tx, ty = lerp(px, sx, q * tl * .6), lerp(py, sy, q * tl * .6)
                    img = TR.glow(img, tx, ty, 2.5 + 5 * (1 - q), (1.0, .7, .4), .22 * min(1, burn * 4) * (1 - q))
                img = TR.glow(img, px, py, 7 + 16 * min(burn * 2, 1), (1.0, .9, .7), 1.2 * min(1, burn * 4) + .15)
                if burn == 0: img = globe(img, rock_tex(3)[0], px, py, 16, lon0=t * 700, sun=(-.6, .5, .6), amb=.08)
            else:
                img = TR.glow(img, px, py, 14, (1.0, .7, .4), max(0, 1 - (burn - .82) / .18) * 1.0)
        else:
            if u < 1:
                img = globe(img, rock_tex(3)[0], px, py, 16, lon0=t * 700, sun=(-.6, .5, .6), amb=.08, lumpy=.15)
            else:
                k = math.exp(-(t - thit) * 3)
                img = TR.glow(img, ex_, ey_, 16, (1.0, .97, .9), 2.2 * k)
    u8 = f2u(img)
    def fn(c):
        c.new_path(); c.set_source_rgba(1, 1, 1, .5); c.set_line_width(2); c.move_to(W / 2, 0); c.line_to(W / 2, H); c.stroke()
        txt(c, 'EARTH', W / 4, 190, 72, I1, 1, font=BEBAS); txt(c, 'THE MOON', 3 * W / 4, 190, 72, (.92, .92, .92), 1, font=BEBAS)
        txt(c, 'AIR SLOWS IT AND BURNS IT UP', W / 4, 236, 28, W1, ramp(t, .9, 1.3))
        txt(c, 'NO AIR: IT HITS AT FULL SPEED', 3 * W / 4, 236, 28, G1, ramp(t, .9, 1.3))
    return draw(u8, fn)


R1_SCENE = dict(name='r1', S_near=30, S_far=300, seed=4)


@functools.lru_cache(2)
def _scene(name, S_near, S_far, seed):
    return TR.Scene(name, S_near, S_far, seed=seed)


@functools.lru_cache(2)
def _ejecta(Rf, seed, n, tau, g, hot):
    return TR.Ejecta(Rf, n=n, tau=tau, g=g, seed=seed, hot=hot)


def impact3d(t, d, thit=0.55, Rf=9.0, tnt=None, cam0=((0, -36, 9.5), 0, -15, 66), cam1=((0, -31, 8.2), 0, -13.5, 64),
             scene=R1_SCENE, earth_k=1.05, earth=(285, 32), flash_k=16.0, flash_d0=8.0, rock_r=0.3, speed=40.0, tag='ROCK 1 · 30 CM',
             melt=1.0, sun=None, sun_k=0.0, start=(-15.0, 7.0, 22.0)):
    """Illustration: a rock hits the Moon (night side lit by earthshine, or day side if sun is given). Slow motion.
    No glowing trail: there is no air."""
    sc = _scene(**scene)
    u = eio(t / max(d, 1e-3))
    (p0, y0, pt0, f0), (p1, y1, pt1, f1) = cam0, cam1
    pos = [lerp(a, b, u) for a, b in zip(p0, p1)]
    h = t - thit
    if 0 <= h < 0.7:
        sh = 0.35 * math.exp(-h * 5) * Rf / 9; pos[0] += sh * math.sin(h * 90); pos[2] += sh * math.cos(h * 77)
    cam = TR.Cam(pos, lerp(y0, y1, u), lerp(pt0, pt1, u), lerp(f0, f1, u))
    fk = 0.0
    if h >= 0: fk = flash_k * (math.exp(-h / 0.16) + .12 * math.exp(-h / 1.2))
    light = dict(earth=earth, earth_k=earth_k, earth_col=(.70, .78, .95), flash_P=(0, 0, 1.5 + Rf * .1, flash_d0), flash_k=fk)
    if sun is not None: light.update(sun=sun, sun_k=sun_k)
    crater = None
    if h > 0: crater = dict(Rf=Rf, R=Rf * (1 - math.exp(-h / 0.32)) ** .8, fresh=min(1, h / .6) * .9, rays=1.0, melt=melt * math.exp(-h / 1.1))
    ej = _ejecta(Rf, 5, 36000, 0.5, 12.0 * Rf / 9, 0.9)
    lc = (.30, .30, .32) if sun is not None else (.16, .17, .2)
    S0 = np.array(start, float); travel = np.linalg.norm(S0) / speed
    def rock_pos(hh):                                      # hh < 0: before the hit
        q = max(0.0, 1 + hh / travel); return S0 * (1 - q) + np.array([0, 0, rock_r]) * q
    def parts(img, cam):
        if h > 0: img = ej.draw(img, cam, h, light=lc, flash=min(1, fk / flash_k) if flash_k else 0)
        return img
    def extra(img, cam):
        if -travel <= h < 0:                               # the rock coming in, no trail
            P = rock_pos(h); x, y, _ = cam.project(P[None]); x2, y2, _ = cam.project(rock_pos(h - 1 / 30)[None])
            img = TR.rock(img, cam, P, rock_r * 1.4, lit=(.62, .62, .68) if sun is None else (.75, .72, .68),
                          blur=(float(x[0] - x2[0]) * .25, float(y[0] - y2[0]) * .25))
        if h >= 0:
            x, y, z = cam.project(np.array([[0, 0, 1.0]]))
            k = math.exp(-h / 0.12)
            img = TR.glow(img, float(x[0]), float(y[0]), 22, (1.0, .97, .9), 3.5 * k)
            pl = math.exp(-h / .7) * min(1, h / .05)       # vapour plume rising
            x2, y2, _ = cam.project(np.array([[0, 0, Rf * (.3 + 1.2 * min(h, 1.2))]]))
            img = TR.glow(img, float(x2[0]), float(y2[0]), 40 + 60 * min(h, 1), (1.0, .6, .25), .6 * pl)
        return img
    img = sc.render(cam, light, crater=crater, particles=parts, stars=stars(), exposure=1.0, extra=extra)
    def fn(c):
        if tag and -travel <= h < 0:
            x, y, z = cam.project(rock_pos(h)[None])
            pill(c, tag, float(x[0]) + 150, float(y[0]) - 40, 26, G1, 1.0)
        if tnt is not None:
            a = ramp(t, tnt, tnt + .4); n = 5; bw = 92
            for k in range(n):
                bx, by = W / 2 - n * (bw + 12) / 2 + k * (bw + 12), 720 - 30 * eo((t - tnt - k * .08) / .3)
                c.new_path(); c.set_source_rgba(.72, .18, .13, a); c.rectangle(bx, by, bw, 76); c.fill()
                c.set_source_rgba(1, .9, .7, a); c.set_line_width(2.5); c.rectangle(bx, by, bw, 76); c.stroke()
                txt(c, 'TNT', bx + bw / 2, by + 34, 28, (1, .95, .85), a, bold=True); txt(c, '1 TONNE', bx + bw / 2, by + 62, 18, (1, .95, .85), a)
    return draw(img, fn)


# ------------------------------------------------------------------ rock 1: the crater and the 300 real flashes
def lro_pair(t, d):
    img = real_still(t, d, ['March_17_crater_before.png', 'March_17_crater_after.png'], 'LRO before / after photos')
    def fn(c):
        a = ramp(t, 2.0, 2.4)
        txt(c, 'A NEW CRATER · 18 M WIDE', 160 + 840 + 380, 150 + 760 + 60, 40, G1, a, font=BEBAS)
        txt(c, 'NOT THERE BEFORE', 160 + 380, 150 + 760 + 60, 34, W1, ramp(t, .6, 1.0), font=BEBAS)
    return draw(img, fn)


@functools.lru_cache(1)
def flash_list():
    p = os.path.join(HERE, 'flash_locations_2005_2014.json')
    import json
    d = json.load(open(p))['flashes']
    d.sort(key=lambda r: (r['date'], r['time']))
    return d


def flash_map(t, d, tpop=0.3, tend=None):
    """NASA's 300 measured flash positions, 2005-2014, on our globe, in the order they were seen."""
    tend = tend or d * .82
    fl = flash_list(); n = len(fl)
    R = 430; cx, cy = 860, 560
    img = M.render(W, H, cx, cy, R, 0, 0, M.sun_phase(0), earthshine=0, gain=0.72, bg=stars())
    img = (img.astype(np.float32) * .8).astype(np.uint8)
    k = int(n * min(max((t - tpop) / (tend - tpop), 0), 1) ** 1.25)
    ov = np.zeros((H, W, 3), np.float32)
    for i, r in enumerate(fl[:k]):
        x, y, vis = M.project(r['lon'], r['lat'], cx, cy, R)
        age = (k - i) / max(n / (tend - tpop), 1) if k < n else 9
        cv2.circle(ov, (int(x), int(y)), 3, (180, 225, 255), -1, cv2.LINE_AA)
        if i >= k - 6: ov = TR.glow(ov, x, y, 5, (.85, .95, 1.0), .6)
    img = cv2.add(img, np.clip(ov * 255 / 255, 0, 255).astype(np.uint8))
    yr = fl[min(max(k - 1, 0), n - 1)]['date'][:4] if k else '2005'
    big = next(i for i, r in enumerate(fl) if r['date'] == '2013-Mar-17' and r['lat'] > 20)
    def fn(c):
        txt(c, f'{k}', 1560, 380, 150, G1, 1, font=BEBAS)
        txt(c, 'IMPACT FLASHES', 1560, 430, 34, W1, 1, font=BEBAS)
        txt(c, f'2005 – {yr}', 1560, 480, 30, (.85, .85, .9), 1)
        txt(c, "REAL POSITIONS · NASA'S LUNAR IMPACT MONITORING", 1560, 700, 20, (.85, .85, .9), .9)
        if k > big:
            r = fl[big]; x, y, _ = M.project(r['lon'], r['lat'], cx, cy, R)
            a = ramp(t, tpop + (tend - tpop) * (big / n) ** .8, tpop + (tend - tpop) * (big / n) ** .8 + .3)
            ring(c, x, y, 26, a, lw=3); txt(c, 'OUR FLASH · 2013', x, y - 38, 22, G1, a)
    return draw(img, fn)


def daily_hits(t, d, rock_at=None):
    """Our Moon is hit every day: tiny sparks across the globe; then a much bigger rock drifts in front."""
    R = 380; rock_at = rock_at if rock_at is not None else d * .55
    img = moon(t, d, R0=360, R1=390, phase=20, tilt=5, gain=1.15)
    rng = np.random.default_rng(int(t * 30) // 2)
    for _ in range(rng.poisson(3.0)):
        v = rng.normal(size=3); v[2] = abs(v[2]) + .2; v /= np.linalg.norm(v)
        img = add_glow(img, 960 + v[0] * 370, 540 - v[1] * 370, 3.4, k=1.6)
    if t > rock_at:
        u = eo((t - rock_at) / (d - rock_at))
        f = u2f(img); alb, b = rock_tex(8, (.45, .43, .41))
        f = globe(f, alb, lerp(2300, 1420, u), lerp(-120, 300, u), 300, lon0=t * 8, lat0=10, sun=(-.85, .2, .5), amb=.01, bump=b, bump_k=7.0, soft=.05, lumpy=.18, lseed=7)
        img = f2u(f)
    def fn(c):
        txt(c, 'HIT EVERY DAY · MOSTLY BY DUST AND PEBBLES', W / 2, 980, 30, W1, ramp(t, .4, .8) * (1 - ramp(t, rock_at - .3, rock_at)))
    return draw(img, fn)


# ------------------------------------------------------------------ Theia, rebuilt: two molten worlds, a debris disk, a Moon in hours
def theia(t, d, start=0.0, quick=False, stage='hit', label_young=False, clock=False):
    T = t + start
    img = sky_f(7, .5)
    ex, ey, ER = 860, 600, 300; TR_ = ER * .53
    sun = (-.8, .35, .5)
    hit_t = 3.0; h = T - hit_t
    ealb, eem = magma_tex(11, 'earth'); talb, tem = magma_tex(21, 'theia')
    heat = 0.25 + (min(1.0, max(0.0, h) / 1.5) * 1.6 if h > 0 else 0)
    # Theia approaches from the upper right on a grazing path
    if h < 0.5:
        u = eio(min(T / hit_t, 1)) if h < 0 else 1
        tx = lerp(1860, ex + (ER + TR_) * .80, u); ty = lerp(150, ey - (ER + TR_) * .55, u)
        if h > 0:                                         # merges into the limb
            q = h / .5; tx = lerp(tx, ex + ER * .62, q); ty = lerp(ty, ey - ER * .42, q)
        if h < 0 or h < .5:
            img = globe(img, talb, tx, ty, TR_ * (1 - .5 * max(0, h) / .5), lon0=T * 10, sun=sun, amb=.02, emis=tem, emis_k=.25 + max(0, h) * 2, soft=.08)
    img = globe(img, ealb, ex, ey, ER, lon0=-T * 4, lat0=8, sun=sun, amb=.02, emis=eem, emis_k=heat, soft=.08)
    if h > 0:
        # impact plume and the flung debris (a spiral arm that winds into a disk)
        cpx, cpy = ex + ER * .62, ey - ER * .42
        img = TR.glow(img, cpx, cpy, 60 + 90 * min(h, 1.5), (1.0, .8, .5), 3.0 * math.exp(-h / .6))
        rng = np.random.default_rng(2); N = 9000
        th0 = math.atan2(-(cpy - ey), cpx - ex)
        s = rng.uniform(0, 1, N); r_fin = ER * (1.25 + 1.9 * s ** .7)
        ang0 = th0 + rng.normal(0, .25, N) - s * 1.2
        grow = np.clip(h / 2.5 - rng.uniform(0, .3, N), 0, 1)
        rr = ER * 1.0 + (r_fin - ER) * (1 - (1 - grow) ** 3)
        omega = 0.35 * (ER * 2 / rr) ** 1.5
        ang = ang0 + omega * np.clip(h - .2, 0, None) * 1.6
        tilt = .30
        gather = min(1.0, max(0.0, (h - 3.0) / 4.0))
        moon_r, moon_a = ER * 2.35, th0 + .35 * 1.6 * 4.5 + min(h, 7.0) * .12
        mpx, mpy = ex + moon_r * math.cos(moon_a), ey - moon_r * math.sin(moon_a) * tilt
        px = ex + rr * np.cos(ang); py = ey - rr * np.sin(ang) * tilt
        w = (gather * rng.uniform(.5, 1, N)) ** .8
        px, py = px * (1 - w) + mpx * w, py * (1 - w) + mpy * w
        behind = np.sin(ang) > 0                              # far half of the disk is hidden by the Earth
        dE = np.sqrt((px - ex) ** 2 + (py - ey) ** 2) < ER * .98
        vis = ~(behind & dE)
        cool = np.clip(1 - h / 7, .15, 1)
        col = np.array((1.0, .5, .15), np.float32) * cool + np.array((.35, .3, .28), np.float32) * (1 - cool)
        buf = np.zeros((H // 2, W // 2, 3), np.float32)
        xi = np.clip((px[vis] / 2).astype(int), 0, W // 2 - 1); yi = np.clip((py[vis] / 2).astype(int), 0, H // 2 - 1)
        b = rng.uniform(.3, 1, N)[vis] * np.clip(h / .4, 0, 1) * (1 - .6 * gather)
        for k_ in range(3): np.add.at(buf[..., k_], (yi, xi), col[k_] * b * .55)
        buf = cv2.GaussianBlur(buf, (0, 0), .8) + cv2.GaussianBlur(buf, (0, 0), 4) * .6
        img = img + cv2.resize(buf, (W, H))
        if gather > .35:                                   # the new Moon gathers, glowing, then cools
            k = min(1, (gather - .35) / .65)
            img = globe(img, magma_tex(31, 'theia')[0] * .7 + .1, mpx, mpy, 18 + 52 * k, lon0=T * 20, sun=sun, amb=.03,
                        emis=magma_tex(31, 'theia')[1], emis_k=1.6 * (1 - .6 * k), soft=.1)
            img = TR.glow(img, mpx, mpy, 30 + 40 * k, (1.0, .55, .25), .35 * (1 - .5 * k))
    u8 = f2u(img)
    def fn(c):
        if h < 0:
            a = ramp(T, .4, .9) * (1 - ramp(T, 2.4, 2.8))
            txt(c, 'THE YOUNG EARTH', ex, ey + ER + 60, 34, W1, a, font=BEBAS)
            txt(c, 'THEIA · ABOUT THE SIZE OF MARS', 1500, 120, 34, G1, a, font=BEBAS)
        if clock and h > 2.5:
            hrs = min(5, int((h - 2.5) / 1.1) + 1)
            txt(c, f'+{hrs} HOUR{"S" if hrs > 1 else ""}', 1660, 140, 64, G1, ramp(T, hit_t + 2.5, hit_t + 2.9), font=BEBAS)
            txt(c, 'ONE SIMULATION', 1660, 182, 24, W1, ramp(T, hit_t + 2.5, hit_t + 2.9))
    return draw(u8, fn)


# ------------------------------------------------------------------ the six-rock teaser (replaces the six empty circles)
TEASE = [('impact3d', dict(), 0.9, '30 CM'), ('roof', dict(kind='east', flash=[0.0, 3.0], meteors=6.0), 0.4, '60 M'),
         ('impact3d', dict(), 1.6, '2 KM'), ('tycho_rays', dict(), 0.3, '6 KM'),
         ('far_scar', dict(), 0.3, '260 KM'), ('theia', dict(), 3.4, 'A PLANET')]


def tycho_rays(t, d, R=1100):
    """Our globe at full Moon, zoomed toward Tycho: its real rays (NASA's colour map) pulse brighter."""
    cx, cy = 960, 540
    lon0, lat0 = TYCHO[0] * .9, TYCHO[1] * .9
    img = M.render(W, H, cx, cy, R, lon0, lat0, M.sun_phase(5, 0), gain=0.92, bg=stars())
    x, y, _ = M.project(*TYCHO, cx, cy, R, lon0, lat0)
    return add_glow(img, x, y, 20, (255, 250, 235), .12 + .1 * math.sin(t * 6))


def far_scar(t, d):
    """Placeholder until rock 5 is rebuilt: the far side of our globe."""
    return moon(t, d, R0=420, R1=440, lon0=180, lat0=-20, phase=0, gain=0.95)


def teaser(t, d):
    n = len(TEASE); seg = d / n; k = min(int(t / seg), n - 1); tl = t - k * seg
    fn, args, toff, size = TEASE[k]
    if fn == 'impact3d' and k == 2:
        img = impact3d(toff + tl, 2.0, thit=0.6, tag='', sun=(250, 20), sun_k=1.1, earth_k=.08, flash_k=4.0, melt=.5,
                       cam0=((0, -40, 13), 15, -18, 70), cam1=((0, -38, 12.5), 15, -18, 68))
    else:
        img = globals()[fn](toff + tl, max(seg, 2.0) + toff, **args)
    if tl < 0.06: img = cv2.addWeighted(img, .4, np.full_like(img, 255), .6, 0)
    def f(c):
        txt(c, f'{k + 1}', 110, 190, 150, G1, 1, align='l', font=BEBAS)
        txt(c, size, 112, 240, 40, W1, 1, align='l', font=BEBAS)
        for j in range(n):
            c.new_path(); c.set_source_rgba(1, .84, .59, .95 if j <= k else .25); c.arc(W / 2 - (n - 1) * 30 + j * 60, 1000, 11, 0, 2 * math.pi); c.fill()
    return draw(img, f)
