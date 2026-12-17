# v3 opening: a 9 s teaser of the film's best moments, then the real flash shown as proof (small, framed).
# exec'd into the plugins namespace (like v2.py / v2b.py).


def orbit_swing(t, d, hit=0.35):
    """Illustration: Earth, the Moon on its orbit ring; a rock hits and the Moon swings inward; a big '?'."""
    f = u2f(stars(5)) * .8
    ex, ey, ER = 640, 560, 125
    f = globe(f, earth_tex(), ex, ey, ER, lon0=-40 + t * 6, lat0=10, sun=(-.6, .3, .7), amb=.04, soft=.08)
    a0, b0 = 640, 250                                     # orbit ellipse (exaggerated scale)
    h = t - hit; shrink = .70
    def pos(tt):
        hh = tt - hit
        k = 1 - (1 - shrink) * eo(max(0.0, hh) / 1.6)
        ang = math.radians(-20) + tt * .55
        return ex + a0 * k * math.cos(ang), ey - b0 * k * math.sin(ang)
    mx, my = pos(t)
    f = globe(f, M.texture()[0], mx, my, 46, lon0=t * 8, sun=(-.6, .3, .7), amb=.05, soft=.1)
    if h > 0: f = TR.glow(f, mx + 30, my - 20, 20 + 40 * min(h, .4), (1.0, .85, .6), 2.5 * math.exp(-h / .25))
    u8 = f2u(f)
    def fn(c):
        c.set_line_width(2); c.set_source_rgba(.59, .84, 1.0, .35); c.set_dash([8, 10])
        c.save(); c.translate(ex, ey); c.scale(a0, b0); c.new_path(); c.arc(0, 0, 1, 0, 2 * math.pi); c.restore(); c.stroke()
        c.set_dash([])
        if h > 0:
            for k in range(1, 9):                         # the Moon's path after the push, fading behind it
                px, py = pos(t - k * .12)
                c.new_path(); c.set_source_rgba(1, .84, .59, .5 * (1 - k / 9)); c.arc(px, py, 5, 0, 2 * math.pi); c.fill()
        txt(c, '?', 1480, 560, 420, G1, ramp(t, hit + .5, hit + .9), font=BEBAS)
        txt(c, 'CLOSER?', 1480, 830, 52, W1, ramp(t, hit + .9, hit + 1.2), font=BEBAS)
        txt(c, 'FARTHER?', 1480, 890, 52, W1, ramp(t, hit + 1.2, hit + 1.5), font=BEBAS)
    return draw(u8, fn)


def newborn_moon(t, d):
    """Illustration: 4.5 billion years ago, the molten newborn Moon hangs huge over the young Earth."""
    yy = np.arange(H, dtype=np.float32)[:, None, None]
    f = u2f(stars(9)) * .6 + np.clip((yy - 300) / 700, 0, 1) ** 1.6 * np.array((.35, .12, .05), np.float32)[None]
    z = lerp(1.0, 1.06, eio(t / max(d, 1e-3)))
    mx, my, mR = 1150, 430, 360 * z
    alb, em = magma_tex(31, 'theia')
    f = globe(f, alb * .75 + .08, mx, my, mR, lon0=t * 6, sun=(-.75, .25, .6), amb=.04, emis=em, emis_k=.9, soft=.06)
    f = TR.glow(f, mx, my, mR * 1.15, (1.0, .45, .2), .18)
    u8 = f2u(f)
    def fn(c):
        gy = 860; rng = np.random.default_rng(4)
        c.new_path(); c.move_to(0, H); c.line_to(0, gy)
        for x in range(0, W + 40, 40): c.line_to(x, gy - 50 * math.sin(x / 230) - 25 * math.sin(x / 71 + 1) - rng.uniform(0, 18))
        c.line_to(W, H); c.close_path(); c.set_source_rgb(.035, .03, .03); c.fill()
        for _ in range(14):                               # lava cracks
            x = rng.uniform(0, W); y = rng.uniform(gy + 30, H - 20); c.new_path(); c.move_to(x, y)
            for _ in range(4): x += rng.uniform(30, 90); y += rng.uniform(-12, 12); c.line_to(x, y)
            c.set_line_width(rng.uniform(1.5, 3.5)); c.set_source_rgba(1, .45 + rng.uniform(0, .25), .1, .85); c.stroke()
        txt(c, '4.5 BILLION YEARS AGO', 90, 110, 54, G1, ramp(t, .2, .5), align='l', font=BEBAS)
    return draw(u8, fn)


TEASE3 = [  # (shot, local start, length)
    (lambda tl: far_hit(tl + .62, 2.0, thit=1.0), 1.4),
    (lambda tl: roof(tl, 2.0, kind='east', mx=1060, my=400, mR=175, phase=0, newcrater=-0.4, storm=0.0, meteors=8.0), 1.1),
    (lambda tl: impact3d(tl + .35, 2.0, thit=.55), 1.2),
    (lambda tl: orbit_swing(tl, 2.5), 2.5),
    (lambda tl: theia(tl, 2.0, start=2.7), 1.4),
    (lambda tl: newborn_moon(tl, 1.7), 1.7),
]


def teaser3(t, d=None):
    s = 0.0
    for fn, ln in TEASE3:
        if t < s + ln:
            tl = t - s; img = fn(tl)
            if tl < 0.06 and s > 0: img = cv2.addWeighted(img, .4, np.full_like(img, 255), .6, 0)
            return img
        s += ln
    return np.zeros((H, W, 3), np.uint8)


def real_flash_open(t, d, inset_at=1.0, night=False):
    """A sharp full Moon (our globe, NASA colour map), the 2013 flash site ringed; NASA's real clip as a small framed window."""
    cx, cy, R = 600, 560, 400
    img = M.render(W, H, cx, cy, R, -10, 8, M.sun_phase(118 if night else 12, -5 if night else 0), earthshine=.26 if night else .05, gain=1.35 if night else 1.12, bg=stars())
    x, y, _ = M.project(*FLASH_SITE, cx, cy, R, -10, 8)
    pulse = .5 + .5 * math.sin(t * 6)
    img = add_glow(img, x, y, 7 + 3 * pulse, (255, 252, 240), .9)
    fr = tel_frames(); ins = None
    if fr is not None and t >= inset_at:
        vt = 0.5 + (t - inset_at) / 3; i = min(int(vt * 10), len(fr) - 1)
        iw, ih = 640, 360
        ins = cv2.resize(fr[i], (iw, ih), interpolation=cv2.INTER_AREA)
        fx, fy = (FLASH_XY[0] - TEL[0]) / (TEL[2] - TEL[0]) * iw, (FLASH_XY[1] - TEL[1]) / (TEL[3] - TEL[1]) * ih
        br = max(0.0, min(1.0, (vt - .55) / .05)) * (1 if vt < 1.45 else max(0.0, 1 - (vt - 1.45) / 1.2))
        ins = add_glow(ins, fx, fy, 6, (255, 252, 240), .8 * br)
        a = ramp(t, inset_at, inset_at + .35); X0, Y0 = 1180, 300
        roi = img[Y0:Y0 + ih, X0:X0 + iw]
        img[Y0:Y0 + ih, X0:X0 + iw] = cv2.addWeighted(roi, 1 - a, ins, a, 0)
    def fn(c):
        ring(c, x, y, 46 + 8 * pulse, ramp(t, .1, .4), lw=5)
        txt(c, "THE MOON'S NIGHT SIDE" if night else 'MARE IMBRIUM', x, y + 92, 26, W1, ramp(t, .3, .6) * .9)
        if ins is not None:
            a = ramp(t, inset_at, inset_at + .35); X0, Y0 = 1180, 300
            c.set_source_rgba(1, .84, .59, a); c.set_line_width(3); c.rectangle(X0 - 2, Y0 - 2, 644, 364); c.stroke()
            c.set_source_rgba(1, .84, .59, .6 * a); c.set_line_width(2); c.set_dash([6, 8])
            c.move_to(x + 40, y - 10); c.line_to(X0 - 4, Y0 + 180); c.stroke(); c.set_dash([])
            txt(c, 'REAL NASA FOOTAGE', X0, Y0 - 56, 48, W1, a, align='l', font=BEBAS)
            txt(c, 'TELESCOPE VIEW · 17 MARCH 2013 · SLOWED 3×', X0 + 2, Y0 - 20, 24, G1, a, align='l')
            if night:
                el = max(0.0, min(0.5 + (t - inset_at) / 3 - 0.6, 1.0))
                txt(c, f'{el:0.1f} S', X0 + 320, Y0 + 430, 72, G1, a, font=BEBAS)
                txt(c, 'A NEW STAR, FOR ONE SECOND', X0 + 320, Y0 + 475, 28, W1, ramp(t, inset_at + 1.0, inset_at + 1.4))
    return draw(img, fn)


def open3(t, d=None):
    T0 = sum(l for _, l in TEASE3)
    if t < T0: return teaser3(t)
    if t < T0 + .3: return np.zeros((H, W, 3), np.uint8)
    return real_flash_open(t - T0 - .3, 5.0)


# ------------------------------------------------------------------ v3 motion upgrades (camera moves, shake, debris, trails)
def shake(img, t, t0, amp=18.0, decay=4.0):
    """Camera shake that starts at t0 and dies away."""
    h = t - t0
    if h < 0 or amp <= 0: return img
    k = amp * math.exp(-h * decay)
    if k < .4: return img
    dx = k * math.sin(h * 71) + k * .5 * math.sin(h * 37 + 1); dy = k * math.cos(h * 59) * .8
    z = 1.0 + .012 * k / amp
    return cv2.warpAffine(img, np.float32([[z, 0, (1 - z) * W / 2 + dx], [0, z, (1 - z) * H / 2 + dy]]), (W, H),
                          flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def _spray(f, ox, oy, nx, ny, h, n=2600, speed=900.0, spread=.9, seed=5, size=2):
    """Debris thrown out from (ox, oy) around direction (nx, ny): hot, then cooling to grey, fading. Additive, half size."""
    if h <= 0: return f
    rng = np.random.default_rng(seed)
    base = math.atan2(ny, nx); ang = base + rng.normal(0, spread, n)
    v = speed * rng.uniform(.25, 1, n) ** 1.5
    px = ox + np.cos(ang) * v * h; py = oy + np.sin(ang) * v * h
    life = rng.uniform(.8, 2.2, n); a = np.clip(1 - h / life, 0, 1) * np.clip(h / .05, 0, 1)
    ok = (px > 0) & (px < W) & (py > 0) & (py < H) & (a > 0)
    hot = np.clip(1 - h / .9, 0, 1)
    col = np.array((1.0, .62, .25), np.float32) * hot + np.array((.55, .52, .5), np.float32) * (1 - hot)
    buf = np.zeros((H // 2, W // 2, 3), np.float32)
    xi = (px[ok] / 2).astype(int); yi = (py[ok] / 2).astype(int); b = a[ok] * rng.uniform(.4, 1, n)[ok]
    for k in range(3): np.add.at(buf[..., k], (yi, xi), col[k] * b * .9)
    buf = cv2.GaussianBlur(buf, (0, 0), .7 * size) + cv2.GaussianBlur(buf, (0, 0), 5) * .5
    return f + cv2.resize(buf, (W, H))


# (start x, y, end x, y, radius, start time, flight time, texture seed, tone): ends lie on or near the Moon
def _six():
    """Six rocks of rising size, from every side, closing on the Moon (centre 900, 600; radius 430) without touching it."""
    out = []
    for ang, r, t0, dur, seed, tone, far in [(-36, 24, -.3, 4.0, 11, (.5, .48, .45), 820), (8, 30, -.2, 4.2, 12, (.55, .52, .48), 880),
                                              (44, 36, -.4, 4.4, 13, (.47, .45, .42), 760), (100, 26, -.2, 4.0, 14, (.5, .47, .44), 560),
                                              (-125, 32, -.5, 4.4, 15, (.52, .49, .46), 640), (-12, 74, -.6, 5.5, 66, (.55, .3, .2), 980)]:
        a = math.radians(ang); near = 430 + r + 70
        out.append((900 + far * math.cos(a), 600 + far * math.sin(a), 900 + near * math.cos(a), 600 + near * math.sin(a), r, t0, dur, seed, tone))
    return out


SIX_ROCKS = _six()


def hit_space(t, d, thit=0.45):
    """Teaser shot 1: a rock streaks in and slams into the Moon; flash, debris fountain, shock rings, camera shake."""
    cx, cy, R = 900, 600, 430; lon0, lat0 = lerp(-178, -172, t / 2), -30
    img = M.render(W, H, cx, cy, R, lon0, lat0, M.sun_phase(55, 20), gain=.85, bg=stars(), tex=moon_no_basin())
    f = u2f(img); h = t - thit
    SITE = (-128.0, -8.0)
    sx, sy, _ = M.project(*SITE, cx, cy, R, lon0, lat0)
    nx, ny = sx - cx, sy - cy; nn = math.hypot(nx, ny) or 1; nx, ny = nx / nn, ny / nn
    def rpos(tt): u = eo(min(max(tt, 0) / thit, 1) * .55 + .45); return lerp(2300, sx + 12, u), lerp(-380, sy - 10, u)
    # v3.4: "Six rocks are about to hit our Moon": six rocks of rising size streak in from every side
    for (x0, y0, x1, y1, r, t0, dur, seed, tone) in SIX_ROCKS:
        u = (t - t0) / dur
        if 0 < u < 1.0:
            rx_, ry_ = lerp(x0, x1, eo(u) * .9 + u * .1), lerp(y0, y1, eo(u) * .9 + u * .1)
            f = globe(f, rock_tex(seed, tone)[0], rx_, ry_, r, lon0=t * 70 + seed * 40, sun=(-.6, .5, .6), amb=.03, lumpy=.15)
            if seed == 66: f = TR.glow(f, rx_, ry_, r * 1.4, (1.0, .45, .2), .2)
    if h < 0:
        rx, ry = rpos(t)
        f = globe(f, rock_tex(5, (.4, .38, .36))[0], rx, ry, 34, lon0=t * 60, sun=(-.6, .5, .6), amb=.03, lumpy=.15)
    else:
        f = TR.glow(f, sx, sy, 40 + 90 * min(h, 1), (1.0, .85, .6), 2.2 * math.exp(-h / .25) + .25 * math.exp(-h / 2))
        for _ in range(2): f = _spray(f, sx, sy, nx, ny, h, n=6000, speed=650, spread=.55, size=1.8)
        f = _spray(f, sx, sy, nx, ny, h, n=2500, speed=260, spread=1.4, seed=9, size=1.4)
    u8 = f2u(f)
    def fn(c):
        for (x0, y0, x1, y1, r, t0, dur, seed, tone) in SIX_ROCKS:   # streaks behind the six
            for k in range(1, 9):
                ua, ub = (t - k * .03 - t0) / dur, (t - (k - 1) * .03 - t0) / dur
                if not (0 < ua < 1 and 0 < ub < 1): continue
                pa = lerp(x0, x1, eo(ua) * .9 + ua * .1), lerp(y0, y1, eo(ua) * .9 + ua * .1)
                pb = lerp(x0, x1, eo(ub) * .9 + ub * .1), lerp(y0, y1, eo(ub) * .9 + ub * .1)
                c.set_source_rgba(.85, .9, 1, .35 * (1 - k / 9)); c.set_line_width(r * .8 * (1 - k / 11))
                c.set_line_cap(cairo.LINE_CAP_ROUND); c.move_to(*pa); c.line_to(*pb); c.stroke()
        if h < 0:                                       # motion streak behind the rock
            for k in range(1, 10):
                x0, y0 = rpos(t - k * .025); x1, y1 = rpos(t - (k - 1) * .025)
                c.set_source_rgba(.85, .9, 1, .45 * (1 - k / 10)); c.set_line_width(30 * (1 - k / 12))
                c.set_line_cap(cairo.LINE_CAP_ROUND); c.move_to(x0, y0); c.line_to(x1, y1); c.stroke()
        else:
            for k in range(3):
                age = h - k * .18
                if age > 0: small_circle(c, SITE[0], SITE[1], min(40, age * 40), cx, cy, R, lon0, lat0, a=max(0, 1 - age / 1.4) * .9, col=(1, .78, .45), lw=6 - k * 1.5)
    out = draw(u8, fn)
    out = kenburns(out, t, d, 1.0, 1.10, sx, sy)
    return shake(out, t, thit, amp=26)


def orbit_swing2(t, d, hit=0.55):
    """Teaser shot 4: a rock streaks across and hits the Moon; it is shoved onto a new, smaller orbit (old one left as a ghost)."""
    f = u2f(stars(5)) * .8 + _nebula()
    ex, ey, ER = 760, 560, 190
    f = globe(f, earth_tex(), ex, ey, ER, lon0=-40 + t * 6, lat0=10, sun=(-.6, .3, .7), amb=.04, soft=.08)
    a0, b0 = 700, 300; shrink = .68; h = t - hit
    def kk(tt): return 1 - (1 - shrink) * eo(max(0.0, tt - hit) / 1.3)
    def pos(tt):
        ang = math.radians(-35) + tt * .5; k = kk(tt)
        return ex + a0 * k * math.cos(ang), ey - b0 * k * math.sin(ang)
    mx, my = pos(t)
    def rpos(tt): u = eo(min(max(tt, 0) / hit, 1)); hx, hy = pos(hit); return lerp(1950, hx + 30, u), lerp(-120, hy - 20, u)
    if h < 0:
        rx, ry = rpos(t); f = globe(f, rock_tex(5, (.4, .38, .36))[0], rx, ry, 16, lon0=t * 80, sun=(-.6, .3, .7), amb=.04)
    f = globe(f, M.texture()[0], mx, my, 72, lon0=t * 8, sun=(-.6, .3, .7), amb=.05, soft=.1)
    if h > 0:
        f = TR.glow(f, mx + 28, my - 18, 25 + 50 * min(h, .4), (1.0, .85, .6), 3.0 * math.exp(-h / .22))
        f = _spray(f, mx + 30, my - 20, 1, -.6, h, n=700, speed=380, spread=.8, seed=8, size=1.2)
    u8 = f2u(f)
    def ell(c, k, col, a, lw, dash=None, prog=1.0):
        c.save(); c.translate(ex, ey); c.scale(a0 * k, b0 * k); c.new_path(); c.arc(0, 0, 1, 0, 2 * math.pi * prog); c.restore()
        c.set_source_rgba(*col, a); c.set_line_width(lw); c.set_dash(dash or []); c.stroke(); c.set_dash([])
    def fn(c):
        ell(c, 1.0, (.59, .84, 1.0), .45 if h < 0 else .25, 2, [8, 10])
        if h > 0: ell(c, shrink, G1, .8 * ramp(t, hit + .6, hit + 1.0), 3, None, prog=eo((t - hit - .6) / .8))
        if h < 0:
            for k in range(1, 9):
                x0, y0 = rpos(t - k * .03); x1, y1 = rpos(t - (k - 1) * .03)
                c.set_source_rgba(.85, .9, 1, .3 * (1 - k / 9)); c.set_line_width(12 * (1 - k / 11)); c.set_line_cap(cairo.LINE_CAP_ROUND)
                c.move_to(x0, y0); c.line_to(x1, y1); c.stroke()
        else:
            for k in range(1, 12):
                px, py = pos(t - k * .1)
                c.new_path(); c.set_source_rgba(1, .84, .59, .55 * (1 - k / 12)); c.arc(px, py, 6, 0, 2 * math.pi); c.fill()
        s = 1 + .25 * math.exp(-max(0, t - hit - .8) * 6) * (t > hit + .8)
        txt(c, '?', 1730, 560, 380 * s, G1, ramp(t, hit + .8, hit + 1.0), font=BEBAS)
        txt(c, 'CLOSER?', 1730, 830, 54, W1, ramp(t, hit + 1.1, hit + 1.3), font=BEBAS)
        txt(c, 'FARTHER?', 1730, 892, 54, W1, ramp(t, hit + 1.35, hit + 1.55), font=BEBAS)
    out = draw(u8, fn)
    return shake(out, t, hit, amp=14)


def newborn_moon2(t, d):
    """Teaser shot 6: the molten newborn Moon rises huge over the young Earth; embers drift up, lava glows."""
    yy = np.arange(H, dtype=np.float32)[:, None, None]
    glow = .85 + .15 * math.sin(t * 5)
    f = u2f(stars(9)) * .6 + np.clip((yy - 300) / 700, 0, 1) ** 1.6 * np.array((.38, .13, .05), np.float32)[None] * glow
    u = eio(t / max(d, 1e-3))
    mx, my, mR = 1150, lerp(560, 420, u), lerp(330, 370, u)
    alb, em = magma_tex(31, 'theia')
    f = globe(f, alb * .75 + .08, mx, my, mR, lon0=t * 14, sun=(-.75, .25, .6), amb=.04, emis=em, emis_k=.9 + .2 * math.sin(t * 3), soft=.06)
    f = TR.glow(f, mx, my, mR * 1.15, (1.0, .45, .2), .2)
    u8 = f2u(f)
    def fn(c):
        gy = 860; rng = np.random.default_rng(4)
        c.new_path(); c.move_to(0, H); c.line_to(0, gy)
        for x in range(0, W + 40, 40): c.line_to(x, gy - 50 * math.sin(x / 230) - 25 * math.sin(x / 71 + 1) - rng.uniform(0, 18))
        c.line_to(W, H); c.close_path(); c.set_source_rgb(.035, .03, .03); c.fill()
        for _ in range(14):
            x = rng.uniform(0, W); y = rng.uniform(gy + 30, H - 20); c.new_path(); c.move_to(x, y)
            for _ in range(4): x += rng.uniform(30, 90); y += rng.uniform(-12, 12); c.line_to(x, y)
            c.set_line_width(rng.uniform(1.5, 3.5)); c.set_source_rgba(1, .45 + rng.uniform(0, .25), .1, .6 + .35 * math.sin(t * 4 + x)); c.stroke()
        er = np.random.default_rng(12)                    # embers rising
        for _ in range(90):
            x0 = er.uniform(0, W); sp = er.uniform(60, 200); ph = er.uniform(0, 3)
            y = H - ((t + ph) * sp) % (H - 200); x = x0 + 20 * math.sin(t * 2 + ph * 3)
            c.new_path(); c.set_source_rgba(1, .55, .15, .7 * (y / H)); c.arc(x, y, er.uniform(1.2, 3), 0, 2 * math.pi); c.fill()
        txt(c, '4.5 BILLION YEARS AGO', 90, 110, 54, G1, ramp(t, .2, .5), align='l', font=BEBAS)
    return draw(u8, fn)


TEASE3 = [
    (lambda tl: hit_space(tl, 1.4), 1.4),
    (lambda tl: kenburns(roof(tl, 2.0, kind='east', mx=1060, my=400, mR=175, phase=0, newcrater=-0.4, storm=0.0, meteors=8.0), tl, 1.1, 1.0, 1.08, 1060, 400), 1.1),
    (lambda tl: impact3d(tl + .35, 2.0, thit=.55), 1.2),
    (lambda tl: orbit_swing2(tl, 2.5), 2.5),
    (lambda tl: shake(kenburns(theia(tl, 2.0, start=2.7), tl, 1.4, 1.0, 1.12, 1100, 420), tl, .3, amp=22), 1.4),
    (lambda tl: newborn_moon2(tl, 1.7), 1.7),
]
