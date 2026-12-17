# v3: Tycho's flash over AI-illustrated Early Cretaceous scenes (our real Moon globe composited in; the flash is ours).
AI_DIR = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'assets', 'illustrations', 'lv3-dino')   # the repo's asset library
if not os.path.isdir(AI_DIR): AI_DIR = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'assets_ai')       # cloud workspace copy


@functools.lru_cache(4)
def ai_plate(name, y0=110):
    """1536x1024 AI plate -> 1920x1280 -> 16:9 crop starting at y0 (keeps the sky and the ground)."""
    pth = os.path.join(AI_DIR, f'lv3-dino-{name}-ai-v1.png')               # repo name; the cloud copy uses the short name
    img = cv2.imread(pth if os.path.exists(pth) else os.path.join(AI_DIR, f'{name}.png'))
    img = cv2.resize(img, (1920, 1280), interpolation=cv2.INTER_LANCZOS4)
    return np.ascontiguousarray(img[y0:y0 + H])


def _flash_k(t, at):
    h = t - at
    return 0.0 if h < 0 else 2.6 * math.exp(-h * 1.1) + .25 * math.exp(-h / 4)


def dino_ai_herd(t, d, flash_at=1.6, mx=330, my=175, mR=66):
    base = ai_plate('herd', 140).copy()
    k = _flash_k(t, flash_at)
    img = M.render(W, H, mx, my, mR, 0, 0, M.sun_phase(8, 0), gain=1.15, bg=base, tex=moon_no_tycho(), earthshine=0)
    img = add_glow(img, mx, my, mR * 1.6, (200, 210, 225), .10)
    if k > 0:
        x, y, _ = M.project(*TYCHO, mx, my, mR)
        img = add_glow(img, x, y, 3 + 5 * min(1, (t - flash_at) * 3), (255, 252, 240), 1.1 * k + .25)
        img = add_glow(img, x, y, 22, (255, 245, 225), .18 * k)
        lift = np.clip(k * .22, 0, .45)                    # the whole landscape briefly lit by the new star
        img = cv2.addWeighted(img, 1.0, np.full_like(img, (60, 55, 50)), lift, 0)
    def fn(c):
        txt(c, '108 MILLION YEARS AGO', 90, 1000, 52, G1, ramp(t, .2, .6), align='l', font=BEBAS)
        txt(c, 'AI ILLUSTRATION · MOON: NASA, OUR GLOBE', W - 40, 1040, 22, W1, .7, align='r')
        if k > 0: txt(c, "TYCHO'S FLASH", mx + 130, my + 10, 34, W1, ramp(t, flash_at + .4, flash_at + .8), align='l', font=BEBAS)
    out = draw(img, fn)
    out = kenburns(out, t, d, 1.0, 1.07, mx + 300, my + 200)
    return shake(out, t, flash_at, amp=8, decay=3)


def dino_ai_hunter(t, d, flash_at=-1.0):
    base = ai_plate('hunter', 90).copy()
    h = t - flash_at; k = _flash_k(t, flash_at)
    # flash light from the upper left falls on the animal: a soft lift centred on its head and chest
    f = base.astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    fall = np.exp(-(((xx - 820) / 520) ** 2 + ((yy - 380) / 420) ** 2))
    f += (fall * k * 55)[..., None] * np.array((1.0, 1.0, 1.05), np.float32)[None, None]
    img = np.clip(f, 0, 255).astype(np.uint8)
    ex, ey = 862, 300                                      # the eye (1920 px plate, crop y0=90)
    img = add_glow(img, ex, ey, 4 + 3 * k, (255, 250, 235), .6 * min(k, 1.5))
    img = add_glow(img, 120, 90, 60, (255, 250, 235), .35 * k)  # the flash, out of frame top-left
    def fn(c):
        txt(c, 'AI ILLUSTRATION', W - 40, 1040, 22, W1, .7, align='r')
    out = draw(img, fn)
    return kenburns(out, t, d, 1.0, 1.12, ex, ey)


def dino_test(t, d=None):
    if t < 4.2: return dino_ai_herd(t, 4.2)
    return dino_ai_hunter(t - 4.2, 3.4, flash_at=-2.6)


# ------------------------------------------------------------------ "living still": free 2.5D motion on the AI plates
_YY, _XX = np.mgrid[0:H, 0:W].astype(np.float32)


@functools.lru_cache(64)
def _blob(cx, cy, rx, ry):
    """Soft weight (0..1) around a control point."""
    return np.exp(-(((_XX - cx) / rx) ** 2 + ((_YY - cy) / ry) ** 2)).astype(np.float32)


@functools.lru_cache(8)
def _band(y0, y1, soft):
    """0 above y0, 1 below y0+soft, back to 0 after y1 (feathered)."""
    a = np.clip((_YY - y0) / soft, 0, 1); b = np.clip((y1 - _YY) / soft, 0, 1)
    return (a * b).astype(np.float32)


@functools.lru_cache(4)
def _mist_tex(seed=3):
    rng = np.random.default_rng(seed)
    n = cv2.resize(rng.random((18, 64)).astype(np.float32), (W * 2, 260), interpolation=cv2.INTER_CUBIC)
    n = cv2.GaussianBlur(n, (0, 0), 25); n = (n - n.min()) / (n.max() - n.min())
    return n ** 2


def living(plate, t, parts, fern_y=None, water=None, mist=None, par=0.0):
    """Warp a still plate so it breathes: parts = [(cx, cy, rx, ry, ax, ay, freq, phase)] local sways; ferns sway below fern_y;
    water = (y0, y1) ripples; mist = (y, height, alpha) drifting haze; par = foreground parallax shift in px."""
    dx = np.zeros((H, W), np.float32); dy = np.zeros((H, W), np.float32)
    for cx, cy, rx, ry, ax, ay, fr, ph in parts:
        w = _blob(cx, cy, rx, ry); s = math.sin(t * fr * 2 * math.pi + ph)
        if ax: dx += w * (ax * s)
        if ay: dy += w * (ay * s if fr else ay)
    if fern_y is not None:
        fg = np.clip((_YY - fern_y) / 220, 0, 1)
        dx += fg * (3.5 * np.sin(t * 1.1 + _XX / 160) + 2.0 * np.sin(t * 2.3 + _XX / 57 + 1.7)) + fg * par
        dy += fg * 1.2 * np.sin(t * 1.6 + _XX / 90)
    if water is not None:
        wb = _band(water[0], water[1], 25)
        dx += wb * 2.2 * np.sin(_YY * .33 + t * 3.1); dy += wb * .8 * np.sin(_XX * .02 + t * 2.0)
    out = cv2.remap(plate, _XX - dx, _YY - dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    if mist is not None:
        y, hh, a = mist; m = _mist_tex(); off = int(t * 28) % W
        band = cv2.resize(m[:, off:off + W], (W, hh))
        roi = out[y:y + hh].astype(np.float32); prof = np.sin(np.linspace(0, math.pi, hh))[:, None]
        roi += (band * prof * a * 255)[..., None] * np.array((1.0, .97, .92), np.float32)
        out[y:y + hh] = np.clip(roi, 0, 255).astype(np.uint8)
    return out


HERD_PARTS = [  # heads (slow nods), tails (sway), torsos (breathing) - 1920 px plate, crop y0 = 140
    (188, 458, 55, 40, 2.0, 2.5, .16, 0.0), (600, 495, 50, 38, 1.8, 2.2, .14, 1.3), (1006, 441, 55, 40, 2.2, 2.6, .17, 2.1), (1350, 458, 55, 40, 1.8, 2.4, .15, .7),
    (650, 529, 70, 25, 0, 3.0, .22, .4), (1038, 560, 70, 25, 0, 3.2, .2, 1.9), (1462, 541, 70, 25, 0, 2.8, .24, 2.8), (1850, 554, 70, 25, 0, 3.0, .21, 1.1),
    (430, 520, 110, 60, 0, 1.0, .25, 0), (770, 540, 100, 55, 0, 1.0, .27, 1), (1190, 530, 110, 60, 0, 1.0, .24, 2), (1550, 530, 110, 60, 0, 1.0, .26, 3),
]


def dino_ai_herd2(t, d, flash_at=2.4, mx=330, my=175, mR=66):
    base = living(ai_plate('herd', 140), t, HERD_PARTS, fern_y=735, water=(615, 860), mist=(520, 150, .10), par=-6 * eio(t / d))
    k = _flash_k(t, flash_at)
    img = M.render(W, H, mx, my, mR, 0, 0, M.sun_phase(8, 0), gain=1.15, bg=base, tex=moon_no_tycho(), earthshine=0)
    img = add_glow(img, mx, my, mR * 1.6, (200, 210, 225), .10)
    if k > 0:
        x, y, _ = M.project(*TYCHO, mx, my, mR)
        img = add_glow(img, x, y, 3 + 5 * min(1, (t - flash_at) * 3), (255, 252, 240), 1.1 * k + .25)
        img = add_glow(img, x, y, 22, (255, 245, 225), .18 * k)
        img = cv2.addWeighted(img, 1.0, np.full_like(img, (60, 55, 50)), float(np.clip(k * .22, 0, .45)), 0)
    img = kenburns(img, t, d, 1.0, 1.06, mx + 300, my + 200)
    img = shake(img, t, flash_at, amp=8, decay=3)
    def fn(c):                                            # labels drawn after the camera move, so they never crop
        txt(c, '108 MILLION YEARS AGO', 90, 1000, 52, G1, ramp(t, .2, .6), align='l', font=BEBAS)
        txt(c, 'AI ILLUSTRATION · MOON: NASA, OUR GLOBE', W - 40, 1040, 22, W1, .7, align='r')
    return draw(img, fn)


def dino_ai_hunter2(t, d, flash_at=-2.0, look=0.3):
    # head lifts and turns toward the flash (eased), chest breathes, tail and treetops sway
    u = eio((t - look) / 1.4)
    parts = [(735, 290, 150, 120, -9 * u, -14 * u, 0, 0),   # constant offset (freq 0): the head raises toward the flash
             (735, 290, 150, 120, .8, .8, .5, 0),          # small living motion on top
             (980, 470, 170, 150, -3 * u, -5 * u, 0, 0),    # neck follows
             (1050, 620, 160, 140, 0, 1.6, .28, 0),         # breathing
             (1840, 650, 160, 90, 0, 4.0, .2, .8),          # tail tip
             (1500, 200, 300, 250, 2.5, 0, .12, 1.4)]       # treetops
    base = living(ai_plate('hunter', 90), t, parts, fern_y=760, par=-5 * eio(t / d))
    k = _flash_k(t, flash_at)
    f = base.astype(np.float32)
    f += (np.exp(-(((_XX - 800) / 520) ** 2 + ((_YY - 360) / 420) ** 2)) * k * 55)[..., None]
    img = np.clip(f, 0, 255).astype(np.uint8)
    ex, ey = 862 - 9 * u, 297 - 14 * u
    img = add_glow(img, ex, ey, 4 + 3 * k, (255, 250, 235), .6 * min(k, 1.5))
    img = add_glow(img, 120, 90, 60, (255, 250, 235), .35 * k)
    img = kenburns(img, t, d, 1.0, 1.10, ex, ey)
    def fn(c): txt(c, 'AI ILLUSTRATION', W - 40, 1040, 22, W1, .7, align='r')
    return draw(img, fn)


DRINK_PARTS = [(825, 709, 60, 50, 0, 6.0, .35, 0), (1037, 721, 60, 50, 0, 5.0, .3, 1.5), (1125, 815, 70, 55, 0, 6.5, .33, 2.6),
               (1300, 690, 140, 90, 0, 1.2, .25, 1)]


def dino_ai_drinkers(t, d, moon_=True, mx=330, my=170, mR=62):
    base = living(ai_plate('drinkers', 110), t, DRINK_PARTS, fern_y=820, water=(640, 1080), par=-5 * eio(t / d))
    if moon_:                                              # today's Moon, Tycho and all, over their lake
        base = M.render(W, H, mx, my, mR, 0, 0, M.sun_phase(8, 0), gain=1.15, bg=base, earthshine=0)
        base = add_glow(base, mx, my, mR * 1.6, (200, 210, 225), .10)
    img = kenburns(base, t, d, 1.0, 1.06, 1000, 700)
    def fn(c): txt(c, 'AI ILLUSTRATION', W - 40, 1040, 22, W1, .7, align='r')
    return draw(img, fn)


def dino_test2(t, d=None):
    if t < 5.5: return dino_ai_herd2(t, 5.5)
    if t < 9.5: return dino_ai_hunter2(t - 5.5, 4.0, flash_at=-3.1)
    return dino_ai_drinkers(t - 9.5, 4.0)
