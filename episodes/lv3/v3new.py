# v3 (script v4): the orbit story's pictures. exec'd into the plugins namespace after v2/v2b/v3open/v3dino.
# One visual language: Earth (NASA Blue Marble) and Moon (NASA colour map) as real globes, gold for the Moon's path,
# blue for "before", a gauge card on the right for every number, a countdown ring for every prediction.

BLUE = (.59, .84, 1.0)
ROCK_SIZES_KM = [0.0003, 0.06, 2, 6, 260, 6800]


@functools.lru_cache(4)
def _nebula(seed=11):
    """A faint deep-space glow (blue, violet, a little amber) so diagrams never sit on flat black."""
    rng = np.random.default_rng(seed); base = np.zeros((H, W, 3), np.float32)
    for k, col in enumerate(((.10, .16, .32), (.20, .10, .28), (.22, .14, .06))):
        n = cv2.resize(rng.random((9, 16)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
        n = cv2.GaussianBlur(n, (0, 0), 120); n = np.clip((n - n.min()) / (np.ptp(n) + 1e-6), 0, 1) ** 2.2
        base += n[..., None] * np.array(col, np.float32)[None, None] * (1.0 if k < 2 else .6)
    return base


def _space(seed=5, k=.8): return u2f(stars(seed)) * k + _nebula()


def _earth(f, x, y, R, t=0.0, lat=10):
    return globe(f, earth_tex(), x, y, R, lon0=-40 + t * 6, lat0=lat, sun=(-.6, .3, .7), amb=.04, soft=.08)


def _moon_g(f, x, y, R, t=0.0):
    return globe(f, M.texture()[0], x, y, R, lon0=t * 6, sun=(-.6, .3, .7), amb=.05, soft=.1)


def _ellipse(c, cx, cy, a, b, col, alpha, lw=2, dash=None, prog=1.0, start=0.0):
    c.save(); c.translate(cx, cy); c.scale(a, b); c.new_path(); c.arc(0, 0, 1, start, start + 2 * math.pi * prog); c.restore()
    c.set_source_rgba(*col, alpha); c.set_line_width(lw); c.set_dash(dash or []); c.stroke(); c.set_dash([])


def _arrow(c, x0, y0, x1, y1, col, a, lw=5, head=18):
    if a <= 0: return
    c.set_source_rgba(*col, a); c.set_line_width(lw); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(x0, y0); c.line_to(x1, y1); c.stroke()
    ang = math.atan2(y1 - y0, x1 - x0)
    c.move_to(x1, y1); c.line_to(x1 - head * math.cos(ang - .45), y1 - head * math.sin(ang - .45))
    c.line_to(x1 - head * math.cos(ang + .45), y1 - head * math.sin(ang + .45)); c.close_path(); c.fill()


def _card(c, x, y, w, h, a, col=G1):
    if a <= 0: return
    c.new_path(); c.set_source_rgba(.02, .02, .05, .72 * a); c.rectangle(x, y, w, h); c.fill()
    c.set_source_rgba(*col, .8 * a); c.set_line_width(2); c.rectangle(x, y, w, h); c.stroke()


def gauge(c, title, value, sub, a, x=1330, y=170, w=500, h=200, col=G1):
    """The number card used for every orbit result (right side)."""
    _card(c, x, y, w, h, a, col)
    txt(c, title, x + 28, y + 50, 26, W1, a * .9, align='l')
    txt(c, value, x + 28, y + 128, 70, col, a, align='l', font=BEBAS)
    if sub: txt(c, sub, x + 28, y + 172, 24, (.85, .85, .9), a, align='l')


def fingernail(c, x, y, s, a):
    """A fingertip with its nail (the 3.8 cm a year comparison)."""
    if a <= 0: return
    c.save(); c.translate(x, y); c.scale(s, s)
    c.new_path(); c.set_source_rgba(.86, .66, .55, a)
    c.move_to(-40, 120); c.line_to(-40, 0); c.curve_to(-40, -60, 40, -60, 40, 0); c.line_to(40, 120); c.close_path(); c.fill()
    c.new_path(); c.set_source_rgba(.97, .86, .84, a)
    c.move_to(-27, 30); c.line_to(-27, -8); c.curve_to(-27, -48, 27, -48, 27, -8); c.line_to(27, 30); c.curve_to(10, 22, -10, 22, -27, 30); c.fill()
    c.restore()


def countdown(c, x, y, r, t, t0, dur, a, label='COMMENT'):
    """Ring that empties over `dur` seconds: time to make a prediction."""
    if a <= 0: return
    p = 1 - min(max((t - t0) / dur, 0), 1)
    ring(c, x, y, r, a * .3, 1.0, W1, 3); ring(c, x, y, r, a, p, G1, 6)
    txt(c, label, x, y + 10, 26, W1, a, font=BEBAS)


# ------------------------------------------------------------------ the orbit tracker (Earth, Moon, orbit, gauge)
def orbit_tracker(t, d, mode='leaving', years=0):
    """Top-down-ish view of the Moon's orbit around Earth (not to scale).
    leaving: the orbit slowly widens, +3.8 CM A YEAR and a fingernail | question: closer or farther arrows with '?'
    answer: a rock 5 head-on hit swings the Moon onto a smaller orbit | undone: 50 million years of drift run backwards
    forward: 4.5 billion years: from a tight newborn orbit out to today | ending: still drifting, fingernail by fingernail"""
    f = _space(); ex, ey = 760, 560; a0, b0 = (640, 440) if mode == 'forward' else (690, 300)
    if mode == 'forward':
        u = eio(min(t / (d * .85), 1)); k = .52 + .48 * (1 - (1 - u) ** 2)
    elif mode in ('answer', 'undone'):
        hit = .7 if mode == 'answer' else -10
        k = 1 - .3 * eo(max(0, t - hit) / 1.3) if mode == 'answer' else 1 - .3 * eio(min(t / (d * .7), 1))
    else:
        k = 1 + .015 * t if mode in ('leaving', 'ending') else 1.0
    ang = math.radians(-30) + t * ({'forward': 2.0 * (1.15 - u) if mode == 'forward' else 0, 'question': .06}.get(mode, .5))
    mx, my = ex + a0 * k * math.cos(ang), ey - b0 * k * math.sin(ang)
    mR = 72 if mode != 'forward' else 72 + 40 * (1 - u)
    behind = math.sin(ang) > 0 and abs(mx - ex) < 200 + mR          # far side of the orbit, passing behind Earth
    if behind: f = _moon_g(f, mx, my, mR, t)
    f = _earth(f, ex, ey, 200, t)
    if mode == 'answer' and t < .7:
        u0 = eo(t / .7); rx, ry = lerp(mx - 520, mx - 60, u0), lerp(my - 380, my - 45, u0)
        f = globe(f, rock_tex(5, (.4, .38, .36))[0], rx, ry, 30, lon0=t * 80, sun=(-.6, .3, .7), amb=.04)
    if not behind: f = _moon_g(f, mx, my, mR, t)
    if mode == 'answer' and t > .7:
        f = TR.glow(f, mx - 30, my - 20, 30 + 50 * min(t - .7, .4), (1.0, .85, .6), 3.0 * math.exp(-(t - .7) / .22))
        f = _spray(f, mx - 30, my - 20, -1, -.5, t - .7, n=700, speed=380, spread=.8, seed=8, size=1.2)
    u8 = f2u(f)
    if mode == 'answer': u8 = shake(u8, t, .7, amp=12)
    def fn(c):
        if mode in ('leaving', 'ending', 'question'):
            _ellipse(c, ex, ey, a0, b0, BLUE, .35, 2, [8, 10])
        if mode in ('leaving', 'ending'):
            _ellipse(c, ex, ey, a0 * k, b0 * k, G1, .8, 3)
            for j in range(1, 4):                          # the slow outward spiral
                _ellipse(c, ex, ey, a0 * (1 + .04 * j), b0 * (1 + .04 * j), G1, .12 * ramp(t, .3 * j, .3 * j + .8), 1.5, [4, 12])
            gauge(c, 'THE MOON DRIFTS AWAY', '+3.8 CM', 'EVERY YEAR', ramp(t, .4, .8))
            fingernail(c, 1700, 600, .8 + .02 * math.sin(t * 2), ramp(t, 1.4, 1.8))
            txt(c, 'ABOUT AS FAST AS', 1700, 495, 28, W1, ramp(t, 1.4, 1.8)); txt(c, 'YOUR FINGERNAILS GROW', 1700, 755, 34, G1, ramp(t, 1.6, 2.0), font=BEBAS)
            if mode == 'ending': pill(c, 'NO ROCK OUT THERE CAN BRING IT BACK', 960, 980, 32, G1, ramp(t, .6, 1.0))
        if mode == 'question':
            _arrow(c, mx, my, lerp(mx, ex, .45), lerp(my, ey, .45), G1, ramp(t, .4, .8), 7, 26)
            _arrow(c, mx, my, mx + (mx - ex) * .45, my + (my - ey) * .45, BLUE, ramp(t, 1.4, 1.8), 7, 26)
            txt(c, 'BACK TOWARD US?', lerp(mx, ex, .5), lerp(my, ey, .5) + 60, 40, G1, ramp(t, .5, .9), font=BEBAS)
            txt(c, 'OR AWAY FASTER?', mx + (mx - ex) * .4 + 40, my + (my - ey) * .4 - 40, 40, BLUE, ramp(t, 1.5, 1.9), font=BEBAS)
            txt(c, '?', 1700, 470, 300, G1, ramp(t, 2.2, 2.6), font=BEBAS)
        if mode == 'answer':
            _ellipse(c, ex, ey, a0, b0, BLUE, .3, 2, [8, 10])
            if t > .7: _ellipse(c, ex, ey, a0 * k, b0 * k, G1, .85 * ramp(t, 1.2, 1.6), 3, prog=eo((t - 1.2) / .9))
            gauge(c, 'ROCK 5, HEAD-ON, TODAY', 'THOUSANDS OF KM', 'CLOSER TO US', ramp(t, 1.4, 1.8))
            txt(c, 'THE OLD ORBIT', ex + a0 * .72, ey + b0 * .95 + 40, 24, BLUE, ramp(t, 1.6, 2.0) * .9)
        if mode == 'undone':
            _ellipse(c, ex, ey, a0, b0, BLUE, .3, 2, [8, 10]); _ellipse(c, ex, ey, a0 * k, b0 * k, G1, .85, 3)
            yrs = int(50e6 * eio(min(t / (d * .7), 1)))
            gauge(c, 'DRIFT UNDONE IN ONE MOMENT', f'{yrs:,} YRS', 'MORE THAN 50 MILLION YEARS', ramp(t, .2, .5))
            pill(c, 'DID YOU GUESS ROCK 5?', 960, 980, 40, G1, ramp(t, d - 2.4, d - 2.0))
        if mode == 'forward':
            _ellipse(c, ex, ey, a0 * k, b0 * k, G1, .8, 3)
            gy = 4.5 * u
            gauge(c, 'SINCE THE MOON WAS BORN', f'{gy:.1f} BILLION', 'YEARS OF LEAVING', ramp(t, .2, .5))
            txt(c, 'BORN >10× CLOSER', ex + 170, ey - 90, 30, G1, ramp(t, .1, .4) * (1 - ramp(t, 1.5, 2.0)), font=BEBAS)
    return draw(u8, fn)


# ------------------------------------------------------------------ choice cards (predictions)
def pick_card(t, d, q='', a_='', b_='', sub='', bg=None, bg_args=None, cd=None):
    cd = cd or (1.0, max(d - 1.2, 1.0))
    """A prediction: question, two answers, a countdown ring. bg: a shot function drawn darkened behind."""
    if bg: base = cv2.addWeighted(globals()[bg](t, d, **(bg_args or {})), .35, np.zeros((H, W, 3), np.uint8), 0, 0)
    else: base = f2u(_space())
    def fn(c):
        txt(c, q, W / 2, 250, 66, W1, ramp(t, .1, .4), font=BEBAS)
        if sub: txt(c, sub, W / 2, 312, 30, (.85, .85, .9), ramp(t, .3, .6))
        for k_, (s, x, col) in enumerate(((a_, 560, G1), (b_, 1360, BLUE))):
            aa = ramp(t, .5 + .3 * k_, .8 + .3 * k_); pulse = 1 + .04 * math.sin(t * 5 + k_ * 3)
            c.save(); c.translate(x, 560); c.scale(pulse, pulse); _card(c, -300, -110, 600, 220, aa, col); c.restore()
            txt(c, s, x, 585, 72, col, aa, font=BEBAS)
        txt(c, 'OR', W / 2, 585, 40, W1, ramp(t, .9, 1.2), font=BEBAS)
        if cd: countdown(c, W / 2, 860, 70, t, cd[0], cd[1], ramp(t, 1.0, 1.3), 'PICK ONE')
    return draw(base, fn)


def guess_card(t, d, cd=None):
    cd = cd or (1.2, max(d - 1.4, 1.0))
    """Guess the rock: the six rocks on a size ladder, floating and tumbling; a spotlight sweeps them one by one
    (in time with the clock) while the viewer picks; comment your number."""
    f = _space(); xs = [260 + k * 280 for k in range(6)]
    sweep = (t - 2.0) / .55; hi = int(sweep) % 6 if t > 2.0 and t < cd[0] + cd[1] - .3 else -1
    for k, x in enumerate(xs):
        r = 16 + 13 * k ** 1.25; aa = ramp(t, .15 * k, .15 * k + .4)
        y = 520 + 14 * math.sin(t * 1.3 + k * 1.1)
        if k == hi: r *= 1.0 + .14 * math.sin(math.pi * min(1, sweep - int(sweep)))
        if aa > 0:
            if k == hi: f = TR.glow(f, x, y, r * 1.8, (1.0, .85, .55) if k < 5 else (1.0, .5, .3), .35)
            if k < 5: f = globe(f, rock_tex(3 + k, (.45, .43, .4))[0] * aa + f[0, 0] * 0, x, y, r, lon0=t * 35 + k * 40, lat0=10 * math.sin(t * .7 + k), sun=(-.6, .4, .6), amb=.05, lumpy=.2)
            else: f = globe(f, magma_tex(21, 'theia')[0] * .8, x, y, r, lon0=t * 14, sun=(-.6, .4, .6), amb=.05, emis=magma_tex(21, 'theia')[1], emis_k=.5 + .3 * (k == hi))
    u8 = f2u(f)
    def fn(c):
        txt(c, 'WHICH ROCK IS THE FIRST', W / 2, 170, 64, W1, ramp(t, .1, .4), font=BEBAS)
        txt(c, 'TO REALLY MOVE THE MOON?', W / 2, 245, 64, G1, ramp(t, .2, .5), font=BEBAS)
        for k, x in enumerate(xs):
            sz = 84 * (1.25 if k == hi else 1.0)
            txt(c, str(k + 1), x, 720, sz, (1, 1, 1) if k == hi else (G1 if k < 5 else (1, .6, .35)), ramp(t, .15 * k + .2, .15 * k + .5), font=BEBAS)
            txt(c, ['30 CM', '60 M', '2 KM', '~6 KM', '~260 KM', 'A PLANET'][k], x, 770, 26, W1, ramp(t, .15 * k + .3, .15 * k + .6))
        countdown(c, W / 2, 920, 62, t, cd[0], cd[1], ramp(t, .9, 1.2), 'COMMENT')
        txt(c, 'DROP YOUR NUMBER · NO CHANGING IT LATER', W / 2, 1035, 28, W1, ramp(t, 1.4, 1.8) * .9)
    return kenburns(draw(u8, fn), t, d, 1.0, 1.07, W / 2, 520)


# ------------------------------------------------------------------ head-on vs from behind
def trick_diagram(t, d, t1=.4, t2=2.4):
    """Two panels. Head-on: the Moon slows and swings closer. From behind: it speeds up and drifts out."""
    f = _space()
    panels = [(480, 'HEAD-ON', 'SLOWS DOWN · SWINGS CLOSER', -1, .80, G1, t1), (1440, 'FROM BEHIND', 'SPEEDS UP · DRIFTS OUT', 1, 1.20, BLUE, t2)]
    for cx, _, _, _, _, _, _ in panels: f = _earth(f, cx, 600, 115, t)
    mpos = []
    for cx, _, _, side, fac, _, t0 in panels:
        h = t - t0 - .8; kk = 1 + (fac - 1) * eo(max(h, 0) / 1.2)
        ang = math.radians(20) + .4 * max(t - t0, 0); x = cx + 380 * kk * math.cos(ang); y = 600 - 170 * kk * math.sin(ang)
        mpos.append((x, y, kk, h, ang)); f = _moon_g(f, x, y, 46, t)
        if h > 0: f = TR.glow(f, x, y, 20, (1.0, .85, .6), 2.2 * math.exp(-h / .2))
    u8 = f2u(f)
    def fn(c):
        c.set_source_rgba(1, 1, 1, .2); c.set_line_width(2); c.move_to(W / 2, 160); c.line_to(W / 2, 1000); c.stroke()
        for (cx, title, res, side, fac, col, t0), (x, y, kk, h, ang) in zip(panels, mpos):
            aa = ramp(t, t0 - .3, t0)
            txt(c, title, cx, 200, 60, col, aa, font=BEBAS)
            _ellipse(c, cx, 600, 380, 170, W1, .25 * aa, 2, [6, 10])
            if h > -0.8 and h < 0:                          # the rock comes in
                u = eo((h + .8) / .8); tx, ty = -math.sin(ang), -math.cos(ang) * .42   # tangent (motion direction)
                sgn = 1 if side < 0 else -1
                rx, ry = x + sgn * tx * 260 * (1 - u), y + sgn * ty * 260 * (1 - u)
                c.new_path(); c.set_source_rgba(.6, .58, .55, aa); c.arc(rx, ry, 10, 0, 2 * math.pi); c.fill()
            vlen = 90 * (1 + (kk - 1) * 2.5) if h > 0 else 90
            tx, ty = -math.sin(ang), -math.cos(ang) * .42; n = math.hypot(tx, ty)
            _arrow(c, x, y, x + tx / n * vlen, y + ty / n * vlen, W1, aa * .8, 4, 14)
            if h > 0:
                _ellipse(c, cx, 600, 380 * kk, 170 * kk, col, .85 * ramp(h, .3, .7), 3, prog=eo((h - .3) / .9))
                txt(c, res, cx, 900, 40, col, ramp(h, .6, 1.0), font=BEBAS)
    return draw(u8, fn)


# ------------------------------------------------------------------ versus cards (one number beside an everyday one)
def _icon(c, kind, x, y, a, t):
    c.save(); c.translate(x, y)
    if kind == 'atom':
        c.set_source_rgba(*G1, a); c.arc(0, 0, 14, 0, 2 * math.pi); c.fill()
        for k in range(3):
            c.save(); c.rotate(k * math.pi / 3 + t * .5); c.scale(1, .35); c.new_path(); c.arc(0, 0, 90, 0, 2 * math.pi); c.restore()
            c.set_source_rgba(*BLUE, a * .8); c.set_line_width(3); c.stroke()
            c.save(); c.rotate(k * math.pi / 3 + t * .5); ang = t * 3 + k * 2
            c.new_path(); c.set_source_rgba(1, 1, 1, a); c.arc(90 * math.cos(ang), 31.5 * math.sin(ang), 7, 0, 2 * math.pi); c.fill(); c.restore()
    elif kind == 'moon_dot':
        c.set_source_rgba(.8, .8, .82, a); c.arc(0, 0, 80, 0, 2 * math.pi); c.fill()
        c.set_source_rgba(*G1, a); c.set_line_width(3); _arrow(c, 90, 0, 140, 0, G1, a, 4, 14)
    elif kind == 'hair':
        c.set_source_rgba(.25, .18, .12, a); c.set_line_width(6); c.move_to(-120, 40); c.curve_to(-40, -80, 40, 80, 120, -40); c.stroke()
    elif kind == 'calendar':
        c.set_source_rgba(1, 1, 1, a); c.rectangle(-70, -70, 140, 140); c.fill(); c.set_source_rgba(*R1, a); c.rectangle(-70, -70, 140, 36); c.fill()
        c.set_source_rgba(.1, .1, .12, a); c.select_font_face('Bebas Neue'); c.set_font_size(80); c.move_to(-22, 52); c.show_text('1')
    elif kind == 'person':
        c.set_source_rgba(1, 1, 1, a); c.arc(0, -80, 26, 0, 2 * math.pi); c.fill()
        c.move_to(-36, -46); c.line_to(36, -46); c.line_to(28, 40); c.line_to(-28, 40); c.close_path(); c.fill()
        c.rectangle(-26, 40, 20, 70); c.fill(); c.rectangle(6, 40, 20, 70); c.fill()
    elif kind == 'pitch':
        c.set_source_rgba(.18, .5, .22, a); c.rectangle(-160, -100, 320, 200); c.fill()
        c.set_source_rgba(1, 1, 1, a); c.set_line_width(3); c.rectangle(-150, -90, 300, 180); c.stroke()
        c.move_to(0, -90); c.line_to(0, 90); c.stroke(); c.arc(0, 0, 30, 0, 2 * math.pi); c.stroke()
    elif kind == 'earth_arc':
        c.set_source_rgba(*BLUE, a); c.set_line_width(5); c.arc(0, 260, 300, math.pi * 1.2, math.pi * 1.8); c.stroke()
        _arrow(c, -150, 0, 150, 0, G1, a, 5, 18)
    c.restore()


def versus(t, d, left=('', '', '', 'atom'), right=('', '', '', 'atom'), sign='≈', title='', stamp=None, stamp_at=None):
    """Left: our number, right: something everyday, a sign between. left/right = (title, value, sub, icon)."""
    base = f2u(_space(7, .6))
    def fn(c):
        if title: txt(c, title, W / 2, 170, 54, W1, ramp(t, .1, .4), font=BEBAS)
        for k_, ((tt, v, sb, ic), x, col) in enumerate(((left, 520, G1), (right, 1400, BLUE))):
            aa = ramp(t, .3 + .9 * k_, .7 + .9 * k_)
            _icon(c, ic, x, 470, aa, t)
            txt(c, tt, x, 680, 34, W1, aa)
            txt(c, v, x, 780, 84, col, aa, font=BEBAS)
            if sb: txt(c, sb, x, 830, 28, (.85, .85, .9), aa)
        txt(c, sign, W / 2, 790, 110, W1, ramp(t, 1.8, 2.1), font='Oswald')
        if stamp:
            s0 = stamp_at if stamp_at is not None else d - 1.6; aa = ramp(t, s0, s0 + .15)
            if aa > 0:
                sc = 1 + .4 * math.exp(-(t - s0) * 8)
                c.save(); c.translate(W / 2, 950); c.scale(sc, sc); c.rotate(-.05); pill(c, stamp, 0, 0, 44, R1, aa); c.restore()
    return kenburns(draw(base, fn), t, d, 1.0, 1.06, W / 2, 560)


# ------------------------------------------------------------------ Ceres vs the biggest near-Earth rock
def ceres_scale(t, d):
    """True relative sizes: the Moon (3,474 km), what it would take (Ceres, ~940 km), the biggest near-Earth rock (Ganymed, ~35 km)."""
    f = _space(); R_m = 330; s = R_m / 1737.4
    mx, my = 560, 560
    img = M.render(W, H, mx, my, R_m, 0, 0, M.sun_phase(25, 5), gain=1.2, bg=f2u(f), earthshine=.05)
    f = u2f(img)
    cx, cy, cR = 1240, 560, 470 * s
    if t > .8: f = globe(f, rock_tex(9, (.42, .41, .4))[0], cx, cy, cR * eo((t - .8) / .5), lon0=t * 8, sun=(-.6, .4, .6), amb=.04, lumpy=.04)
    gx, gy, gR = 1640, 560, max(17.5 * s, 2.5)
    if t > 2.2: f = TR.glow(f, gx, gy, 10, (1.0, .9, .7), .25 * ramp(t, 2.2, 2.6))
    u8 = f2u(f)
    def fn(c):
        txt(c, 'THE MOON', mx, my + R_m + 60, 40, W1, 1, font=BEBAS); txt(c, '3,474 KM', mx, my + R_m + 100, 26, (.85, .85, .9), 1)
        aa = ramp(t, 1.0, 1.4)
        txt(c, 'TO KNOCK IT FREE OR INTO US', cx, 250, 34, W1, aa, font=BEBAS)
        txt(c, 'A WORLD LIKE CERES', cx, cy + cR + 60, 40, G1, aa, font=BEBAS); txt(c, 'ABOUT 940 KM · OR BIGGER', cx, cy + cR + 100, 26, (.85, .85, .9), aa)
        ab = ramp(t, 2.2, 2.6)
        if ab > 0:
            c.new_path(); c.set_source_rgba(.75, .72, .7, ab); c.arc(gx, gy, gR, 0, 2 * math.pi); c.fill()
            ring(c, gx, gy, 26, ab, lw=2)
            txt(c, 'BIGGEST ROCK', gx + 10, gy + 80, 30, BLUE, ab, font=BEBAS); txt(c, 'THAT COMES NEAR US', gx + 10, gy + 115, 30, BLUE, ab, font=BEBAS)
            txt(c, 'GANYMED · ~35 KM', gx + 10, gy + 150, 24, (.85, .85, .9), ab)
        pill(c, 'SO, YOU CAN SLEEP TONIGHT', W / 2, 960, 40, G1, ramp(t, d - 2.2, d - 1.8))
    return kenburns(draw(u8, fn), t, d, 1.0, 1.07, 1100, 560)


# ------------------------------------------------------------------ tides: why the Moon is leaving
def tide_bulge(t, d):
    """Seen from above the North Pole: Earth spins fast, drags its tidal bulge ahead of the Moon; the bulge tugs the Moon forward."""
    f = _space(); ex, ey, ER = 760, 560, 170
    f = globe(f, earth_tex(), ex, ey, ER, lon0=-t * 40, lat0=89, sun=(-.6, .3, .7), amb=.25, soft=.06)
    mang = math.radians(8) + t * .06; mr = 760
    mx, my = ex + mr * math.cos(mang) * .95, ey - mr * math.sin(mang) * .45
    f = _moon_g(f, mx, my, 44, t)
    u8 = f2u(f)
    def fn(c):
        lead = math.radians(18) * ramp(t, .6, 1.4); ma = math.atan2(-(my - ey), mx - ex)
        aa = ramp(t, .3, .8)
        c.save(); c.translate(ex, ey); c.rotate(-(ma + lead)); c.scale(ER * 1.32, ER * 1.06); c.new_path(); c.arc(0, 0, 1, 0, 2 * math.pi); c.restore()
        c.set_source_rgba(.35, .62, 1.0, .22 * aa); c.fill_preserve(); c.set_source_rgba(.6, .82, 1.0, .8 * aa); c.set_line_width(3); c.stroke()
        for k in range(3):                                # Earth's spin
            c.new_path(); c.set_source_rgba(1, 1, 1, .6 * aa); c.set_line_width(3)
            c.arc(ex, ey, ER + 40, -1.0 - k * 2.1 - t * .8, -.4 - k * 2.1 - t * .8); c.stroke()
        txt(c, 'EARTH SPINS', ex, ey - ER - 70, 30, W1, aa, font=BEBAS)
        bx, by = ex + ER * 1.32 * math.cos(ma + lead), ey - ER * 1.06 * math.sin(ma + lead)
        a2 = ramp(t, 1.4, 1.8)
        txt(c, 'THE TIDE IS DRAGGED AHEAD', bx + 40, by - 60, 32, BLUE, a2, align='l', font=BEBAS)
        c.set_source_rgba(1, 1, 1, .3 * a2); c.set_dash([6, 8]); c.set_line_width(2); c.move_to(ex, ey); c.line_to(mx, my); c.stroke(); c.set_dash([])
        a3 = ramp(t, 2.6, 3.0)
        _arrow(c, mx, my, mx + 10, my - 120, G1, a3, 6, 22)
        txt(c, 'ITS PULL TUGS THE MOON FORWARD', mx - 20, my - 160, 32, G1, a3, align='r', font=BEBAS)
        a4 = ramp(t, 4.0, 4.4)
        _ellipse(c, ex, ey, mr * .95, mr * .45, W1, .25 * a4, 2, [6, 10])
        _ellipse(c, ex, ey, mr * .95 * 1.06, mr * .45 * 1.06, G1, .8 * a4, 3, prog=eo((t - 4.0) / 1.4))
        txt(c, 'INTO A WIDER ORBIT · +3.8 CM A YEAR', W / 2, 960, 40, G1, a4, font=BEBAS)
    return draw(u8, fn)


# ------------------------------------------------------------------ inside the Moon
def _cutaway(c, cx, cy, R, layers, a, cut=(-.35 * math.pi, .15 * math.pi)):
    """Wedge cut out of a globe showing its layers: [(radius fraction, colour)] outermost first."""
    a0, a1 = cut
    for fr, col in layers:
        c.new_path(); c.move_to(cx, cy); c.arc(cx, cy, R * fr, a0, a1); c.close_path(); c.set_source_rgba(*col, a); c.fill()
    c.set_source_rgba(0, 0, 0, .35 * a); c.set_line_width(2); c.move_to(cx + R * math.cos(a0), cy + R * math.sin(a0)); c.line_to(cx, cy)
    c.line_to(cx + R * math.cos(a1), cy + R * math.sin(a1)); c.stroke()


def core_cutaway(t, d, drop=True, drop_at=2.4):
    """Earth and the Moon at true scale, cut open: Earth's iron core is over half its width; the Moon's is tiny.
    Theia's iron sinks into Earth. Layer sizes: Earth core 3,480 km (inner 1,220); Moon fluid core 362 km, solid inner ~250 km (Briaud 2023)."""
    f = _space(); ex, ey, ER = 640, 560, 360; mxx, myy, MR = 1460, 560, 360 * 1737.4 / 6371
    f = _earth(f, ex, ey, ER, t, 15); f = _moon_g(f, mxx, myy, MR, t)
    u8 = f2u(f)
    def fn(c):
        aa = ramp(t, .2, .7)
        _cutaway(c, ex, ey, ER, [(1.0, (.55, .3, .18)), (.98, (.85, .42, .16)), (.546, (1.0, .68, .25)), (.19, (1.0, .92, .6))], aa)
        _cutaway(c, mxx, myy, MR, [(1.0, (.42, .4, .38)), (.97, (.58, .5, .42)), (.208, (1.0, .68, .25)), (.144, (1.0, .92, .6))], aa)
        txt(c, "EARTH'S IRON CORE", ex, 120, 40, W1, aa, font=BEBAS); txt(c, 'MORE THAN HALF ITS WIDTH', ex, 160, 26, (.85, .85, .9), aa)
        ab = ramp(t, 1.2, 1.6)
        txt(c, "THE MOON'S IRON HEART", mxx, 330, 40, G1, ab, font=BEBAS); txt(c, 'ABOUT 20% OF ITS WIDTH', mxx, 370, 26, (.85, .85, .9), ab)
        ring(c, mxx, myy, MR * .21 + 6, ab, lw=3)
        if drop and t > drop_at:                          # Theia's iron sinks into Earth
            t_ = t - drop_at + 2.4; u = eio((t_ - 2.4) / 2.2); x = lerp(ex + 330, ex + 20, u); y = lerp(ey - 420, ey - 10, u)
            c.new_path(); c.set_source_rgba(1, .72, .3, .95 * (1 - .6 * ramp(t_, 4.2, 4.8))); c.arc(x, y, 30 * (1 - .4 * u), 0, 2 * math.pi); c.fill()
            txt(c, "THEIA'S IRON", x + 50, y - 20, 30, (1, .72, .3), ramp(t_, 2.5, 2.9) * (1 - ramp(t_, 4.2, 4.6)), align='l', font=BEBAS)
            txt(c, 'MOST OF IT SANK INTO THE EARTH', W / 2, 980, 40, G1, ramp(t_, 3.6, 4.0), font=BEBAS)
    return draw(u8, fn)


def depth_gauge(t, d, laser_at=4.6):
    """How deep is the Moon's core (about 1,400 km) against our deepest hole (Kola, 12 km); then the lasers."""
    if t < laser_at:
        f = _space(); MR = 1500
        img = M.render(W, H, 960, 540 + MR - 140, MR, 0, 70, M.sun_phase(20, 0), gain=1.2, bg=f2u(f), earthshine=.05)
        def fn(c):
            x, y0, y1 = 960, 410, 410 + 560
            aa = ramp(t, .2, .6)
            c.new_path(); c.set_source_rgba(.02, .02, .05, .65 * aa); c.rectangle(x - 520, y0 - 10, 1040, 600); c.fill()
            c.set_source_rgba(*G1, aa); c.set_line_width(4); c.move_to(x - 120, y0); c.line_to(x + 120, y0); c.stroke()
            h = 560 * eio(min((t - .4) / 1.6, 1)) if t > .4 else 0
            c.set_source_rgba(*G1, .85 * aa); c.rectangle(x - 18, y0, 36, h); c.fill()
            txt(c, "THE MOON'S CORE", x + 60, y0 + 560, 40, G1, ramp(t, 1.8, 2.2), align='l', font=BEBAS)
            txt(c, 'ABOUT 1,400 KM DOWN', x + 60, y0 + 515, 30, W1, ramp(t, 1.8, 2.2), align='l')
            hh = 560 * 12 / 1400; ab = ramp(t, 2.6, 3.0)
            c.set_source_rgba(*BLUE, ab); c.rectangle(x - 90, y0, 50, max(hh, 4)); c.fill()
            _arrow(c, x - 330, y0 + 60, x - 100, y0 + hh / 2 + 2, BLUE, ab, 3, 14)
            txt(c, 'OUR DEEPEST HOLE', x - 340, y0 + 100, 38, BLUE, ab, align='r', font=BEBAS); txt(c, '12 KM · KOLA, ON EARTH', x - 340, y0 + 140, 26, W1, ab, align='r')
            txt(c, 'THE TWO DEPTHS, DRAWN TO SCALE', x, y0 - 40, 26, W1, aa * .9)
        return draw(img, fn)
    tt = t - laser_at
    f = _space(); f = _earth(f, 260, 560, 150, t)
    wob = .02 * math.sin(tt * 4.0)
    img = M.render(W, H, 1560, 560, 240, 5 * math.sin(tt * 1.3), 3 * math.cos(tt * 1.1), M.sun_phase(30, 0), gain=1.2, bg=f2u(f), earthshine=.05)
    img = cv2.warpAffine(img, np.float32([[1 + wob, 0, -wob * 1560], [0, 1 - wob, wob * 560]]), (W, H), borderMode=cv2.BORDER_REFLECT)
    def fn(c):
        rx, ry = 1430, 470; p = (tt * 1.6) % 2.0
        c.set_line_width(3)
        if p < 1: c.set_source_rgba(.3, 1, .45, .9); c.move_to(400, 540); c.line_to(lerp(400, rx, p), lerp(540, ry, p)); c.stroke()
        else: c.set_source_rgba(.3, 1, .45, .9); c.move_to(rx, ry); c.line_to(lerp(rx, 400, p - 1), lerp(ry, 540, p - 1)); c.stroke()
        c.new_path(); c.set_source_rgba(.3, 1, .45, .9); c.arc(rx, ry, 6, 0, 2 * math.pi); c.fill()
        txt(c, 'APOLLO REFLECTORS', rx - 40, ry - 30, 28, (.3, 1, .45), ramp(tt, .3, .6), align='r', font=BEBAS)
        txt(c, 'THE SAME LASERS THAT MEASURE THE DRIFT', W / 2, 160, 44, W1, ramp(tt, .2, .6), font=BEBAS)
        txt(c, 'TRACK HOW THE MOON TURNS AND FLEXES', W / 2, 215, 44, G1, ramp(tt, .5, .9), font=BEBAS)
    return draw(img, fn)


# ------------------------------------------------------------------ the new title and the two-Moons question
def title_card4(t, d):
    img = moon(t, d, R0=230, R1=250, c0=(960, 640), phase=40, tilt=15)
    def fn(c):
        txt(c, 'OUR MOON IS LEAVING', W / 2, 215, 92, W1, ramp(t, .1, .5), font=BEBAS)
        txt(c, 'CAN AN ASTEROID BRING IT BACK?', W / 2, 310, 76, G1, ramp(t, .4, .9), font=BEBAS)
    return draw(img, fn)


def two_moons(t, d, cd=None):
    cd = cd or (1.6, max(d - 1.8, 1.0))
    """Your roof tonight vs a Moon pulled closer: bigger in the sky, higher tides. Would you?"""
    g = eio((t - .4) / 2.6)                                    # the right-hand Moon is pulled in: it grows and climbs
    L = kenburns(roof(t, d, kind='east', mx=560, my=380, mR=60, phase=5), t, d, 1.0, 1.05, 560, 380)
    Rr = kenburns(roof(t, d, kind='east', mx=1440, my=lerp(380, 400, g), mR=lerp(60, 160, g), phase=5), t, d, 1.0, 1.05, 1440, 400)
    img = L.copy(); img[:, W // 2:] = Rr[:, W // 2:]
    def fn(c):
        c.set_source_rgba(1, 1, 1, .5); c.set_line_width(3); c.move_to(W / 2, 0); c.line_to(W / 2, H); c.stroke()
        txt(c, 'TONIGHT', W / 4, 120, 56, W1, ramp(t, .1, .4), font=BEBAS)
        txt(c, 'PULLED BACK CLOSER', 3 * W / 4, 120, 56, G1, ramp(t, .4, .7), font=BEBAS)
        txt(c, 'BIGGER IN OUR SKY · HIGHER TIDES', 3 * W / 4, 170, 30, W1, ramp(t, .6, .9))
        txt(c, 'WOULD YOU?', W / 2, 860, 72, G1, ramp(t, 1.0, 1.3), font=BEBAS)
        countdown(c, W / 2, 965, 56, t, cd[0], cd[1], ramp(t, 1.2, 1.5), 'COMMENT')
    return draw(img, fn)


# ------------------------------------------------------------------ teaser helpers
def black(t, d): return np.zeros((H, W, 3), np.uint8)


def cutflash(inner, t, d):
    """Hard cut with a 2-frame white flash (teaser)."""
    img = inner(t, d)
    return cv2.addWeighted(img, .4, np.full_like(img, 255), .6, 0) if t < .06 else img


def roof_crater(t, d):
    return kenburns(roof(t, max(d, 2.0), kind='east', mx=1060, my=400, mR=175, phase=0, newcrater=-0.4, storm=0.0, meteors=8.0), t, d, 1.0, 1.08, 1060, 400)


def theia_teaser(t, d): return shake(kenburns(theia(t, 2.0, start=2.7), t, d, 1.0, 1.12, 1100, 420), t, .3, amp=22)


def rock1_teaser(t, d): return impact3d(t + .35, 2.0, thit=.55)
