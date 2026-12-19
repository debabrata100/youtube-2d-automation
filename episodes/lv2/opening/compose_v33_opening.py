#!/usr/bin/env python3
"""Video 34 v3.3 opening: new picture for 0-17.333 s (520 frames).
Audio is NOT touched; the full video keeps the v3.2 audio stream.
Usage: compose.py SRC_DIR OUT.mp4 [--frames 0,100,...  -> writes stills instead]
"""
import sys, math, subprocess, random
import numpy as np, cv2, cairocffi as cairo

SRC = sys.argv[1]
OUT = sys.argv[2]
STILLS = None
if len(sys.argv) > 3 and sys.argv[3] == '--frames':
    STILLS = [int(x) for x in sys.argv[4].split(',')]

W, H, FPS, N = 1920, 1080, 30, 520
ORANGE = (1.0, 0.66, 0.22)
FONT = 'Oswald'

# ---------------- helpers ----------------
class Clip:
    def __init__(self, path):
        cap = cv2.VideoCapture(path)
        self.frames = []
        while True:
            ok, fr = cap.read()
            if not ok: break
            self.frames.append(fr)
    def get(self, i):
        return self.frames[max(0, min(len(self.frames) - 1, i))]

def ease(x):
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)

def ease_out(x):
    x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3

def zoom(img, cx, cy, z):
    M = np.float32([[z, 0, W / 2 - z * cx], [0, z, H / 2 - z * cy]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)

def with_cairo(img, draw):
    bgra = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
    surf = cairo.ImageSurface.create_for_data(memoryview(bgra).cast("B"), cairo.FORMAT_RGB24, W, H, W * 4)
    ctx = cairo.Context(surf)
    draw(ctx)
    surf.flush()
    return cv2.cvtColor(bgra, cv2.COLOR_BGRA2BGR)

def font(ctx, size, bold=True):
    ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)

def spaced_width(ctx, s, sp):
    return sum(ctx.text_extents(ch)[4] for ch in s) + sp * (len(s) - 1)

def text_spaced(ctx, s, x, y, sp, rgba, center=True, shadow=0.0):
    w = spaced_width(ctx, s, sp)
    x0 = x - w / 2 if center else x
    for pass_ in ([0, 1] if shadow else [1]):
        xx = x0
        for ch in s:
            if pass_ == 0:
                ctx.set_source_rgba(0, 0, 0, shadow)
                ctx.move_to(xx + 3, y + 4)
            else:
                ctx.set_source_rgba(*rgba)
                ctx.move_to(xx, y)
            ctx.show_text(ch)
            xx += ctx.text_extents(ch)[4] + sp
    return w

def text_runs(ctx, runs, x, y, shadow=0.0):
    """runs: [(text, rgba)] drawn centered at x as one line."""
    total = sum(ctx.text_extents(t)[4] for t, _ in runs)
    xx = x - total / 2
    for t, c in runs:
        if shadow:
            ctx.set_source_rgba(0, 0, 0, shadow); ctx.move_to(xx + 3, y + 4); ctx.show_text(t)
        ctx.set_source_rgba(*c); ctx.move_to(xx, y); ctx.show_text(t)
        xx += ctx.text_extents(t)[4]

def bottom_shade(img, top=640, strength=0.75):
    g = np.ones((H, 1), np.float32)
    ys = np.arange(H)
    a = np.clip((ys - top) / (H - top), 0, 1) ** 1.3 * strength
    g[:, 0] = 1 - a
    return (img.astype(np.float32) * g[:, :, None]).astype(np.uint8)

SHADE = None

# ---------------- sources ----------------
print('loading clips', file=sys.stderr)
open18 = Clip(f'{SRC}/open18.mp4')
clips = {
    'iss': Clip(f'{SRC}/clip_121.mp4'),
    'sun': Clip(f'{SRC}/clip_146.5.mp4'),
    'sir': Clip(f'{SRC}/clip_196.5.mp4'),
    'ns': Clip(f'{SRC}/clip_239.5.mp4'),
    'bh': Clip(f'{SRC}/clip_309.mp4'),
    'par': Clip(f'{SRC}/clip_part2.mp4'),
}

# shot: (start, end, clip, cx, cy, z0, trip no, name, tag)
SHOTS = [
    (154, 172, 'iss', 960, 590, 1.50, 1, 'THE SPACE STATION', 'REAL PHOTO · NASA'),
    (172, 190, 'sun', 480, 560, 2.0, 2, 'THE SUN', 'REAL IMAGE · NASA SDO'),
    (190, 208, 'sir', 960, 530, 1.50, 3, 'A WHITE DWARF', 'REAL PHOTO · HUBBLE'),
    (208, 226, 'ns', 960, 560, 1.50, 4, 'A NEUTRON STAR', 'OUR DRAWING'),
    (226, 265, 'bh', 960, 540, 1.25, 5, 'A BLACK HOLE', 'OUR RENDER · REAL LIGHT BENDING'),
    (265, 330, 'par', 960, 540, 1.25, 6, '', 'ILLUSTRATION · SKY: STOCK FOOTAGE'),
]

# ---------------- part A: footprint (0-5.13 s) ----------------
def part_a(f):
    if f < 105:
        src = int(round(27 + f * (78 / 105)))
    else:
        src = int(round(105 + (f - 105) * (45 / 48)))
    return open18.get(src)

# ---------------- part B: six-trip preview ----------------
def draw_progress(ctx, active, alpha=1.0):
    n, gap, wseg, y = 6, 14, 70, 70
    total = n * wseg + (n - 1) * gap
    x0 = W / 2 - total / 2
    for i in range(n):
        x = x0 + i * (wseg + gap)
        if i + 1 < active:
            ctx.set_source_rgba(1, 1, 1, 0.85 * alpha)
        elif i + 1 == active:
            ctx.set_source_rgba(*ORANGE, alpha)
        else:
            ctx.set_source_rgba(1, 1, 1, 0.25 * alpha)
        ctx.rectangle(x, y, wseg, 6); ctx.fill()

def part_b(f):
    for (s, e, key, cx, cy, z0, trip, name, tag) in SHOTS:
        if s <= f < e: break
    k = f - s
    dur = e - s
    clip = clips[key]
    img = clip.get(k)
    z = z0 * (1 + 0.07 * k / dur)
    img = zoom(img, cx, cy, z)
    img = bottom_shade(img, 600, 0.8)
    # punchy cut: brief flash at the start of each shot
    if k < 3:
        img = cv2.addWeighted(img, 1.0, np.full_like(img, 255), (3 - k) * 0.12, 0)
    t = f / FPS

    def draw(ctx):
        draw_progress(ctx, trip)
        # honesty tag
        font(ctx, 20, False)
        text_spaced(ctx, tag, W - 60 - spaced_width(ctx, tag, 2), H - 40, 2, (1, 1, 1, 0.55), center=False)
        if key != 'par':
            font(ctx, 30)
            text_spaced(ctx, f'TRIP {trip}', W / 2, 860 if key != 'bh' else 770, 8, (*ORANGE, 1), shadow=0.6)
            font(ctx, 78 if key != 'bh' else 64)
            text_spaced(ctx, name, W / 2, 950 if key != 'bh' else 845, 3, (1, 1, 1, 1), shadow=0.7)
        if key == 'bh':
            a = ease((k - 4) / 6)
            sc = 1.0 + 0.25 * (1 - ease_out((k - 4) / 8))
            ctx.save(); ctx.translate(W / 2, 990); ctx.scale(sc, sc)
            font(ctx, 118)
            text_runs(ctx, [('1 NIGHT = ', (1, 1, 1, a)), ('56 YEARS', (*ORANGE, a))], 0, 0, shadow=0.7 * a)
            ctx.restore()
        if key == 'par':
            # date appears with "something that really happened" (~9.35 s)
            a = ease((t - 9.30) / 0.35)
            font(ctx, 132)
            text_spaced(ctx, '15 OCT 1991', W / 2, 930, 6, (1, 1, 1, a), shadow=0.7 * a)
            font(ctx, 34)
            text_spaced(ctx, 'A REAL DETECTION', W / 2, 995, 10, (*ORANGE, a), shadow=0.6 * a)
    img = with_cairo(img, draw)
    # fade the last shot to black for the rule card
    if key == 'par' and f >= 322:
        img = (img.astype(np.float32) * (1 - (f - 321) / 9)).astype(np.uint8)
    return img

# ---------------- part C: the one rule (11.0-17.33 s) ----------------
rng = random.Random(34)
STARS = [(rng.uniform(0, 2 * math.pi), rng.uniform(0.02, 1.0), rng.uniform(0.4, 1.0)) for _ in range(900)]

def star_speed(t):
    # slow drift, a warp burst at "You're indestructible" (12.62 s), then calm
    base = 0.10
    burst = 1.6 * math.exp(-((t - 12.75) / 0.35) ** 2)
    return base + burst

# integrate star radius offset over time
_offsets = {}
def star_phase(f):
    if f in _offsets: return _offsets[f]
    acc = 0.0
    for i in range(330, f + 1):
        acc += star_speed(i / FPS) / FPS
        _offsets[i] = acc
    return _offsets[f]

# static glow text layer for the big line (rendered once)
def render_text_layer(draw_fn, pad=0):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    draw_fn(ctx)
    surf.flush()
    a = np.frombuffer(surf.get_data(), np.uint8).reshape(H, W, 4).copy()
    return a  # premultiplied BGRA

def big_line(ctx):
    font(ctx, 168)
    text_spaced(ctx, "YOU CAN'T BE HURT", W / 2, 600, 4, (1, 1, 1, 1))

BIG = render_text_layer(big_line)
BIG_GLOW = cv2.GaussianBlur(cv2.resize(BIG, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 9)
BIG_GLOW = cv2.resize(BIG_GLOW, (W, H), interpolation=cv2.INTER_LINEAR)

def comp_layer(img, layer, alpha, scale, cx=W / 2, cy=560, tint=(1, 1, 1)):
    if alpha <= 0: return img
    if scale != 1.0:
        M = np.float32([[scale, 0, cx - scale * cx], [0, scale, cy - scale * cy]])
        layer = cv2.warpAffine(layer, M, (W, H), flags=cv2.INTER_LINEAR)
    a = layer[:, :, 3:4].astype(np.float32) / 255 * alpha
    col = layer[:, :, :3].astype(np.float32) * alpha  # premultiplied
    col *= np.array([tint[2], tint[1], tint[0]], np.float32)
    out = img.astype(np.float32) * (1 - a) + col
    return np.clip(out, 0, 255).astype(np.uint8)

def comp_add(img, layer, gain):
    if gain <= 0: return img
    return cv2.addWeighted(img, 1.0, layer[:, :, :3], gain, 0)

def part_c(f):
    t = f / FPS
    k = f - 330
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    ctx = cairo.Context(surf)
    # background: deep space gradient with a slowly breathing blue-violet core
    pulse = 0.5 + 0.5 * math.sin(t * 2.2)
    g = cairo.RadialGradient(W / 2, 560, 50, W / 2, 560, 1150)
    core = 0.30 + 0.08 * pulse + 0.35 * math.exp(-((t - 12.7) / 0.5) ** 2)
    g.add_color_stop_rgb(0, 0.10 * core * 3, 0.16 * core * 3, 0.34 * core * 3)
    g.add_color_stop_rgb(0.45, 0.05, 0.07, 0.16)
    g.add_color_stop_rgb(1, 0.01, 0.01, 0.03)
    ctx.set_source(g); ctx.paint()
    # warp stars
    ph = star_phase(f)
    spd = star_speed(t)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for (ang, r0, br) in STARS:
        r = (r0 + ph * (0.6 + br)) % 1.0
        rr = 40 + (r ** 2.2) * 1250
        streak = min(380, 10 + spd * 260 * (0.3 + r) * br)
        x1, y1 = W / 2 + math.cos(ang) * rr, 560 + math.sin(ang) * rr * 0.75
        x0, y0 = W / 2 + math.cos(ang) * max(30, rr - streak), 560 + math.sin(ang) * max(30, rr - streak) * 0.75
        a = min(1, r * 2.2) * br * 0.85
        ctx.set_source_rgba(0.80, 0.88, 1.0, a)
        ctx.set_line_width(1.0 + 1.6 * r * br)
        ctx.move_to(x0, y0); ctx.line_to(x1, y1); ctx.stroke()
    # "THE ONE RULE" from "So here's the deal" (11.26 s)
    a1 = ease((t - 11.15) / 0.4)
    if a1 > 0:
        y = 405 - 20 * (1 - ease_out((t - 11.15) / 0.5))
        font(ctx, 46)
        w = spaced_width(ctx, 'THE ONE RULE', 14)
        text_spaced(ctx, 'THE ONE ', W / 2 - w / 2 + spaced_width(ctx, 'THE ONE ', 14) / 2, y, 14, (1, 1, 1, a1))
        text_spaced(ctx, 'RULE', W / 2 + w / 2 - spaced_width(ctx, 'RULE', 14) / 2, y, 14, (*ORANGE, a1))
        # orange line grows under it
        lw = 360 * ease_out((t - 11.3) / 0.6)
        ctx.set_source_rgba(*ORANGE, a1 * 0.9)
        ctx.rectangle(W / 2 - lw / 2, y + 26, lw, 4); ctx.fill()
    # "EVERYTHING ELSE IS REAL PHYSICS" at 14.70 s
    a3 = ease((t - 14.62) / 0.4)
    if a3 > 0:
        y = 735 + 26 * (1 - ease_out((t - 14.62) / 0.5))
        font(ctx, 64)
        text_runs(ctx, [('EVERYTHING ELSE IS ', (1, 1, 1, a3 * 0.95)), ('REAL PHYSICS', (*ORANGE, a3))], W / 2, y)
    surf.flush()
    img = np.frombuffer(surf.get_data(), np.uint8).reshape(H, W, 4)[:, :, :3].copy()
    # big line punch-in at 12.62 s
    tb = t - 12.58
    if tb > 0:
        ab = ease(tb / 0.12)
        sc = 1.0 + 0.35 * (1 - ease_out(tb / 0.30))
        sc *= 1.0 + 0.012 * max(0, t - 13)   # slow push afterwards
        glow = 0.55 + 0.9 * math.exp(-(tb / 0.35) ** 2) + 0.12 * pulse
        gl = BIG_GLOW
        if sc != 1.0:
            M = np.float32([[sc, 0, W / 2 - sc * W / 2], [0, sc, 560 - sc * 560]])
            gl = cv2.warpAffine(BIG_GLOW, M, (W, H), flags=cv2.INTER_LINEAR)
        img = comp_add(img, gl, glow * ab)
        img = comp_layer(img, BIG, ab, sc)
        if tb < 0.15:   # impact flash
            img = cv2.addWeighted(img, 1.0, np.full_like(img, 255), 0.35 * (1 - tb / 0.15), 0)
    # fade out to meet the ladder (orig. frame 520 is near black)
    if f >= 508:
        img = (img.astype(np.float32) * max(0, 1 - (f - 507) / 12)).astype(np.uint8)
    # fade in from black
    if k < 6:
        img = (img.astype(np.float32) * (k / 6)).astype(np.uint8)
    return img

def frame(f):
    if f < 154: return part_a(f)
    if f < 330: return part_b(f)
    return part_c(f)

if STILLS:
    for f in STILLS:
        cv2.imwrite(f'{OUT}/s_{f:03d}.jpg', frame(f), [cv2.IMWRITE_JPEG_QUALITY, 90])
    sys.exit(0)

p = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24',
                      '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium',
                      '-crf', '10', '-pix_fmt', 'yuv420p', '-profile:v', 'high', OUT], stdin=subprocess.PIPE)
for f in range(N):
    p.stdin.write(frame(f).tobytes())
    if f % 60 == 0: print('frame', f, file=sys.stderr)
p.stdin.close(); p.wait()
print('done', OUT)
