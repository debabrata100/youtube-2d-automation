"""Kinetic typography for the long-video toolkit: bold condensed display type (Bebas Neue, Oswald; both SIL OFL, assets/fonts)
with per-letter reveals, glow and tracking. Pure functions that draw onto a BGR uint8 frame (OpenCV), so any shot
script can call them per frame.

  text_layer(text, font, size, t, ...)      -> (rgba sprite, x0, y0) for one animated line
  draw_line(frame, text, ..., t)            -> composite one animated line with glow
  step_card(frame, n, title, sub, t)        -> "STEP 1" card: rule line wipes, number counts, title letters rise
  title_card(frame, l1, l2, t)              -> two-line title with a light sweep
  question(frame, text, t, x, y)            -> kinetic question (letters drop in, accent word in colour)
"""
import pathlib, functools, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

FONTS = pathlib.Path(__file__).resolve().parents[2] / 'assets/fonts'
WHITE = (255, 255, 255); ACCENT = (255, 196, 92)      # warm amber (RGB) for keywords
GLOW = (255, 214, 150)

@functools.lru_cache(64)
def font(name, size, weight=None):
    f = ImageFont.truetype(str(FONTS / {'bebas': 'BebasNeue-Regular.ttf', 'oswald': 'Oswald[wght].ttf'}[name]), size)
    if weight and name == 'oswald': f.set_variation_by_axes([weight])
    return f

def ease_out(x): x = np.clip(x, 0, 1); return 1 - (1 - x) ** 3
def ease_io(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)

@functools.lru_cache(512)
def glyph(ch, name, size, weight, rgb):
    f = font(name, size, weight); l, t, r, b = f.getbbox(ch)
    pad = size // 3; w = max(1, r - l) + 2 * pad; h = size + 2 * pad
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); ImageDraw.Draw(im).text((pad - l, pad), ch, font=f, fill=rgb + (255,))
    return np.array(im), pad, f.getlength(ch)

def text_layer(text, name, size, t, weight=None, track=0.04, stagger=0.035, dur=0.45, rise=0.45, colors=None, blur_in=True,
               canvas=(1920, 1080), x=None, y=0, align='center', drop=False):
    """Animated line as an RGBA canvas. t = seconds since the line started. colors: per-character RGB list."""
    W, H = canvas; out = np.zeros((H, W, 4), np.float32)
    trk = track * size; widths = [font(name, size, weight).getlength(c) + trk for c in text]
    total = sum(widths) - trk
    x0 = (W - total) / 2 if x is None and align == 'center' else (x if align == 'left' else (x - total if x is not None else 0))
    cx = x0
    for i, ch in enumerate(text):
        if ch == ' ': cx += widths[i]; continue
        rgb = tuple(colors[i]) if colors else WHITE
        g, pad, adv = glyph(ch, name, size, weight, rgb)
        e = ease_out((t - i * stagger) / dur)
        if e <= 0: cx += widths[i]; continue
        spr = g.astype(np.float32)
        if blur_in and e < 1:
            k = int((1 - e) * 10) * 2 + 1; spr = cv2.GaussianBlur(spr, (k, k), 0)
        sc = 1 + (1 - e) * (0.25 if drop else 0.12)
        if sc != 1: spr = cv2.resize(spr, None, fx=sc, fy=sc, interpolation=cv2.INTER_LINEAR)
        dy = (-1 if drop else 1) * (1 - e) * rise * size
        px = int(round(cx - pad - (spr.shape[1] - g.shape[1]) / 2)); py = int(round(y - pad + dy - (spr.shape[0] - g.shape[0]) / 2))
        spr[..., 3] *= e
        a0, b0 = max(0, py), max(0, px); a1, b1 = min(H, py + spr.shape[0]), min(W, px + spr.shape[1])
        if a1 > a0 and b1 > b0:
            s = spr[a0 - py:a1 - py, b0 - px:b1 - px]; d = out[a0:a1, b0:b1]
            al = s[..., 3:4] / 255; d[..., :3] = d[..., :3] * (1 - al) + s[..., :3] * al; d[..., 3:4] = np.maximum(d[..., 3:4], s[..., 3:4])
        cx += widths[i]
    return out, x0, total

def composite(frame, layer, glow=0.55, glow_sigma=16, shadow=0.5, opacity=1.0):
    """Add a text layer so it reads on ANY background, including dense white star fields:
    1. adaptive scrim: a wide, soft dark halo behind the words, stronger the brighter the background there;
    2. a tight dark edge shadow (2-4 px) that separates each letter from single bright stars;
    3. glow only on dark backgrounds (a glow on a bright field lowers contrast).  frame: BGR uint8."""
    f = frame.astype(np.float32); a = (layer[..., 3] / 255 * opacity).astype(np.float32)
    if a.max() < 1e-3: return frame
    H, W = a.shape; s = 0.25
    a_s = cv2.resize(a, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    halo = cv2.GaussianBlur(cv2.dilate(a_s, np.ones((9, 9), np.uint8)), (0, 0), 9)       # ~40 px soft region at full size
    halo = np.clip(halo / max(halo.max(), 1e-6), 0, 1)
    lum = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)
    lum_s = cv2.resize(lum, (a_s.shape[1], a_s.shape[0]), interpolation=cv2.INTER_AREA)
    region = halo > 0.3
    bright = float(np.percentile(lum_s[region], 80)) if region.any() else 0.0              # how bright the stars behind are
    k = np.clip((bright - 50) / 110, 0.0, 1.0)                                               # 0 on dark sky .. 1 on white field
    if shadow:
        scrim = cv2.resize(halo, (W, H), interpolation=cv2.INTER_LINEAR)
        f *= (1 - (0.35 + 0.50 * k) * scrim * opacity)[..., None]
        edge = cv2.GaussianBlur(cv2.dilate(a, np.ones((9, 9), np.uint8)), (0, 0), 4)
        f *= (1 - (0.6 + 0.3 * k) * np.clip(edge * 1.6, 0, 1) * opacity)[..., None]
    rgb = layer[..., :3][..., ::-1]
    g_amt = glow * (1 - k) ** 2
    if g_amt > 0.02:
        small = cv2.resize(rgb * a[..., None], None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        g = cv2.resize(cv2.GaussianBlur(small, (0, 0), glow_sigma / 4), (W, H))
        f += g * g_amt * np.array(GLOW[::-1], np.float32) / 255
    f = f * (1 - a[..., None]) + rgb * a[..., None]
    return np.clip(f, 0, 255).astype(np.uint8)

def contrast_report(frame_before, frame_after, layer):
    """WCAG-style contrast of the text against what is right around it (the 95th-percentile brightest pixel in a
    12 px ring around the letters). >= 4.5 is the readability target."""
    a = layer[..., 3] > 128
    ring = cv2.dilate(a.astype(np.uint8), np.ones((25, 25), np.uint8)).astype(bool) & ~cv2.dilate(a.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    def L(v): v = v / 255; v = np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4); return v
    rel = lambda img: (0.0722 * L(img[..., 0].astype(np.float32)) + 0.7152 * L(img[..., 1].astype(np.float32)) + 0.2126 * L(img[..., 2].astype(np.float32)))
    out = {}
    for name, img in (('before', frame_before), ('after', frame_after)):
        bg = np.percentile(rel(img)[ring], 95); txt = np.percentile(rel(frame_after)[a], 50)
        out[name] = round((max(txt, bg) + .05) / (min(txt, bg) + .05), 1)
    return out

def colorize(text, accent_words=(), accent=ACCENT):
    cols = [WHITE] * len(text)
    for w in accent_words:
        k = text.find(w)
        if k >= 0: cols[k:k + len(w)] = [accent] * len(w)
    return cols

def draw_line(frame, text, t, name='bebas', size=120, y=480, accent=(), opacity=1.0, glow=0.55, **kw):
    layer, _, _ = text_layer(text, name, size, t, colors=colorize(text, accent), canvas=(frame.shape[1], frame.shape[0]), y=y, **kw)
    return composite(frame, layer, opacity=opacity, glow=glow)

def step_card(frame, n, title, sub, t, out_t=None, word='STEP'):
    """STEP n card, centred: thin amber rule wipes out from the centre, 'STEP n' tracks open, title letters rise,
    subtitle (distance) fades up. out_t: seconds since exit began (letters fall away)."""
    H, W = frame.shape[:2]; f = frame.copy()
    fade = 1 - ease_io(out_t / 0.35) if out_t is not None else 1
    if fade <= 0: return f
    # darken behind the card for contrast
    f = (f.astype(np.float32) * (1 - 0.35 * ease_io(t / 0.3) * fade)).astype(np.uint8)
    rw = int(ease_out(t / 0.5) * 360 * fade)
    if rw > 2:
        ov = f.copy(); cv2.line(ov, (W // 2 - rw, 430), (W // 2 + rw, 430), ACCENT[::-1], 3, cv2.LINE_AA); f = cv2.addWeighted(ov, fade, f, 1 - fade, 0)
    lab, _, _ = text_layer(f'{word} {n}', 'oswald', 54, t - 0.05, weight=500, track=0.45 - 0.2 * ease_out(t / 0.8), stagger=0.03, colors=[ACCENT] * 10, canvas=(W, H), y=350)
    f = composite(f, lab, glow=0.35, opacity=fade)
    ttl, _, _ = text_layer(title, 'bebas', 150, t - 0.25, track=0.03, stagger=0.03, canvas=(W, H), y=450)
    f = composite(f, ttl, glow=0.6, opacity=fade)
    sb, _, _ = text_layer(sub, 'oswald', 50, t - 0.75, weight=450, track=0.12, stagger=0.012, dur=0.6, rise=0.2, canvas=(W, H), y=625)
    return composite(f, sb, glow=0.2, opacity=fade * 0.92)

def title_card(frame, l1, l2, t, accent=('CENTRE',)):
    """Two-line title; line 2 bigger, a light sweep passes across the letters once settled."""
    H, W = frame.shape[:2]
    a, _, _ = text_layer(l1, 'bebas', 110, t, track=0.06, stagger=0.03, canvas=(W, H), y=360)
    b, x0, tot = text_layer(l2, 'bebas', 190, t - 0.35, track=0.03, stagger=0.035, canvas=(W, H), y=470, colors=colorize(l2, accent))
    if t > 1.3:   # light sweep: a bright diagonal band moving left to right over line 2
        s = (t - 1.3) / 0.9
        if s < 1:
            xs = np.arange(W)[None, :] - (x0 - 200 + s * (tot + 400)); ys = np.arange(H)[:, None] * 0.35
            band = np.exp(-((xs + ys - 470 * .35) / 70) ** 2)[..., None]
            b[..., :3] = np.clip(b[..., :3] + band * 140 * (b[..., 3:4] > 0), 0, 255)
    f = composite(frame, a, glow=0.4); return composite(f, b, glow=0.75, glow_sigma=22)

def question(frame, text, t, y=880, accent=()):
    H, W = frame.shape[:2]
    lay, _, _ = text_layer(text, 'bebas', 104, t, track=0.035, stagger=0.028, dur=0.35, drop=True, colors=colorize(text, accent), canvas=(W, H), y=y)
    return composite(frame, lay, glow=0.5)
