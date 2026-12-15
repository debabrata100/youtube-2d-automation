"""Channel trailer v2 "This Is Gahanarka: Space, Made Real" (16:9): shots built from our published videos (long video 1,
video 34, Short 33's hand) and NASA photos. Vertical material is shown as a phone-shaped panel over a blurred copy.
Shot functions read the trailer's clock through api.at() where a move is timed to a word."""
import os, sys, importlib.util, functools, numpy as np, cv2
from longform import api
from longform.api import W, H, put, ramp, ease, lerp, still, kb, clip, at

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
GOLD = (255, 214, 150)
LV1, V34, V34R = 'lv1-0-38.mp4', 'v34-0-24.mp4', 'v34-418-434.mp4'
M31 = 'Hubble_M31Mosaic_2025_10552x2468_STScI-01JGY92V0Z2HJTVH605N4WH9XQ.jpg'


def setup(film): pass


# ------------------------------------------------------------------ helpers
def dim(img, k): return cv2.convertScaleAbs(img, alpha=k)


def soft(img, k=10, dark=.38):
    """A blurred, darkened copy (blur at 1/8 size: cheap and smooth)."""
    s = cv2.resize(img, (img.shape[1] // 8, img.shape[0] // 8), interpolation=cv2.INTER_AREA)
    s = cv2.GaussianBlur(s, (0, 0), k / 2)
    return dim(cv2.resize(s, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR), dark)


def panel(v, x=None, w=608, h=1080, y=0, base=None, op=1.0):
    """Paste a vertical 9:16 frame as a panel (w x h) centred at x; base defaults to a blurred fill of the same frame."""
    if base is None:
        k = W / v.shape[1]; big = cv2.resize(v, (W, int(v.shape[0] * k)), interpolation=cv2.INTER_LINEAR)
        o = (big.shape[0] - H) // 2; base = soft(big[o:o + H])
    img = base.copy(); fg = cv2.resize(v, (w, h), interpolation=cv2.INTER_AREA)
    x0 = int((W - w) / 2 if x is None else x - w / 2); y0 = int(y)
    roi = img[y0:y0 + h, x0:x0 + w]
    img[y0:y0 + h, x0:x0 + w] = cv2.addWeighted(fg, op, roi, 1 - op, 0)
    cv2.rectangle(img, (x0 - 1, y0 - 1), (x0 + w, y0 + h - 1), (70, 70, 80), 2, cv2.LINE_AA)
    return img


def vcrop(fr, cx=.5, w=608, h=1080):
    """A vertical slice (w:h) out of a 16:9 frame, centred at cx."""
    k = h / fr.shape[0]; big = cv2.resize(fr, (int(fr.shape[1] * k), h), interpolation=cv2.INTER_LINEAR)
    x0 = int(np.clip(cx * big.shape[1] - w / 2, 0, big.shape[1] - w)); return big[:, x0:x0 + w].copy()


# ------------------------------------------------------------------ 1. hook: Earth at the galactic centre
def lv1_sky(t, d):
    """Long video 1's opening: the rooftop sky at the galactic centre while the clock runs through the night."""
    return clip(LV1, t, start=0.0, zoom=1.0, zoom1=1.06, cx=.5, cy=.45)


# ------------------------------------------------------------------ 2. brand
def brand(t, d):
    """GAHANARKA over the same sky (dimmed, slowed), tagline after it."""
    bg = soft(clip(LV1, t, start=18.2, speed=.1, zoom=1.08), k=3, dark=.4)          # 18.2 s: the same sky, no clock label
    put(bg, 'GAHANARKA', W / 2, 400, align='c', op=ease(ramp(t, 0, .35)), name='oswald', size=150, weight=600, track=.32,
        color=(160, 205, 245))
    put(bg, 'SPACE, MADE REAL', W / 2, 600, align='c', op=ease(ramp(t, .55, .9)), name='oswald', size=52, weight=500,
        track=.36)
    return bg


# ------------------------------------------------------------------ 3. what-ifs, answered with real data
def whatif(t, d):
    """Three quick cuts from our videos: the black hole, Earth's path across the galaxy map, the six trips of video 34."""
    k = min(2, int(t / (d / 3))); u = t - k * d / 3
    if k == 0: img = clip(LV1, u, start=10.2, zoom=1.0, zoom1=1.08)
    elif k == 1: img = clip(LV1, u, start=24.6, zoom=1.0, zoom1=1.06)
    else: img = clip(V34, u, start=21.0, zoom=1.0, zoom1=1.05)
    ta = at('W1:answered') - at('W1:big-0.08')
    put(img, 'WHAT IF…?', W / 2, 800, align='c', op=ease(ramp(t, 0, .25)) * (1 - ramp(t, ta - .25, ta - .05)),
        name='bebas', size=150, weight=None)
    put(img, 'ANSWERED WITH REAL DATA', W / 2, 820, align='c', op=ease(ramp(t, ta, ta + .25)), name='bebas', size=120,
        weight=None, color=GOLD)
    return img


# ------------------------------------------------------------------ 4. one second = 10,000 years
def clocks(t, d):
    """Video 34's opening ride: its YOU / EARTH clocks reach 10,000 years on "years", then hold (that shot ends at 4.9 s)."""
    hit = at('W2:years') - at('L2-0.05')                     # 34's clocks reach 10,000 years at 3.8 s
    return clip(V34, min(t + 3.8 - hit, 4.85), start=0.0)


# ------------------------------------------------------------------ 5. Andromeda (Hubble 2025 mosaic)
@functools.lru_cache(maxsize=1)
def m31_soft():
    """The Hubble mosaic with its ragged, tile-shaped black edges turned into a soft fade to dark space (no pixels
    invented: the photo is only darkened near the edge)."""
    im = still(M31, maxdim=5200); s = 8
    small = cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (im.shape[1] // s, im.shape[0] // s), interpolation=cv2.INTER_AREA)
    valid = cv2.erode((small > 6).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(np.float32)
    a = cv2.GaussianBlur(valid, (0, 0), 7); a = np.clip((a - .5) * 2.4, 0, 1) ** 1.5
    a = cv2.resize(a, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_LINEAR)[..., None]
    return (im * a).astype(np.uint8)


def andromeda(t, d):
    im = m31_soft()
    img = kb(im, t, d, 1.22, 1.32, (.46, .5), (.5, .5))
    return (img * _vignette()).astype(np.uint8)                                   # the mosaic's ragged edges fade into space


@functools.lru_cache(maxsize=1)
def _vignette():
    y = np.abs(np.linspace(-1, 1, H))[:, None]; x = np.abs(np.linspace(-1, 1, W))[None, :]
    v = np.clip(1 - np.maximum((y - .55) / .45, 0) ** 1.4, 0, 1) * np.clip(1 - np.maximum((x - .7) / .3, 0) ** 1.6, 0, 1)
    return v[..., None].astype(np.float32)


# ------------------------------------------------------------------ 6. the Moon drifting away
@functools.lru_cache(maxsize=4)
def _moon(dm):
    sys.path.insert(0, os.path.join(ROOT, 'scripts', 'realsky')); import sky as RS
    return RS.moon_sprite(dm, 1.0, 0.0, 0.0)


def paste(img, spr, x, y):
    h, w = spr.shape[:2]; X, Y = int(round(x - w / 2)), int(round(y - h / 2))
    a0, b0, a1, b1 = max(0, Y), max(0, X), min(img.shape[0], Y + h), min(img.shape[1], X + w)
    s = spr[a0 - Y:a1 - Y, b0 - X:b1 - X].astype(np.float32); al = s[..., 3:4] / 255
    img[a0:a1, b0:b1] = (img[a0:a1, b0:b1] * (1 - al) + s[..., :3] * al).astype(np.uint8); return img


def moon_drift(t, d):
    """The NASA Moon photo, slowly shrinking and sliding away: it moves 3.8 cm farther every year."""
    img = np.zeros((H, W, 3), np.uint8); img[:] = (14, 8, 4)
    u = ease(min(1, t / max(d, .1))); dm = int(lerp(640, 560, u))
    return paste(img, _moon(dm - dm % 2), lerp(W * .5, W * .56, u), lerp(H * .42, H * .40, u))


# ------------------------------------------------------------------ 7. Debabrata's hand covers the Moon (Short 33)
@functools.lru_cache(maxsize=1)
def _s32():
    spec = importlib.util.spec_from_file_location('s32_plugins', os.path.join(ROOT, 'episodes', 's32-closest-moon', 'plugins.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def hand(t, d):
    """Short 33's close-up, re-rendered without its captions: the little finger rises and the nail covers the Moon on
    "covers", then holds. Shown as a vertical panel."""
    P = _s32(); tc = at('W4:covers') - at('W4:But-0.08')
    lift = .72 + .28 * ease(min(1.0, t / max(.3, tc)))
    idx = P.HC['first'] + P.pingpong(int(round(t * 30)) + 20, P.HC['last'] - P.HC['first'] + 1)
    v = P.hand_scene(lift, 1.0 + t * .3, idx)
    return panel(v)


# ------------------------------------------------------------------ 8. real photos, real star data, where no camera can go
@functools.lru_cache(maxsize=1)
def _m31_slice():
    im = m31_soft(); h = im.shape[0]; im = im[int(h * .2):int(h * .8)]                # inside the mosaic's ragged edge
    return vcrop(im, cx=.5, w=560, h=996)


def triptych(t, d):
    """Three panels arrive one per phrase: a real photo (Hubble's Andromeda), real star data (long video 1's sky),
    a view no camera can take (video 34's ride: real stars as seen from the particle)."""
    bg = soft(clip(LV1, t, start=1.0, speed=.3), dark=.3)
    keys = [0.0, at('W5:real star') - at('L5-0.05'), at('W5:true') - at('L5-0.05')]
    frames = [_m31_slice(),
              dim(vcrop(clip(LV1, t, start=18.4, speed=.2), cx=.45, w=560, h=996), .85),
              vcrop(clip(V34R, t, start=7.5, speed=.4), cx=.5, w=560, h=996)]
    labels = ['REAL PHOTOS', 'REAL STAR DATA', 'WHERE NO CAMERA CAN GO']
    xs = [W / 2 - 600, W / 2, W / 2 + 600]
    for k in range(3):
        u = ease(ramp(t, keys[k] - .05, keys[k] + .3))
        if u <= 0: continue
        y0 = int(42 + (1 - u) * 40); x0 = int(xs[k] - 280)                    # 42 + 40 + 996 stays inside 1080
        roi = bg[y0:y0 + 996, x0:x0 + 560]; bg[y0:y0 + 996, x0:x0 + 560] = cv2.addWeighted(frames[k], u, roi, 1 - u, 0)
        cv2.rectangle(bg, (x0 - 1, y0 - 1), (x0 + 560, y0 + 995), (70, 70, 80), 2, cv2.LINE_AA)
        put(bg, labels[k], xs[k], y0 + 880, align='c', op=u, name='bebas', size=46 if k == 2 else 60, weight=None,
            color=GOLD if k == 2 else (255, 255, 255))
    return bg


# ------------------------------------------------------------------ 9. end card (designed for Studio's end-screen elements)
BOX = (230, 346, 998, 778)            # one video element (16:9, 0.40 of the width), left
SUB = (1382, 562, 148)                # Subscribe element (fixed ~0.154 of the width), right
# Everything stays above the bottom ~15% (player controls); the two elements are well apart (Studio refuses close ones).


def endcard(t, d):
    bg = dim(clip(LV1, t, start=18.2, speed=.1, zoom=1.06), .42)                   # 18.2 s: no clock label
    put(bg, 'GAHANARKA', W / 2, 92, align='c', op=ease(ramp(t, 0, .4)), name='oswald', size=96, weight=600, track=.32,
        color=(160, 205, 245))
    put(bg, 'SPACE, MADE REAL', W / 2, 218, align='c', op=ease(ramp(t, .2, .6)), name='oswald', size=38, weight=500, track=.36)
    ts = at('W6:Subscribe') - at('L6-0.05'); u = ease(ramp(t, ts - .2, ts + .3))
    if u > 0:
        x0, y0, x1, y1 = BOX; ov = bg.copy()
        cv2.rectangle(ov, (x0, y0), (x1, y1), (12, 8, 6), -1); bg = cv2.addWeighted(ov, .55 * u, bg, 1 - .55 * u, 0)
        ov = bg.copy(); cv2.rectangle(ov, (x0, y0), (x1, y1), (150, 150, 160), 3, cv2.LINE_AA)
        cx, cy, r = SUB; cv2.circle(ov, (cx, cy), r + 6, (150, 150, 160), 3, cv2.LINE_AA)
        bg = cv2.addWeighted(ov, u, bg, 1 - u, 0)
        put(bg, 'WATCH NEXT', (x0 + x1) / 2, y1 + 28, align='c', op=u, name='bebas', size=72, weight=None)
        put(bg, 'SUBSCRIBE', cx, y1 + 28, align='c', op=u, name='bebas', size=72, weight=None, color=GOLD)
    return bg
