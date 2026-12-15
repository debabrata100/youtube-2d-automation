"""The three Shorts cut from long video 2 ("sleep", "step", "map"): vertical shot functions (1080 x 1920).

Shot functions read the Short's clock from api.NOW (seconds into the Short) and anchors with at(), because their
moves are timed to the narration, not to the shot's start. The long video's drawing helpers are reused where they
don't depend on a landscape frame; everything here is drawn for the vertical frame.
"""
import os, sys, math, functools, importlib.util, numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, os.path.join(ROOT, 'scripts', 'relativity'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'realsky'))
from longform import api
from longform import kinetic as K
from longform.api import put, at, ramp, ease, lerp, darken, blend, asset

_spec = importlib.util.spec_from_file_location('lv2_plugins', os.path.join(os.path.dirname(HERE), 'plugins.py'))
LV2 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(LV2)      # colours, dials, the Earth disc
TS, SF = LV2.TS, LV2.SF
VW, VH = 1080, 1920
AMBER, PEACH, ICE, WHITE, GREY = LV2.AMBER, LV2.PEACH, LV2.ICE, LV2.WHITE, LV2.GREY
Y = 365.25 * 86400
RENDERS = os.environ.get('LV2_RENDERS', '/tmp/lv2r')


# ------------------------------------------------------------------ shared helpers
def T(): return api.NOW

def ramp_at(a, b): return ramp(api.NOW, at(a), at(b))

_caps = {}
def vclip(path, t, zoom=1.0, zoom1=None, cx=.5, cy=.5, speed=1.0, d=6.0):
    """A clip filling the vertical frame (cover crop around cx, cy), with an optional slow push-in."""
    p = path if os.path.isabs(path) else asset(path)
    if p not in _caps: _caps[p] = [cv2.VideoCapture(p), -1, None]
    cap = _caps[p]; fps = cap[0].get(cv2.CAP_PROP_FPS) or 30; n = int(cap[0].get(cv2.CAP_PROP_FRAME_COUNT) or 1)
    fi = int(t * speed * fps) % max(1, n - 1)
    if fi != cap[1] + 1: cap[0].set(cv2.CAP_PROP_POS_FRAMES, fi)
    if fi != cap[1]:
        ok, fr = cap[0].read()
        cap[2] = fr if ok else cap[2]; cap[1] = fi
    fr = cap[2]
    if fr is None: return np.zeros((VH, VW, 3), np.uint8)
    z = zoom if zoom1 is None else lerp(zoom, zoom1, ease(min(1, max(0, t / d))))
    h, w = fr.shape[:2]; k = max(VW / w, VH / h) * z
    M = np.float32([[k, 0, VW / 2 - k * cx * w], [0, k, VH / 2 - k * cy * h]])
    return cv2.warpAffine(fr, M, (VW, VH), flags=cv2.INTER_LINEAR if k > 1 else cv2.INTER_AREA, borderMode=cv2.BORDER_REFLECT)


@functools.lru_cache(4)
def vstars(seed=7, dim=0.6):
    """The long video's star background, turned upright."""
    s = cv2.rotate(TS.stars_bg(seed), cv2.ROTATE_90_CLOCKWISE)
    return cv2.resize((s.astype(np.float32) * dim).astype(np.uint8), (VW, VH), interpolation=cv2.INTER_AREA)


def push(img, t, d, rate=.012, cap=.05):
    """Slow push-in of a whole held frame."""
    D = max(d, 3.0); z = 1 + min(rate * D, cap) * min(1, max(0, t / D))
    return cv2.warpAffine(img, np.float32([[z, 0, (1 - z) * VW / 2], [0, z, (1 - z) * VH / 2]]), (VW, VH), flags=cv2.INTER_LINEAR)


def glow(img, k=.6, sig=18):
    sm = cv2.GaussianBlur(cv2.resize(img, (VW // 4, VH // 4), interpolation=cv2.INTER_AREA), (0, 0), sig / 4)
    return cv2.add(img, (cv2.resize(sm, (VW, VH)).astype(np.float32) * k).astype(np.uint8))


def fmt(s):
    """A clock value the way the long video writes it."""
    a = abs(s)
    if a < 60: return f'{a:.1f} S' if a >= .995 else f'{a:.2f} S'
    if a < 3600: return f'{a / 60:.0f} MIN'
    if a < 2 * 86400: return f'{a / 3600:.1f} H' if a < 36000 else f'{a / 3600:.0f} H'
    if a < 2 * Y: return f'{a / 86400:,.0f} DAYS'
    return f'{a / Y:,.0f} YEARS'


def two_clocks(img, you, earth, op=1.0, y=250):
    """YOU (blue) and EARTH (gold), the long video's colours, across the top of the frame."""
    if op <= 0.01: return img
    sp = 2 * np.pi
    LV2._dial(img, 250, y, 62, sp * (you % 60) / 60, ICE, op)
    LV2._dial(img, VW - 250, y, 62, sp * ((earth / 3600) % 12) / 12 if earth < 2 * Y else sp * (earth / Y % 100) / 100, PEACH, op)
    put(img, 'YOU', 250, y + 76, align='c', op=op, size=26, weight=600, track=0.2, color=ICE)
    put(img, fmt(you), 250, y + 112, align='c', op=op, name='bebas', size=64, weight=None, color=WHITE)
    put(img, 'EARTH', VW - 250, y + 76, align='c', op=op, size=26, weight=600, track=0.2, color=PEACH)
    put(img, fmt(earth), VW - 250, y + 112, align='c', op=op, name='bebas', size=64, weight=None, color=WHITE)
    return img


def logi(t, t0, t1, v0, v1):
    """Value racing from v0 to v1 between t0 and t1, in log space (feels like a fast-forward that speeds up)."""
    u = min(1, max(0, (t - t0) / max(t1 - t0, 1e-3)))
    if u <= 0: return v0
    l0, l1 = math.log10(v0 + 1e-3), math.log10(v1 + 1e-3)
    return 10 ** lerp(l0, l1, ease(u)) - 1e-3


def label(img, s, y=1840):
    put(img, s, VW / 2, y, align='c', size=22, weight=500, track=0.08, color=GREY)
    return img


# ------------------------------------------------------------------ Short A: sleep one night, lose 56 years
def _bhv(t, start=0.0):
    return vclip(os.path.join(RENDERS, 'bhV.mp4'), t + start)


def a_bh(t, d):
    """Frame 0: the black hole fills the screen. 'You fall asleep': the view dims. 'You wake up': it comes back."""
    N = T(); img = _bhv(N)
    k = 1 - .6 * ease(ramp(N, at('W0:asleep') - .1, at('W0:asleep') + .9))
    k = min(1.0, k + .6 * ease(ramp(N, at('W0:wake') - .2, at('W0:wake') + .5)))
    img = darken(img, k)
    put(img, 'BLACK HOLE: OUR RENDER (REAL LIGHT BENDING)', VW / 2, 1840, align='c', op=ramp(N, 2.0, 2.4), size=22, weight=500, track=0.08, color=GREY)
    return img


def a_56(t, d):
    N = T(); img = darken(_bhv(N), .3)
    img = K.draw_line(img, '56 YEARS', N - at('W1:fifty') + .05, size=250, y=700, glow=0.7, stagger=0.05, accent=('56',))
    put(img, 'HAVE PASSED ON EARTH', VW / 2, 1000, align='c', op=ramp(N, at('W1:passed') - .2, at('W1:passed') + .3), size=40, weight=600, track=0.18, color=WHITE)
    return img


def a_friends(t, d):
    """Elderly friends, then the rooftop where they once waved you off, going dark."""
    N = T(); tp, tg = at('W2:phone'), at('W2:Most')
    if N < tp - .1:
        img = darken(vclip('elderly-couple-walking_pexels-5642849.mp4', N - at('L2') + .5, 1.0, 1.08, .55, .5, d=tp - at('L2')), .82)
    else:
        img = darken(vclip('rooftop-gathering_pexels-32284758.mp4', N - tp + 2.0, 1.0, 1.1, .45, .55, d=d), .78 - .4 * ramp(N, tg, at('L3') - .2))
    return img


def a_thorne(t, d):
    N = T(); img = darken(_bhv(N, 8.0), .8)
    u = ease(ramp(N, at('W3:tightest') - .3, at('W3:tightest') + .5))
    if u > 0:                                                     # your orbit, hugging the hole
        ov = img.copy(); cv2.ellipse(ov, (VW // 2, int(VH * .47)), (int(lerp(60, 300, u)), int(lerp(14, 60, u))), 0, 0, 360, (255, 220, 160), 3, cv2.LINE_AA)
        img = cv2.addWeighted(ov, u, img, 1 - u, 0)
    return img


def a_end(t, d):
    """Back to the full black hole (so the loop lands on frame 0); the question in the middle."""
    N = T(); img = _bhv(N)
    tq = at('W4:would'); tot = api.TL.total
    if N > tq - .2:
        o = 1 - ramp(N, tot - .55, tot - .1)
        if o > 0:
            img = K.draw_line(img, 'WOULD YOU', N - tq, size=170, y=640, glow=0.6, accent=(), opacity=o)
            img = K.draw_line(img, 'STILL GO?', N - tq - .25, size=170, y=820, glow=0.6, accent=('STILL',), opacity=o)
    return img


def a_clocks(img, t):
    """YOU sleeps 8 hours while EARTH races to 56 years; hidden on frame 0 and in the last half second (clean loop)."""
    ta, tw, tp = at('W0:asleep'), at('W0:wake'), at('W1:passed'); tot = api.TL.total
    op = ramp(t, ta - .1, ta + .3) * (1 - ramp(t, tot - .6, tot - .2))
    op *= 1 - .7 * ramp(t, at('L2') - .3, at('L2')) + .7 * ramp(t, at('L3') - .3, at('L3'))   # quieter over the friends
    you = 8 * 3600 * ease(ramp(t, ta + .2, tw))
    earth = max(you, logi(t, ta + .2, tp, 0.0, 56 * Y))        # Earth's clock is never behind yours
    return two_clocks(img, you, earth, op)


def a_sound(ctx):
    S, at_, place, sr = ctx.synth, ctx.at, ctx.place, ctx.sr
    for k in range(4): place(ctx.sfx, S.tock(), at_('W0:asleep') + .2 + k * .55, -9, sr)
    place(ctx.sfx, S.race(at_('W1:passed') - at_('W0:Eight') + .2, 6, 240, settle=.6), at_('W0:Eight'), -9, sr)
    place(ctx.sfx, S.tock(), at_('L1') - .05, -2, sr); place(ctx.sfx, S.impact(2.6), at_('W1:fifty') - .05, -10, sr)


# ------------------------------------------------------------------ Short B: one step, ten thousand years
_FS = None
def fsv():
    """The long video's footstep scene, re-laid for the vertical frame."""
    global _FS
    if _FS is None:
        sp = importlib.util.spec_from_file_location('footstep_v', os.path.join(ROOT, 'scripts', 'relativity', 'footstep.py'))
        m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
        m.W, m.H = VW, VH; m.VX, m.VY, m.FY = VW * .5, VH * .40, VH * .855; m.stars.cache_clear(); _FS = m   # the print lands below the caption band
    return _FS

STEP_SHIFT = 0.6                                                   # the foot lands at 0.3 s, not 0.9 s: motion from frame 0


def b_step(t, d):
    N = T(); return fsv().frame(N + STEP_SHIFT)


@functools.lru_cache(1)
def _night_v():
    """A real-catalogue night sky over a dark desert horizon (our illustration)."""
    sky = SF.render(0.0, VW, VH, 70, fwd=(30.0, 25.0), gain=2.2, glow_gain=0.45)
    yy = np.linspace(0, 1, VH)[:, None]
    ground = np.clip((yy - .74) / .03, 0, 1); horizon = np.exp(-((yy - .74) / .06) ** 2) * .5
    img = sky.astype(np.float32) * (1 - ground[..., None]) + np.array([40, 70, 120], np.float32) * horizon[..., None] * (1 - ground[..., None])
    img += np.array([14, 16, 20], np.float32) * ground[..., None]
    return np.clip(img, 0, 255).astype(np.uint8)


def b_hit(t, d):
    """15 Oct 1991, Utah: one particle from space hits the air and showers down."""
    N = T(); img = push(_night_v(), N - at('L1'), d + 3)
    th = at('W1:caught'); x0, y0, x1, y1 = VW * .75, -40, VW * .5, VH * .32
    if N >= th - .6:
        u = ramp(N, th - .6, th); ov = np.zeros_like(img); xa, ya = lerp(x0, x1, u), lerp(y0, y1, u)
        cv2.line(ov, (int(x0), int(y0)), (int(xa), int(ya)), (255, 240, 220), 9, cv2.LINE_AA)
        if N > th:
            k = N - th; a = math.exp(-k * .45); L = 80 + 900 * (1 - math.exp(-k * 1.3)); rng = np.random.default_rng(5)
            for j in range(110):
                q = math.radians(90 + rng.normal(0, 13)); ln = L * rng.uniform(.4, 1.0)
                cv2.line(ov, (int(x1), int(y1)), (int(x1 + ln * math.cos(q)), int(y1 + ln * math.sin(q))), (int(255 * a), int(235 * a), int(210 * a)), 2, cv2.LINE_AA)
            cv2.circle(ov, (int(x1), int(y1)), int(18 + 30 * a), (255, 255, 255), -1, cv2.LINE_AA)
        img = glow(cv2.add(img, ov), .9, 22)
    tb = at('W1:cricket')
    if N >= tb - .1:
        u = ramp(N, tb - .1, tb + .4); bx, by = VW * .5, VH * .5
        ov = img.copy(); cv2.circle(ov, (int(bx), int(by)), 120, (40, 40, 190), -1, cv2.LINE_AA)
        cv2.ellipse(ov, (int(bx), int(by)), (120, 32), 70, 0, 360, (235, 235, 245), 4, cv2.LINE_AA)
        img = cv2.addWeighted(ov, u, img, 1 - u, 0)
        put(img, '51 JOULES', VW / 2, by + 150, align='c', op=u, name='bebas', size=110, weight=None, color=AMBER)
        put(img, 'A CRICKET BALL AT 90 KM/H', VW / 2, by + 280, align='c', op=u, size=32, weight=600, track=0.1, color=WHITE)
    put(img, '15 OCTOBER 1991 · UTAH', VW / 2, 300, align='c', op=ramp(N, at('L1') + .2, at('L1') + .7), name='bebas', size=72, weight=None, color=PEACH)
    put(img, 'ONE PARTICLE FROM SPACE', VW / 2, 390, align='c', op=ramp(N, th - .2, th + .3), size=30, weight=600, track=0.18, color=WHITE)
    return img


def b_nines(t, d):
    N = T(); t0 = at('L2'); img = push(vstars(3, .35), N - t0, d)
    s = '0.9999999999999999999999951'; n = int(len(s) * ease(ramp(N, t0 + .3, at('W2:fell') - .2)))
    put(img, 'ITS SPEED', VW / 2, 560, align='c', op=ramp(N, t0, t0 + .4), size=34, weight=600, track=0.25, color=GREY)
    put(img, s[:max(2, n)], VW / 2, 655, align='c', name='bebas', size=82, weight=None, track=0.02, color=WHITE)
    put(img, '× THE SPEED OF LIGHT', VW / 2, 800, align='c', op=ramp(N, at('W2:light') - .1, at('W2:light') + .3), size=38, weight=600, track=0.18, color=AMBER)
    return img


def _beta(N):
    t0, t1, t2 = at('L3'), at('L4'), at('W4:blazing')
    if N < t1: return .995 * ease(ramp(N, t0 + .6, t1))
    return 1 - 10 ** lerp(math.log10(.005), -6, ease(ramp(N, t1, t2)))


@functools.lru_cache(1)
def _flare_v():
    yy, xx = np.ogrid[:VH, :VW]; r = np.hypot(xx - VW / 2, yy - VH / 2)
    return (np.exp(-(r / 40) ** 2) * 1.0 + np.exp(-(r / 220) ** 2) * .35).astype(np.float32)


def b_ride(t, d):
    """Ride the particle: real stars crowd ahead and turn blue; at full speed, one blazing point."""
    N = T(); beta = _beta(N)
    img = SF.render(beta, VW, VH, 80, fwd=(0.0, 0.0), glow_gain=0.35)
    tb = at('W4:blazing')
    k = ease(ramp(N, tb - .4, tb + .8)) * (1 + .06 * math.sin(N * 9))
    if k > 0:
        img = np.clip(img.astype(np.float32) + (_flare_v() * k)[..., None] * np.array([255, 235, 215], np.float32), 0, 255).astype(np.uint8)
    sp = f'SPEED {beta:.6f} × LIGHT' if beta < .9999995 else 'SPEED 0.999999… × LIGHT'
    put(img, sp, VW / 2, 1700, align='c', size=30, weight=600, track=0.1, color=PEACH)
    put(img, 'REAL STARS AS YOU WOULD SEE THEM · OUR RENDER', VW / 2, 1840, align='c', size=20, weight=500, track=0.06, color=GREY)
    return img


def b_second(t, d):
    N = T(); img = SF.render(1 - 1e-6, VW, VH, 80, fwd=(0.0, 0.0), glow_gain=0.35)
    k = 1 + .06 * math.sin(N * 9)
    img = np.clip(img.astype(np.float32) + (_flare_v() * k)[..., None] * np.array([255, 235, 215], np.float32), 0, 255).astype(np.uint8)
    put(img, 'YOU +1 SECOND', VW / 2, 1150, align='c', op=ramp(N, at('W5:second') - .2, at('W5:second') + .2), name='bebas', size=130, weight=None, color=ICE)
    return img


def b_end(t, d):
    """Back on the footstep path (as in frame 0), 10,000 years later on Earth."""
    N = T(); img = fsv().frame(2.4 + (N - at('L6')) * .3)
    tw = at('W6:Twice')
    put(img, '≈ ALL OF WRITTEN HISTORY, TWICE', VW / 2, 600, align='c', op=ramp(N, tw - .1, tw + .4) * (1 - ramp(N, api.TL.total - .7, api.TL.total - .2)),
        name='bebas', size=74, weight=None, color=WHITE)
    return img


def b_clocks(img, t):
    """Frame 0: the step costs 10,000 years. Hidden over the particle's story, then back for the ride."""
    t1, ty = at('L1'), at('W0:years'); r0, rs, tot = at('L3'), at('W5:second'), api.TL.total
    if t < t1:
        op = 1 - ramp(t, t1 - .4, t1 - .05)
        you = 1.0 * ease(ramp(t, .25, ty)); return two_clocks(img, you, max(you, logi(t, .25, ty, 0.0, 1e4 * Y)), op)
    if t < r0 - .2: return img
    op = ramp(t, r0 - .2, r0 + .2) * (1 - ramp(t, tot - .6, tot - .2))
    you = 1.0 * ease(ramp(t, at('L4'), rs)); earth = max(you, logi(t, at('L4'), at('W6:years'), 0.0, 1e4 * Y))
    return two_clocks(img, you, earth, op)


def b_sound(ctx):
    S, at_, place, sr = ctx.synth, ctx.at, ctx.place, ctx.sr
    place(ctx.sfx, S.tock(), .3, -2, sr); place(ctx.sfx, S.impact(2.0), .3, -12, sr)
    place(ctx.sfx, S.race(at_('W0:years') - .35, 3, 160, settle=.8), .35, -9, sr)
    place(ctx.sfx, S.whoosh(1.0, .6), at_('W1:caught') - .55, -14, sr)
    place(ctx.sfx, S.tock(), at_('W5:second'), -1, sr)
    place(ctx.sfx, S.race(at_('W6:years') - at_('L6') + .2, 4, 300, settle=1.0), at_('L6'), -7, sr)


# ------------------------------------------------------------------ Short C: your map would be 11 km off
@functools.lru_cache(1)
def _map_v():
    """A generic street map (no real place), upright, in the phone's dark style (so white captions stay readable)."""
    rng = np.random.default_rng(4); img = np.zeros((VH, VW, 3), np.uint8); img[:] = (40, 36, 33)
    for k in range(24):
        x, y = rng.integers(0, VW), rng.integers(0, VH); cv2.rectangle(img, (int(x), int(y)), (int(x + rng.integers(60, 200)), int(y + rng.integers(60, 160))), (44, 62, 46), -1)
    for k in range(110):
        y = rng.integers(0, VH); cv2.line(img, (0, int(y)), (VW, int(y + rng.integers(-60, 60))), (78, 74, 72), int(rng.integers(3, 8)), cv2.LINE_AA)
    for k in range(60):
        x = rng.integers(0, VW); cv2.line(img, (int(x), 0), (int(x + rng.integers(-60, 60)), VH), (78, 74, 72), int(rng.integers(3, 8)), cv2.LINE_AA)
    pts = [(120 + 90 * math.sin(y / 260), y) for y in range(-20, VH + 40, 20)]
    cv2.polylines(img, [np.int32(pts)], False, (96, 70, 46), 46, cv2.LINE_AA)
    return img


def c_map(t, d):
    """Frame 0: your map's dot already sliding away from where you are; 11 km in one uncorrected day."""
    N = T(); img = push(_map_v(), N, at('L1'), rate=.02); km_px = 62.0; te = at('W0:eleven') + .4
    u = .06 + .94 * min(1.0, N / te) ** .9; x0, y0, ang = VW * .25, VH * .60, -1.05
    km = 11.0 * u; x, y = x0 + math.cos(ang) * km * km_px, y0 + math.sin(ang) * km * km_px
    for j in range(0, int(km * km_px), 18):
        cv2.circle(img, (int(x0 + math.cos(ang) * j), int(y0 + math.sin(ang) * j)), 4, (200, 120, 60), -1, cv2.LINE_AA)
    cv2.circle(img, (int(x0), int(y0)), 14, (60, 160, 60), -1, cv2.LINE_AA)
    put(img, 'WHERE YOU ARE', x0 + 10, y0 + 34, align='c', size=26, weight=600, track=0.08, color=WHITE)
    ov = img.copy(); cv2.circle(ov, (int(x), int(y)), 42, (255, 160, 60), -1, cv2.LINE_AA); img = cv2.addWeighted(ov, .3, img, .7, 0)
    cv2.circle(img, (int(x), int(y)), 17, (255, 120, 30), -1, cv2.LINE_AA); cv2.circle(img, (int(x), int(y)), 17, (255, 255, 255), 3, cv2.LINE_AA)
    ov = img.copy(); cv2.rectangle(ov, (90, 220), (VW - 90, 470), (30, 24, 20), -1); img = cv2.addWeighted(ov, .78, img, .22, 0)
    put(img, 'GPS WITHOUT EINSTEIN · 1 DAY', VW / 2, 250, align='c', size=30, weight=600, track=0.12, color=PEACH)
    put(img, f'YOUR DOT DRIFTS {km:4.1f} KM', VW / 2, 318, align='c', name='bebas', size=88, weight=None, color=WHITE)
    bx = 120; ov = img.copy(); cv2.rectangle(ov, (bx - 30, VH - 170), (bx + 30 + int(5 * km_px), VH - 80), (30, 24, 20), -1); img = cv2.addWeighted(ov, .8, img, .2, 0)
    cv2.line(img, (bx, VH - 145), (bx + int(5 * km_px), VH - 145), (255, 255, 255), 4); put(img, '5 KM', bx + 2.5 * km_px, VH - 132, align='c', size=24, weight=600, color=WHITE)
    return img


PHONE = os.environ.get('LV2_PHONE_SRC', '/Volumes/Gahanarka-SSD/footage/lv2/phone/VID-20261214-WA0008.mp4')   # original, portrait
def c_phone(t, d):
    """Debabrata's own phone with the map open (account picture blurred; cut before the map zooms into a town)."""
    N = T(); tt = .2 + min(1.95, (N - at('L1') + .1) * .75)
    img = vclip(PHONE, tt, 1.0, 1.06, .5, .5, d=d)
    sx, sy = VW / 480, VH / 864                                    # blur the account picture (source x 290-385, y 120-205)
    z = 1.0 + .06 * ease(min(1, (N - at('L1') + .1) / d))
    x0, x1 = int(VW / 2 + (290 * sx - VW / 2) * z) - 10, int(VW / 2 + (385 * sx - VW / 2) * z) + 10
    y0, y1 = int(VH / 2 + (120 * sy - VH / 2) * z) - 10, int(VH / 2 + (205 * sy - VH / 2) * z) + 10
    x0, y0 = max(0, x0), max(0, y0)
    if x1 > x0 and y1 > y0: img[y0:y1, x0:x1] = cv2.GaussianBlur(img[y0:y1, x0:x1], (0, 0), 22)
    return img


def c_gps(t, d):
    """GPS satellites at true scale around Earth; their clocks gain 38 microseconds a day."""
    N = T(); img = vstars(5, .5).copy(); cx, cy, Re = VW / 2, VH * .47, 92
    Ro = Re * 26571 / 6371
    TS.paste_disc(img, TS.disc('earth'), cx, cy, Re)
    cv2.circle(img, (int(cx), int(cy)), int(Re * 6771 / 6371), (200, 220, 255), 2, cv2.LINE_AA)
    for p in range(6):
        inc = math.radians(55); node = p * math.pi / 3
        pts = []
        for a in np.linspace(0, 2 * math.pi, 120):
            x3, y3 = math.cos(a), math.sin(a) * math.cos(inc); xx = x3 * math.cos(node) - y3 * math.sin(node); yy = x3 * math.sin(node) + y3 * math.cos(node)
            pts.append((cx + Ro * xx, cy + Ro * yy * .9))
        cv2.polylines(img, [np.int32(pts)], True, (120, 130, 150), 1, cv2.LINE_AA)
        for s in range(4):
            a = s * math.pi / 2 + p * .4 + N * .25
            x3, y3 = math.cos(a), math.sin(a) * math.cos(inc); xx = x3 * math.cos(node) - y3 * math.sin(node); yy = x3 * math.sin(node) + y3 * math.cos(node)
            cv2.circle(img, (int(cx + Ro * xx), int(cy + Ro * yy * .9)), 7, (240, 240, 250), -1, cv2.LINE_AA)
    tg = at('W1:GPS'); tm = at('W1:thirty'); img = push(img, N - tg, d)
    put(img, 'GPS · 20,200 KM UP', VW / 2, 300, align='c', op=ramp(N, tg, tg + .4), name='bebas', size=76, weight=None, color=PEACH)
    put(img, 'SPACE STATION · 400 KM', cx, cy + Re + 40, align='c', op=ramp(N, tg + .4, tg + .8), size=22, weight=600, track=0.08, color=WHITE)
    put(img, '+38 MICROSECONDS', VW / 2, 1500, align='c', op=ramp(N, tm - .1, tm + .3), name='bebas', size=96, weight=None, color=AMBER)
    put(img, 'PER DAY, FAST', VW / 2, 1615, align='c', op=ramp(N, tm + .1, tm + .5), size=30, weight=600, track=0.16, color=WHITE)
    label(img, 'TRUE SCALE · EARTH: NASA')
    return img


def c_nts2(t, d):
    N = T(); t0 = at('L2')
    img = api.kb(api.still(os.path.join(RENDERS, 'usnavy-nts2-satellite-1977.jpg')), N - t0, d, 1.0, 1.08, (.5, .45), (.5, .5))
    img = darken(img, .7)
    put(img, '1977', VW / 2, 260, align='c', op=ramp(N, t0, t0 + .3), name='bebas', size=150, weight=None, color=AMBER)
    put(img, 'NTS-2: THE FIRST GPS TEST SATELLITE', VW / 2, 440, align='c', op=ramp(N, t0 + .3, t0 + .7), size=30, weight=600, track=0.1, color=WHITE)
    to = at('W2:twenty'); te = at('W2:Einstein')
    put(img, 'CORRECTION OFF · 20 DAYS', VW / 2, 520, align='c', op=ramp(N, to - .1, to + .3), name='bebas', size=64, weight=None, color=PEACH)
    put(img, 'IT DRIFTED EXACTLY AS PREDICTED', VW / 2, 610, align='c', op=ramp(N, te - .3, te + .2), size=30, weight=600, track=0.12, color=WHITE)
    return img


def c_head(t, d):
    """Your head and your feet keep different time (difference exaggerated)."""
    N = T(); t0 = at('L3')
    img = darken(vclip('rooftop-gathering_pexels-32284758.mp4', N - t0 + 1.0, 1.15, 1.25, .42, .56, d=d), .5)
    u = ramp(N, t0 + .2, t0 + .7); sp = 2 * np.pi / 6.0
    LV2._dial(img, VW / 2, 330, 90, sp * N * 1.06 + .5, PEACH, u, 'HEAD', 'TICKS FASTER')
    LV2._dial(img, VW / 2, 820, 90, sp * N, ICE, u, 'FEET', 'TICKS SLOWER')
    put(img, 'DIFFERENCE GREATLY EXAGGERATED', VW / 2, 1080, align='c', op=u * .8, size=22, weight=500, track=0.1, color=GREY)
    return img


def c_core(t, d):
    N = T(); t0 = at('L4'); img = vstars(2, .5).copy(); cx, cy, R = VW / 2, VH * .42, 380
    TS.paste_disc(img, TS.disc('earth'), cx, cy, R)
    u = ease(ramp(N, t0 + .2, t0 + 1.4)); ang = 90 * u
    ov = img.copy()
    for rr, col in ((1.0, (60, 110, 200)), (.9, (40, 80, 170)), (.55, (40, 150, 240)), (.19, (120, 220, 255))):
        cv2.ellipse(ov, (int(cx), int(cy)), (int(R * rr), int(R * rr)), 0, -ang, 0, col, -1, cv2.LINE_AA)
    img = push(cv2.addWeighted(ov, 1, img, 0, 0), N - t0, d)
    z = 1 + min(.012 * max(d, 3), .05) * min(1, max(0, (N - t0) / max(d, 3)))         # labels ride the same push-in
    P = lambda x, y: (VW / 2 + (x - VW / 2) * z, VH / 2 + (y - VH / 2) * z)
    for lab, rr, yo in (('CRUST & MANTLE', .95, -150), ('OUTER CORE', .45, -95), ('INNER CORE', .19, -40)):
        put(img, lab, *P(cx + R * rr * .5 + 14, cy + yo), op=ramp(N, t0 + 1.2, t0 + 1.7), size=20, weight=600, track=0.1, color=WHITE)
    ty = at('W4:younger')
    put(img, "CORE: 2.5 YEARS YOUNGER", VW / 2, 250, align='c', op=ramp(N, ty - .3, ty + .2), name='bebas', size=88, weight=None, color=AMBER)
    put(img, 'THAN THE GROUND UNDER YOUR FEET', VW / 2, 355, align='c', op=ramp(N, ty, ty + .4), size=28, weight=600, track=0.12, color=WHITE)
    label(img, 'EARTH: NASA · CUTAWAY: ILLUSTRATION')
    return img
