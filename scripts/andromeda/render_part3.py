"""Short 31 (Part 3, find Andromeda) footage: f_00000.jpg... 1080x1920 @30 fps, timed by a timing JSON (word starts).

Real sky over Kolkata at 19:30 IST, 16 Dec 2026 (Yale Bright Star Catalogue + ESA Gaia EDR3 map), Andromeda as the
Hubble 2025 mosaic at its true place, size and angle. One continuous camera: wide sky -> punch into Andromeda ->
guess vs the Moon (true scale) -> six Moons wide -> back out: dark spot, north, zigzag, the deeper V -> orbit view
(closer each night) -> light-travel beam -> settle exactly on frame 0 (loop).

Usage: python3 scripts/andromeda/render_part3.py TIMING.json OUT_DIR [--frames a-b] [--stills 0,90,...]
"""
import sys, os, math, json, numpy as np, cv2, cairocffi as cairo
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import part3_scenes as P
import realsky as RS
import render_footage as R
from render_footage import ramp, ease, text, pill, caption

W, H, FPS = 1080, 1920, 30
GOLD = (1, .78, .25); WHITE = (1, 1, 1); SKYBLUE = (.55, .85, 1)
CACHE = '/tmp/p3cache'

# ---------------------------------------------------------------- levels (multi-resolution sky)
LEVELS = [  # name, vfov (deg) of a 2160x3840 render, centred on: 'wide' camera or Andromeda; preferred output ppd range
    ('L0', 62.0, 'wide', 0, 66),
    ('L1', 28.0, 'm31', 66, 158),
    ('L2', 12.0, 'm31', 158, 420),
    ('L3', 4.5, 'm31', 420, 1050),
    ('L4', 1.8, 'm31', 1050, 1e9),
]
LW, LH = 2160, 3840

def level_cam(vfov, centre):
    if centre == 'wide': return P.cam(343.0, 52.0, vfov, LW, LH)
    c0 = P.cam()
    v = c0.eq_to_enu(*P.M31); alt = math.degrees(math.asin(v[2])); az = math.degrees(math.atan2(v[0], v[1])) % 360
    return P.cam(az, alt, vfov, LW, LH)

def m31_layers(c):
    """Premultiplied screen-blend layers (uint8) for the full Hubble disk and the naked-eye core smudge."""
    blank = np.zeros((c.h, c.w, 3), np.float32)
    full, xy = P.place_m31(blank, c, 1.0, 0.0)
    core, _ = P.place_m31(blank, c, 1.0, 1.0)
    ppd = c.px_per_deg()
    sig = max(1.0, 0.10 * ppd)
    smudge = cv2.GaussianBlur(core, (0, 0), sig) * 1.35
    return (np.clip(full * 255, 0, 255).astype(np.uint8), np.clip(smudge * 255, 0, 255).astype(np.uint8))

def build_levels():
    os.makedirs(CACHE, exist_ok=True)
    out = []
    for name, vfov, centre, lo, hi in LEVELS:
        c = level_cam(vfov, centre)
        f = {k: f'{CACHE}/{name}-{k}.png' for k in ('sky', 'full', 'smudge', 'city')}
        if not all(os.path.exists(p) for k, p in f.items() if k != 'city' or name == 'L0'):
            ppd = c.px_per_deg()
            sres = 2.7 * max(1.0, ppd / 60.0) ** 0.4     # stars stay point-like when zoomed
            img, alt = RS.render_sky(c, P.catalog(), mw_gain=1.05, glow_city=0.35, star_gain=1.0, sres=sres)
            cv2.imwrite(f['sky'], RS.tonemap(img * 1.12))
            if name == 'L0':
                imgc, altc = RS.render_sky(c, P.catalog(), mag_limit=3.2, mw_gain=0.0, glow_city=0.0, star_gain=0.7, sres=2.7)
                hz = np.clip(1 - altc / 60, 0, 1)[..., None]
                imgc = imgc * 0.8 + np.array([0.10, 0.13, 0.19], np.float32) + hz ** 1.6 * np.array([0.10, 0.20, 0.34], np.float32)
                cv2.imwrite(f['city'], RS.tonemap(imgc))
            fu, sm = m31_layers(c)
            cv2.imwrite(f['full'], fu); cv2.imwrite(f['smudge'], sm)
        L = dict(name=name, cam=c, lo=lo, hi=hi, ppd=c.px_per_deg(),
                 sky=cv2.imread(f['sky']), full=cv2.imread(f['full']), smudge=cv2.imread(f['smudge']),
                 city=cv2.imread(f['city']) if name == 'L0' else None)
        L['xy'] = c.project(*P.M31)
        L['north'] = P.screen_angle(c, *P.M31, 0.0)
        out.append(L)
    return out

C0 = P.cam()                                  # the frame-0 camera (output resolution)
M31_0 = C0.project(*P.M31)                    # Andromeda on frame 0
PPD0 = C0.px_per_deg()
NORTH0 = P.screen_angle(C0, *P.M31, 0.0)

def affine(L, ppd, anchor):
    """Level image -> output: Andromeda lands on `anchor`, scale gives `ppd` px/deg, orientation matches frame 0."""
    s = ppd / L['ppd']
    rot = L['north'] - NORTH0
    M = cv2.getRotationMatrix2D(L['xy'], -rot, s)
    M[0, 2] += anchor[0] - L['xy'][0]; M[1, 2] += anchor[1] - L['xy'][1]
    return M

def weights(ppd):
    lp = math.log(ppd); ws = []
    for i, L in enumerate(LEVELS_RT):
        lo, hi = math.log(max(L['lo'], 1e-3)), math.log(L['hi'])
        a = 1.0 if i == 0 else ramp(lp, lo - .06, lo + .06)
        b = 1.0 if i == len(LEVELS_RT) - 1 else 1 - ramp(lp, hi - .06, hi + .06)
        ws.append(min(a, b))
    return ws

def screen(a, b):
    return 255 - cv2.multiply(255 - a, 255 - b, scale=1 / 255)

def sky_view(ppd, anchor, w_full, w_smudge, city=0.0):
    out = None
    for L, wt in zip(LEVELS_RT, weights(ppd)):
        if wt <= 0.001: continue
        M = affine(L, ppd, anchor)
        base = L['sky']
        if city > 0 and L['city'] is not None:
            base = cv2.addWeighted(L['sky'], 1 - city, L['city'], city, 0)
        sk = cv2.warpAffine(base, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        m = None
        if w_full > 0.002:
            m = cv2.warpAffine(L['full'], M, (W, H), flags=cv2.INTER_LINEAR)
            m = cv2.convertScaleAbs(m, alpha=w_full)
        if w_smudge > 0.002:
            sm = cv2.convertScaleAbs(cv2.warpAffine(L['smudge'], M, (W, H), flags=cv2.INTER_LINEAR), alpha=w_smudge)
            m = sm if m is None else cv2.max(m, sm)
        img = screen(sk, m) if m is not None else sk
        out = img if out is None else cv2.addWeighted(out, 1 - wt, img, wt, 0)
    return out

# ---------------------------------------------------------------- rooftop and star overlays (frame-0 coordinates)
ROOF = P.rooftop()
def roof_view(img, ppd, anchor, alpha=1.0):
    s = ppd / PPD0
    if s > 3 or alpha <= 0: return img
    M = cv2.getRotationMatrix2D(M31_0, 0, s); M[0, 2] += anchor[0] - M31_0[0]; M[1, 2] += anchor[1] - M31_0[1]
    r = cv2.warpAffine(ROOF, M, (W, H), flags=cv2.INTER_LINEAR)
    if alpha < 1: r[..., 3] = (r[..., 3].astype(np.float32) * alpha).astype(np.uint8)
    return P.over(img, r)

def to_out(xy, ppd, anchor):
    s = ppd / PPD0
    return (anchor[0] + (xy[0] - M31_0[0]) * s, anchor[1] + (xy[1] - M31_0[1]) * s)

CASXY = {k: C0.project(*v) for k, v in P.CAS.items()}
_cat = P.catalog()
_bright = _cat[_cat[:, 2] < 2.9]
BRIGHT = [C0.project(r[0], r[1]) for r in _bright]
BRIGHT = [p for p in BRIGHT if -50 < p[0] < W + 50 and -50 < p[1] < 1650]
_mid = _cat[_cat[:, 2] < 4.6]
OURS = []
for r in _mid:
    x, y = C0.project(r[0], r[1])
    if -20 < x < W + 20 and -20 < y < 1650: OURS.append((x, y, max(0.0, (4.6 - r[2]) / 3.5)))

# ---------------------------------------------------------------- the camera path
def lerp(a, b, u): return a + (b - a) * u
def lerp2(a, b, u): return (lerp(a[0], b[0], u), lerp(a[1], b[1], u))
def logl(a, b, u): return math.exp(lerp(math.log(a), math.log(b), u))

A_FRAME0 = M31_0
A_WIDE2 = (M31_0[0] + 25, M31_0[1] + 95)      # finder framing: Andromeda lower, below the step chip
PPD_WIDE2 = PPD0 * 1.1

def camera(t, T):
    """-> ppd, anchor, w_full, w_smudge, city, roof alpha"""
    tr = T['trillion']; b3 = T['b3']; b4 = T['b4']; eyes = T['eyes']; b5 = T['b5']; b8 = T['b8']; tot = T['total']
    if t < tr:                                          # frame 0: slow push-in while the voice starts
        u = ease(t / max(.01, tr))
        return PPD0 * (1 + .05 * u), lerp2(A_FRAME0, (A_FRAME0[0] + 6, A_FRAME0[1] + 30), u), .18, 1.0, 0.0, 1.0
    pin = (PPD0 * 1.05, (A_FRAME0[0] + 6, A_FRAME0[1] + 30))
    if t < b3 - .30:                                    # punch into the Hubble mosaic on "trillion"
        u = ramp(t, tr, tr + 1.0); u2 = ramp(t, tr + 1.0, b3 - .30)
        ppd = logl(pin[0], 640, u) * (1 + .12 * u2)
        return ppd, lerp2(pin[1], (540, 900), ease(u)), lerp(.18, 1.0, ramp(t, tr, tr + .5)), lerp(1, 0, ramp(t, tr, tr + .5)), 0, 1
    G = (190.0, (400, 820))                             # the guess view
    if t < b4:
        u = ramp(t, b3 - .30, b3 + .25)
        ppd = logl(640 * 1.12, G[0], u) * (1 + .03 * ramp(t, b3, b4))
        return ppd, lerp2((540, 900), G[1], u), lerp(1, 0, u), lerp(0, 1, u), 0, 0
    S6 = (265.0, (600, 640))                            # six Moons wide
    if t < b5:
        u = ramp(t, b4, b4 + .7)
        ppd = logl(G[0] * 1.03, S6[0], u) * (1 + .03 * ramp(t, b4 + .7, b5))
        wf = ramp(t, b4, b4 + .5) * (1 - ramp(t, eyes, eyes + .8))
        return ppd, lerp2(G[1], S6[1], u), wf, 1.0, 0, 0
    if t < T['b7'] - .05:                               # back out to the finder framing; city glow, then dark
        u = ramp(t, b5, b5 + .85)
        ppd = logl(S6[0] * 1.03, PPD_WIDE2, u)
        city = ramp(t, b5 + .2, b5 + .6) * (1 - ramp(t, T['dark'], T['dark'] + .7))
        return ppd, lerp2(S6[1], A_WIDE2, ease(u)), 0, 1.0, city, 1.0
    if t < b8:                                          # orbit view is drawn separately; keep the sky for the cut back
        return PPD_WIDE2, A_WIDE2, 0, 1.0, 0, 1
    # light beam, then settle exactly on frame 0 for the loop
    u = ramp(t, tot - 1.25, tot - 1 / FPS)
    return lerp(PPD_WIDE2, PPD0, u), lerp2(A_WIDE2, A_FRAME0, ease(u)), .18 * u, 1.0, 0, 1

# ---------------------------------------------------------------- overlays
def ring(c, x, y, r, a, col=GOLD, lw=4):
    if a <= 0: return
    c.new_path()
    c.set_source_rgba(*col, .18 * a); c.set_line_width(lw * 3.5); c.arc(x, y, r, 0, 2 * math.pi); c.stroke()
    c.set_source_rgba(*col, a); c.set_line_width(lw); c.arc(x, y, r, 0, 2 * math.pi); c.stroke()

def glow(c, x, y, r, a, col=GOLD):
    if a <= 0: return
    c.new_path()
    g = cairo.RadialGradient(x, y, 0, x, y, r); g.add_color_stop_rgba(0, *col, .55 * a); g.add_color_stop_rgba(1, *col, 0)
    c.set_source(g); c.arc(x, y, r, 0, 2 * math.pi); c.fill()

def chip(c, s, a, y=372, size=46, col=WHITE):
    pill(c, s, W / 2, y, size, col, a)

def label(c, s, x, y, size, col, a, align='c'):
    if a <= 0: return
    c.select_font_face('Poppins', 0, 1); c.set_font_size(size); xb, yb, ew, eh, _, _ = c.text_extents(s)
    if align == 'l': x = x + ew / 2
    if align == 'r': x = x - ew / 2
    text(c, s, x, y, size, col, a)

MOON = None
def moon_sprite(d):
    global MOON
    if MOON is None:
        im = cv2.imread('assets/nasa/moon-photos/moon.png', cv2.IMREAD_UNCHANGED)[562:2558, 82:2078]
        MOON = im
    d = max(4, int(round(d)))
    return cv2.resize(MOON, (d, d), interpolation=cv2.INTER_AREA)

def paste_rgba(dst, spr, x, y, a=1.0):
    h, w = spr.shape[:2]; x0, y0 = int(round(x - w / 2)), int(round(y - h / 2))
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if xa >= xb or ya >= yb or a <= 0: return
    s = spr[ya - y0:yb - y0, xa - x0:xb - x0]
    al = (s[..., 3:4].astype(np.float32) / 255) * a
    dst[ya:yb, xa:xb] = (dst[ya:yb, xa:xb] * (1 - al) + s[..., :3] * al).astype(np.uint8)

def bar(c, t, T):
    a = ramp(t, 2.35, 2.6) * (1 - ramp(t, T['total'] - .75, T['total'] - .3))
    caption(c, [('CAN YOU FIND IT?', WHITE)], a, y=250)

def twinkle(c, t, ppd, anchor, a):
    if a <= 0: return
    for i, p in enumerate(BRIGHT):
        x, y = to_out(p, ppd, anchor)
        if not (0 <= x < W and 0 <= y < H): continue
        k = .5 + .5 * math.sin(t * (3.1 + (i * 1.7) % 2.3) + i * 2.1)
        glow(c, x, y, 9 + 5 * k, .35 * k * a, (1, 1, 1))

# ---------------------------------------------------------------- orbit view (Part 2 callback)
ORB = {}
def orbit_static():
    if ORB: return ORB
    import photo_scenes as PS
    rng = np.random.default_rng(3); bg = np.zeros((H, W, 3), np.uint8); bg[:] = (8, 3, 2)
    for _ in range(1100):
        x, y = int(rng.uniform(0, W)), int(rng.uniform(0, H)); b = int(rng.uniform(50, 220))
        cv2.circle(bg, (x, y), 1, (b, b, b), -1, cv2.LINE_AA)
    ORB['bg'] = bg
    im, m, c = PS.m31_feathered(.06); ORB['m31'] = R.icon(im, m, c, -30, 520, 260)
    mw = cv2.imread('assets/nasa/small-world/milky-way-pia10748-r180.webp'); ORB['mw'] = R.mw_icon(mw)
    ORB['mw'] = (cv2.resize(ORB['mw'][0], (420, 420)), cv2.resize(ORB['mw'][1], (420, 420)))
    return ORB

def fmt(n): return f'{int(n):,}'

def orbit_frame(t, T):
    st = orbit_static(); img = st['bg'].copy()
    b7, ten, closer, b8 = T['b7'], T['ten'], T['closer'], T['b8']
    u_in = ramp(t, b7 - .05, b7 + .3)
    move = ease(ramp(t, ten, ten + 1.3))
    ya, yb = 520, 1225
    y_now = ya + 150 * move
    R.paste_screen(img, st['mw'], 540, yb, .95 * u_in)
    if move > 0: R.paste_screen(img, st['m31'], 540, ya, .28 * u_in)      # last night (ghost)
    R.paste_screen(img, st['m31'], 540, y_now, u_in)
    bgra, s, c = R.surf_from(img)
    c.set_source_rgba(1, 1, 1, .35 * u_in); c.set_line_width(3); c.set_dash([10, 12])
    c.move_to(540, y_now + 90); c.line_to(540, yb - 120); c.stroke(); c.set_dash([])
    label(c, 'ANDROMEDA', 540, ya - 140, 44, WHITE, u_in)
    label(c, 'US', 800, yb + 18, 50, SKYBLUE, u_in, 'l')
    if move > 0:
        label(c, 'LAST NIGHT', 815, ya + 12, 34, (1, 1, 1), .6 * ramp(t, ten, ten + .4), 'l')
        label(c, 'TONIGHT', 815, y_now + 12, 40, GOLD, ramp(t, ten + .7, ten + 1.1), 'l')
    km = 9_500_000 * ease(ramp(t, ten, ten + 1.4))
    if t >= ten - .05:
        label(c, f'{fmt(km)} KM', 540, 870, 76, GOLD, ramp(t, ten - .05, ten + .15))
        label(c, 'CLOSER', 540, 940, 46, WHITE, ramp(t, ten, ten + .3))
    pill(c, '= 25 TRIPS TO THE MOON', W / 2, 1040, 44, WHITE, ramp(t, closer - .1, closer + .2))
    bar(c, t, T)
    s.flush(); return cv2.cvtColor(bgra, cv2.COLOR_BGRA2BGR)

# ---------------------------------------------------------------- one frame
def frame(f, T):
    t = f / FPS
    b7, b8 = T['b7'], T['b8']
    if b7 - .05 <= t < b8 - .05:
        return orbit_frame(t, T)
    ppd, anchor, wf, ws, city, roof = camera(t, T)
    img = sky_view(ppd, anchor, wf, ws, city)
    img = roof_view(img, ppd, anchor, roof)
    bgra, s, c = R.surf_from(img)
    mx, my = to_out(M31_0, ppd, anchor)
    wide = ppd < 60
    twinkle(c, t, ppd, anchor, (1 - ramp(t, T['trillion'] - .1, T['trillion'] + .3)) if t < T['b5'] else ramp(t, T['b5'] + .6, T['b5'] + 1.0) * (1 - city))
    # --- beat 1: a sweep lights up the stars as ours (blue); Andromeda is left out
    if t < T['except_'] + .6:
        sweep = -200 + (H + 400) * ramp(t, .05, T['except_'] - .2)
        sa = 1 - ramp(t, T['except_'] - .1, T['except_'] + .5)
        for i, p in enumerate(OURS):
            x, y = to_out(p[:2], ppd, anchor)
            if y > 1650: continue
            dy = sweep - y
            k = math.exp(-(dy / 120) ** 2) if dy < 0 else .35 + .65 * math.exp(-(dy / 260) ** 2)
            if dy < -300: continue
            glow(c, x, y, 12 + 14 * p[2], .85 * k * sa, (.55, .8, 1))
        if 0 < sweep < 1500:
            g = cairo.LinearGradient(0, sweep - 200, 0, sweep + 40)
            g.add_color_stop_rgba(0, .55, .8, 1, 0); g.add_color_stop_rgba(.8, .55, .8, 1, .07 * sa); g.add_color_stop_rgba(1, .55, .8, 1, 0)
            c.new_path(); c.set_source(g); c.rectangle(0, sweep - 200, W, 240); c.fill()
        label(c, 'OUR GALAXY', W / 2, 1300, 58, SKYBLUE, ramp(t, .5, .8) * (1 - ramp(t, T['except_'] - .2, T['except_'] + .1)))
    # --- beat 1-2: the ring, "except", "another galaxy", "a trillion stars"
    if t < T['b3']:
        ex = T['except_']
        pulse = .5 + .5 * math.sin((t - .3) * 5.2)
        r = 58 + 7 * pulse - 14 * ease(ramp(t, ex, ex + .35))
        a = (.45 + .35 * pulse) if t < ex else 1.0
        a *= 1 - ramp(t, T['trillion'], T['trillion'] + .35)
        ring(c, mx, my, r * ppd / PPD0 if t > T['trillion'] else r, a)
        glow(c, mx, my, 120, .9 * (ramp(t, ex, ex + .12) * (1 - ramp(t, ex + .25, ex + .9))))
        an = ramp(t, T['another'] - .1, T['another'] + .15) * (1 - ramp(t, T['trillion'] + .2, T['trillion'] + .5))
        label(c, 'ANOTHER', mx + 80, my - 8, 50, GOLD, an, 'l'); label(c, 'GALAXY', mx + 80, my + 48, 50, GOLD, an, 'l')
        tr = ramp(t, T['trillion'] + .25, T['trillion'] + .5)
        label(c, '1 TRILLION STARS', W / 2, 520, 70, GOLD, tr * (1 - ramp(t, T['b3'] - .35, T['b3'] - .15)))
        label(c, 'ANDROMEDA  ·  NASA / ESA / HUBBLE', W / 2, 1300, 28, (.8, .8, .8), .8 * tr * (1 - ramp(t, T['b3'] - .35, T['b3'] - .15)))
    # --- beat 3: guess vs the Moon at true scale
    if T['b3'] - .1 <= t < T['b4'] + .9:
        a = ramp(t, T['b3'] + .05, T['b3'] + .35)
        fade_out = 1 - ramp(t, T['b4'] + .2, T['b4'] + .6)
        d = 0.52 * ppd
        perp = math.radians(P.screen_angle(C0, *P.M31, P.M31_PA) + 90)
        moon_x, moon_y = mx + 1.55 * ppd, my
        c.save()
        s.flush()
        arr = np.ndarray((H, W, 4), np.uint8, buffer=s.get_data())
        mv = moon_sprite(d)
        paste_rgba_bgra(arr, mv, moon_x, moon_y, a * fade_out)
        s.mark_dirty(); c.restore()
        label(c, 'MOON', moon_x, moon_y + d / 2 + 50, 34, (.85, .85, .85), a * fade_out)
        g1 = .5 + .5 * math.sin(t * 7); g2 = .5 + .5 * math.sin(t * 7 + math.pi)
        aa = ramp(t, T['smaller'] - .1, T['smaller'] + .15) * (1 - ramp(t, T['b4'] - .1, T['b4'] + .15))
        bb = ramp(t, T['bigger'] - .1, T['bigger'] + .15) * (1 - ramp(t, T['b4'] - .1, T['b4'] + .15))
        pill(c, 'SMALLER?', 300, 1180, 52, SKYBLUE, aa * (.75 + .25 * g1))
        pill(c, 'BIGGER?', 780, 1180, 52, GOLD, bb * (.75 + .25 * g2))
    # --- beat 4: six Moons wide, then what your eyes see
    if T['b4'] <= t < T['b5'] + .3:
        ang = math.radians(P.screen_angle(C0, *P.M31, P.M31_PA))
        ax, ay = math.cos(ang), -math.sin(ang)          # along the galaxy (screen, y down)
        px, py = -ay, ax                                 # perpendicular
        if py < 0: px, py = -px, -py                     # put the row below the galaxy
        d = 0.52 * ppd; L = 6 * d
        out_a = (1 - ramp(t, T['eyes'], T['eyes'] + .5))
        s.flush(); arr = np.ndarray((H, W, 4), np.uint8, buffer=s.get_data())
        for k in range(6):
            tk = T['b4'] + .45 + k * .12
            a = ramp(t, tk, tk + .12) * out_a
            if a <= 0: continue
            off = (k - 2.5) * d
            x = mx + ax * off + px * (1.2 * ppd); y = my + ay * off + py * (1.2 * ppd)
            paste_rgba_bgra(arr, moon_sprite(d), x, y, a)
        s.mark_dirty()
        n6 = sum(1 for k in range(6) if t >= T['b4'] + .45 + k * .12)
        label(c, f'{n6} MOON{"S" if n6 != 1 else ""} WIDE' if n6 < 6 else '6 MOONS WIDE', W / 2, 1265, 72, GOLD,
              ramp(t, T['b4'] + .4, T['b4'] + .55) * out_a)
        ey = ramp(t, T['eyes'] + .3, T['eyes'] + .6) * (1 - ramp(t, T['b5'] - .1, T['b5'] + .2))
        label(c, 'YOUR EYES SEE THIS', W / 2, 1180, 64, WHITE, ey)
        ring(c, mx, my, 0.75 * ppd, .8 * ey, WHITE, 3)
    # --- beat 5-6: dark spot, north, zigzag, the deeper V
    if T['b5'] + .3 <= t < T['b7']:
        st_a = 1 - ramp(t, T['b7'] - .25, T['b7'])
        if t >= T['dark'] - .1: chip(c, '1 · DARK SPOT', st_a * ramp(t, T['dark'] - .1, T['dark'] + .15) * (1 - ramp(t, T['north'] - .2, T['north'])))
        if t >= T['north'] - .2:
            chip(c, '2 · LOOK NORTH', st_a * ramp(t, T['north'] - .1, T['north'] + .15) * (1 - ramp(t, T['deeper'] - .2, T['deeper'])))
            na = st_a * ramp(t, T['north'], T['north'] + .3) * (1 - ramp(t, T['deeper'], T['deeper'] + .4))
            nx = 660
            label(c, 'NORTH', nx, 1330, 52, GOLD, na)
            c.new_path(); c.set_source_rgba(*GOLD, na); c.set_line_width(5); c.move_to(nx, 1350); c.line_to(nx, 1385); c.stroke()
            c.move_to(nx - 14, 1372); c.line_to(nx, 1392); c.line_to(nx + 14, 1372); c.stroke()
        # zigzag
        z0 = T['zigzag'] - .1
        pts = [to_out(CASXY[k], ppd, anchor) for k in P.CAS_ORDER]
        za = st_a * ramp(t, z0, z0 + .2)
        if za > 0:
            prog = ramp(t, z0, z0 + .9) * 4
            c.set_line_cap(1); c.set_line_join(1)
            for lw, la in ((14, .16), (5, .95)):
                c.set_source_rgba(*GOLD, la * za); c.set_line_width(lw); c.move_to(*pts[0])
                for i in range(1, 5):
                    fr = min(1, max(0, prog - (i - 1)))
                    if fr <= 0: break
                    c.line_to(pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * fr, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * fr)
                c.stroke()
            for i, p in enumerate(pts):
                if prog >= i - .05: glow(c, p[0], p[1], 26, za); c.set_source_rgba(1, 1, 1, za); c.arc(p[0], p[1], 5, 0, 7); c.fill()
        # the deeper V and its arrow
        if t >= T['deeper'] - .1:
            va = st_a * ramp(t, T['deeper'] - .1, T['deeper'] + .2)
            A, B, Cc = pts[0], pts[1], pts[2]
            c.set_source_rgba(*GOLD, .22 * va); c.move_to(*A); c.line_to(*B); c.line_to(*Cc); c.close_path(); c.fill()
            chip(c, '3 · FOLLOW THE V', va)
            u1 = np.array(A) - np.array(B); u2 = np.array(Cc) - np.array(B)
            bis = -(u1 / np.linalg.norm(u1) + u2 / np.linalg.norm(u2)); bis /= np.linalg.norm(bis)
            dist = math.hypot(mx - B[0], my - B[1])
            p1 = ramp(t, T['deeper'] + .25, T['deeper'] + .95)
            e1 = (B[0] + bis[0] * dist * .78 * p1, B[1] + bis[1] * dist * .78 * p1)
            c.set_source_rgba(*GOLD, va); c.set_line_width(6); c.set_dash([18, 12]); c.move_to(B[0] + bis[0] * 20, B[1] + bis[1] * 20); c.line_to(*e1); c.stroke(); c.set_dash([])
            if p1 > 0:   # arrow head
                hx, hy = e1; ang = math.atan2(bis[1], bis[0])
                c.move_to(hx + 24 * math.cos(ang), hy + 24 * math.sin(ang))
                c.line_to(hx + 16 * math.cos(ang + 2.4), hy + 16 * math.sin(ang + 2.4))
                c.line_to(hx + 16 * math.cos(ang - 2.4), hy + 16 * math.sin(ang - 2.4)); c.close_path(); c.fill()
            p2 = ramp(t, T['deeper'] + .95, T['deeper'] + 1.35)
            if p2 > 0:
                tip = (B[0] + bis[0] * dist * .78, B[1] + bis[1] * dist * .78)
                cx_, cy_ = (tip[0] + mx) / 2 + 40, (tip[1] + my) / 2 - 30
                c.new_path(); c.set_source_rgba(*GOLD, va); c.set_line_width(5); c.set_dash([10, 10])
                n = 16; c.move_to(*tip)
                for k in range(1, int(n * p2) + 1):
                    q = k / n; x = (1 - q) ** 2 * tip[0] + 2 * (1 - q) * q * cx_ + q * q * mx; y = (1 - q) ** 2 * tip[1] + 2 * (1 - q) * q * cy_ + q * q * my
                    c.line_to(x, y)
                c.stroke(); c.set_dash([])
            fa = ramp(t, T['way'] - .35, T['way'] - .05)
            ring(c, mx, my, 44 + 30 * (1 - fa), fa * st_a)
            glow(c, mx, my, 110, fa * st_a * .8)
            label(c, 'ANDROMEDA', mx + 70, my + 12, 36, GOLD, fa * st_a, 'l')
    # --- beat 8: the light you'll see
    if t >= T['b8'] - .05:
        endf = 1 - ramp(t, T['total'] - .55, T['total'] - .2)
        u = ramp(t, T['light'], T['light'] + 1.0)
        if u > 0:
            x0, y0 = mx, my; x1, y1 = W / 2, H + 40
            g = cairo.LinearGradient(x0, y0, x1, y1)
            g.add_color_stop_rgba(0, *GOLD, .85 * endf); g.add_color_stop_rgba(1, *GOLD, .05 * endf)
            c.set_source(g); c.set_line_width(5)
            c.move_to(x0, y0); c.line_to(x0 + (x1 - x0) * u, y0 + (y1 - y0) * u); c.stroke()
            for k in range(5):   # travelling photons
                q = ((t * .55 + k / 5) % 1) * u
                glow(c, x0 + (x1 - x0) * q, y0 + (y1 - y0) * q, 22, .9 * endf, (1, .9, .6))
        la = ramp(t, T['left'] - .1, T['left'] + .2) * endf
        tf = 1 - ramp(t, T['total'] - 1.35, T['total'] - 1.05)
        label(c, 'LEFT 2,500,000 YEARS AGO', W / 2, 400, 54 * (1 + .25 * (1 - ease(ramp(t, T['left'] - .1, T['left'] + .25)))), GOLD, la * tf)
        label(c, 'HUMANS LIKE US: ~300,000 YEARS', W / 2, 462, 34, WHITE, ramp(t, T['humans'] - .1, T['humans'] + .2) * endf * tf)
        ring(c, mx, my, 46, .9 * endf * ramp(t, T['b8'], T['b8'] + .3))
    # frame-0 ring returns for the loop (matches t = 0)
    if t > T['total'] - .55:
        pulse = .5 + .5 * math.sin(((t - T['total']) - .3) * 5.2)
        ring(c, mx, my, 58 + 7 * pulse, ramp(t, T['total'] - .5, T['total'] - .2) * (.45 + .35 * pulse))
    # proof tag
    tg = (ramp(t, 1.6, 2.0) * (1 - ramp(t, T['trillion'] - .2, T['trillion']))) + (ramp(t, T['b5'] + .9, T['b5'] + 1.2) * (1 - ramp(t, T['north'] - .3, T['north'])))
    if tg > 0:
        label(c, 'REAL SKY OVER KOLKATA  ·  16 DEC, 7:30 PM', W / 2, 1600, 26, (.75, .75, .78), .9 * min(1, tg))
    ta = ramp(t, .35, .6) * (1 - ramp(t, 2.1, 2.35))
    label(c, 'REAL SKY  ·  KOLKATA  ·  16 DEC, 7:30 PM', W / 2, 250, 34, (.88, .88, .92), ta)
    bar(c, t, T)
    s.flush()
    return cv2.cvtColor(bgra, cv2.COLOR_BGRA2BGR)

def paste_rgba_bgra(arr, spr, x, y, a):
    """Paste an RGBA (BGRA) sprite onto a cairo BGRA buffer."""
    h, w = spr.shape[:2]; x0, y0 = int(round(x - w / 2)), int(round(y - h / 2))
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if xa >= xb or ya >= yb or a <= 0: return
    sp = spr[ya - y0:yb - y0, xa - x0:xb - x0]
    al = (sp[..., 3:4].astype(np.float32) / 255) * a
    d = arr[ya:yb, xa:xb, :3].astype(np.float32)
    arr[ya:yb, xa:xb, :3] = (d * (1 - al) + sp[..., :3] * al).astype(np.uint8)

LEVELS_RT = []
def main():
    T = json.load(open(sys.argv[1])); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
    LEVELS_RT.extend(build_levels())
    N = int(round(T['total'] * FPS))
    a, b = 0, N - 1
    stills = None
    for i, x in enumerate(sys.argv):
        if x == '--frames': a, b = map(int, sys.argv[i + 1].split('-'))
        if x == '--stills': stills = [int(v) for v in sys.argv[i + 1].split(',')]
    frames = stills if stills is not None else range(a, min(b, N - 1) + 1)
    for f in frames:
        cv2.imwrite(f'{out}/f_{f:05d}.jpg', frame(f, T), [cv2.IMWRITE_JPEG_QUALITY, 92])
    print('done', len(list(frames)), 'frames of', N)

if __name__ == '__main__':
    main()
