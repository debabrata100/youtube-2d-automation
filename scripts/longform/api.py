"""The toolkit's drawing API: media (stills, clips, pre-rendered flights), text sprites, labels and credits, timing.

Shot plug-ins for a video import everything from here (`from longform.api import *`) and draw with the same helpers
the built-in shot types use. All drawing is BGR uint8 OpenCV on a W x H canvas.

State (set by film.Film when a spec is loaded): canvas size, asset folders, the timeline, cached layers (LAY) and
flight durations (FD). Plug-in modules see W/H as the values at import time; library functions read the live ones.
"""
import os, sys, functools, numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, os.path.join(ROOT, 'scripts', 'realsky'))
from overlays import ramp, ease, lerp          # noqa: E402,F401  (shared easing helpers)
from longform import kinetic as K              # noqa: E402

W, H, FPS = 1920, 1080, 30
ASSETS = []          # folders searched in order for relative media names
FLIGHTS = None       # folder of pre-rendered flight videos (<name>.mp4)
TL = None            # timeline.Timeline
LAY = {}             # named picture layers a video's plug-ins prepare once (e.g. skies, silhouettes)
FD = {}              # flight name -> rendered duration (seconds)
NOW = 0.0            # time of the frame being drawn (seconds)
TEXT_LOG = None      # when a list, burned-in captions note where their letters land (QA)
AMBER = (92, 196, 255)   # BGR


def configure(w=None, h=None, fps=None, assets=None, flights=None, timeline=None):
    g = globals()
    if w: g['W'] = w
    if h: g['H'] = h
    if fps: g['FPS'] = fps
    if assets is not None: ASSETS[:] = list(assets)
    if flights is not None: g['FLIGHTS'] = flights
    if timeline is not None: g['TL'] = timeline
    sprite.cache_clear(); scrim.cache_clear()


def asset(name):
    """Absolute path of a media file: absolute names as given, otherwise the first asset folder that has it."""
    if os.path.isabs(name): return name
    for r in ASSETS:
        p = os.path.join(r, name)
        if os.path.exists(p): return p
    return os.path.join(ASSETS[0], name) if ASSETS else name


# ------------------------------------------------------------------ timing shortcuts
def ls(i): return TL.ls(i)
def le(i): return TL.le(i)
def word_t(i, w): return TL.word(i, w)
def at(a): return TL.at(a)


# ------------------------------------------------------------------ media
@functools.lru_cache(16)
def still(name, maxdim=5200):
    p = asset(name)
    im = cv2.imread(p, cv2.IMREAD_COLOR)
    if im is None: raise FileNotFoundError(p)
    s = maxdim / max(im.shape[:2])
    if s < 1: im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    return im


def kb(im, u, d, z0, z1, c0=(.5, .5), c1=(.5, .5), fit='cover'):
    """Ken Burns on a still: zoom z (1 = cover the frame) eased across the shot, centre in image fractions."""
    v = ease(min(1, max(0, u / d))) if d > 0 else 1
    z = z0 * (z1 / z0) ** v; cx = lerp(c0[0], c1[0], v) * im.shape[1]; cy = lerp(c0[1], c1[1], v) * im.shape[0]
    base = max(W / im.shape[1], H / im.shape[0]) if fit == 'cover' else min(W / im.shape[1], H / im.shape[0])
    k = z * base
    M = np.float32([[k, 0, W / 2 - k * cx], [0, k, H / 2 - k * cy]])
    return cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)


_caps = {}
def clip(name, t, start=0.0, speed=1.0, zoom=1.0, cx=.5, cy=.5, zoom1=None):
    """Frame of a clip at t seconds into the shot; fills the canvas (cropping as needed), optional slow zoom."""
    if name not in _caps: _caps[name] = [cv2.VideoCapture(asset(name)), -1, None]
    cap = _caps[name]; fps = cap[0].get(cv2.CAP_PROP_FPS) or 30; n = int(cap[0].get(cv2.CAP_PROP_FRAME_COUNT) or 1)
    fi = min(n - 1, max(0, int((start + t * speed) * fps)))
    if fi != cap[1] + 1: cap[0].set(cv2.CAP_PROP_POS_FRAMES, fi)
    if fi != cap[1]:
        ok, fr = cap[0].read()
        if ok: cap[2] = fr
        cap[1] = fi
    fr = cap[2]
    if fr is None: return np.zeros((H, W, 3), np.uint8)
    return kb(fr, 0, 0, zoom, zoom, (cx, cy), (cx, cy)) if zoom1 is None else fr_zoom(fr, t, zoom, zoom1, cx, cy)


def fr_zoom(fr, t, z0, z1, cx, cy, d=4.0): return kb(fr, t, d, z0, z1, (cx, cy), (cx, cy))
def darken(img, k): return (img.astype(np.float32) * k).astype(np.uint8)
def blend(a, b, u): return a if u <= 0 else (b if u >= 1 else cv2.addWeighted(a, 1 - u, b, u, 0))


_fl = {}
def flight(name, t):
    """Frame of a pre-rendered flight (streamed, not held in memory); t past the end holds the last frame."""
    if name not in _fl:
        cap = cv2.VideoCapture(f'{FLIGHTS}/{name}.mp4'); _fl[name] = [cap, -1, None, int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 1)]
    st = _fl[name]; fi = min(st[3] - 1, max(0, int(t * FPS)))
    if fi != st[1]:
        if fi != st[1] + 1: st[0].set(cv2.CAP_PROP_POS_FRAMES, fi)
        ok, f = st[0].read()
        if ok: st[2] = f
        st[1] = fi
    f = st[2]
    if f is None: return np.zeros((H, W, 3), np.uint8)
    return f if f.shape[1] == W else cv2.resize(f, (W, H), interpolation=cv2.INTER_LINEAR)


# ------------------------------------------------------------------ text sprites
@functools.lru_cache(512)
def sprite(text, name='oswald', size=40, weight=500, track=0.1, color=(255, 255, 255), accent=None):
    """Settled text rendered once as RGBA with its dark halo baked in (readable on any background); cropped."""
    cols = K.colorize(text, (accent,) if accent else ()) if accent else [color] * len(text)
    lay, _, _ = K.text_layer(text, name, size, 99, weight=weight, track=track, colors=cols, canvas=(W * 2, H), y=H // 2)
    a = lay[..., 3] / 255
    halo = cv2.GaussianBlur(cv2.dilate(a, np.ones((7, 7), np.uint8)), (0, 0), 5) * 0.75
    alpha = np.maximum(a, halo); rgb = lay[..., :3] * (a / np.maximum(alpha, 1e-6))[..., None]
    ys, xs = np.where(alpha > 0.01)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    out = np.dstack([rgb[y0:y1, x0:x1][..., ::-1], alpha[y0:y1, x0:x1]]).astype(np.float32)
    return out, x0 - W, y0 - H // 2


@functools.lru_cache(512)
def scrim(text, **kw):
    """A wide soft dark backing for a text sprite (padded by SP px), used when the background is bright."""
    s, _, _ = sprite(text, **kw); a = np.pad(s[..., 3], SP)
    small = cv2.resize(a, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA)
    halo = cv2.GaussianBlur(cv2.dilate(small, np.ones((5, 5), np.uint8)), (0, 0), 3)
    halo = cv2.resize(halo, (a.shape[1], a.shape[0]), interpolation=cv2.INTER_LINEAR)
    return np.clip(halo / max(halo.max(), 1e-6) * 1.4, 0, 1).astype(np.float32)


SP = 28                # scrim padding (px)
TEXT_ADAPTIVE = True   # darken behind text in proportion to how bright the background is (films may turn it off)
DEFER = None   # when a list, put() calls are recorded (e.g. to replay upright after a 2.5D tilt)
def put(img, text, x, y, align='l', op=1.0, **kw):
    """Paste a cached text sprite; (x, y) = left/centre/right of the text, at the font's top line.
    With TEXT_ADAPTIVE, a soft dark backing is added first, stronger the brighter the background (0 on a dark sky)."""
    if DEFER is not None: DEFER.append(('put', text, x, y, align, op, kw)); return img
    if op <= 0.01: return img
    s, dx, dy = sprite(text, **kw); h, w = s.shape[:2]
    X = int(x if align == 'l' else (x - w / 2 if align == 'c' else x - w)); Y = int(y + dy)
    a0, b0 = max(0, Y), max(0, X); a1, b1 = min(H, Y + h), min(W, X + w)
    if a1 <= a0 or b1 <= b0: return img
    if TEXT_ADAPTIVE:
        c0, d0, c1, d1 = max(0, Y - SP), max(0, X - SP), min(H, Y + h + SP), min(W, X + w + SP)
        under = cv2.cvtColor(img[a0:a1, b0:b1], cv2.COLOR_BGR2GRAY)
        bright = float(np.percentile(under, 85)); k = min(1.0, max(0.0, (bright - 40) / 100))
        if k > 0.01:
            sc = scrim(text, **kw)[c0 - (Y - SP):c1 - (Y - SP), d0 - (X - SP):d1 - (X - SP)]
            roi = img[c0:c1, d0:d1].astype(np.float32); img[c0:c1, d0:d1] = (roi * (1 - min(.95, (.55 + .45 * k) * min(1.0, k * 1.6)) * op * sc)[..., None]).astype(np.uint8)
    ss = s[a0 - Y:a1 - Y, b0 - X:b1 - X]; al = ss[..., 3:4] * op
    roi = img[a0:a1, b0:b1].astype(np.float32); img[a0:a1, b0:b1] = (roi * (1 - al) + ss[..., :3] * al).astype(np.uint8)
    return img


def set_defer(v):
    global DEFER; old = DEFER; DEFER = v; return old


def label(img, s, op=1.0, right=True):
    """What the viewer is looking at (REAL PHOTO, ILLUSTRATION, ...), bottom corner."""
    if not s: return img
    return put(img, s, W - 48 if right else 48, H - 58, align='r' if right else 'l', op=op * .85, size=22, weight=400, track=0.08, color=(222, 222, 230))


def credit(img, s, op=.8):
    """Source credit, bottom left."""
    if not s: return img
    return put(img, s, 48, H - 58, op=op, size=20, weight=400, track=0.04, color=(205, 205, 212))
