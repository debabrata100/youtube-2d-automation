"""Video 34 bold-style thumbnails (v3.3): one object + 2-3 huge words.
python3 thumbs_bold.py OUTDIR    (needs bg2.png = bh.c black hole render, mirrored)"""
import sys, math, random, numpy as np, cv2, cairocffi as cairo
from PIL import Image, ImageDraw, ImageFont
OUT = sys.argv[1]
W, H = 1920, 1080
OSW = '/root/.fonts/Oswald[wght].ttf'

def osw(size):
    f = ImageFont.truetype(OSW, size)
    f.set_variation_by_axes([700])
    return f

def to_np(surf):
    surf.flush()
    return np.frombuffer(surf.get_data(), np.uint8).reshape(H, W, 4)[:, :, :3].copy()

def glow(img, k, gain):
    small = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), k)
    return cv2.addWeighted(img, 1, cv2.resize(small, (W, H)), gain, 0)

def warp_bg(cx, cy, seed=7, n=700):
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); c = cairo.Context(surf)
    g = cairo.RadialGradient(cx, cy, 30, cx, cy, 1300)
    g.add_color_stop_rgb(0, 0.10, 0.11, 0.16); g.add_color_stop_rgb(0.5, 0.03, 0.035, 0.06); g.add_color_stop_rgb(1, 0.005, 0.005, 0.01)
    c.set_source(g); c.paint()
    rng = random.Random(seed); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for _ in range(n):
        a = rng.uniform(0, 2 * math.pi); r = 80 + rng.random() ** 1.6 * 1400; L = 6 + r * 0.05 * rng.random()
        br = rng.uniform(0.3, 0.9)
        c.set_source_rgba(0.85, 0.9, 1, br); c.set_line_width(1 + 2 * rng.random())
        c.move_to(cx + math.cos(a) * r, cy + math.sin(a) * r)
        c.line_to(cx + math.cos(a) * (r + L), cy + math.sin(a) * (r + L)); c.stroke()
    return surf, c

def footprint(c, cx, cy, s, rgba):
    c.save(); c.translate(cx, cy); c.rotate(0.10); c.scale(s, s)
    c.set_source_rgba(*rgba)
    # sole: heel + arch + ball, built from ellipses
    c.move_to(-10, 200)
    c.curve_to(-75, 200, -80, 110, -55, 60)      # heel, outer side
    c.curve_to(-35, 15, -40, -40, -60, -80)     # outer edge up to the ball
    c.curve_to(-80, -140, -20, -160, 30, -150)  # ball top
    c.curve_to(95, -140, 100, -90, 75, -45)     # inner ball
    c.curve_to(45, 5, 45, 60, 45, 110)          # arch (inner)
    c.curve_to(48, 185, 30, 200, -10, 200)
    c.close_path(); c.fill()
    for (x, y, r) in [(-36, -190, 30), (10, -205, 23), (45, -196, 20), (73, -178, 17), (94, -152, 14)]:
        c.arc(x, y, r, 0, 2 * math.pi); c.fill()
    c.restore()

def beam(c, x, top, bottom, w):
    g = cairo.LinearGradient(0, top, 0, bottom)
    g.add_color_stop_rgba(0, 0.75, 0.82, 1.0, 0.0); g.add_color_stop_rgba(1, 0.75, 0.82, 1.0, 0.55)
    c.set_source(g); c.move_to(x - 6, top); c.line_to(x + 6, top); c.line_to(x + w, bottom); c.line_to(x - w, bottom); c.close_path(); c.fill()

def text_block(img, lines, x_right=None, x_left=None, x_center=None):
    pil = Image.fromarray(img[:, :, ::-1]); d = ImageDraw.Draw(pil)
    for (txt, size, y, col) in lines:
        f = osw(size)
        if x_right is not None: anchor, x = 'rs', x_right
        elif x_center is not None: anchor, x = 'ms', x_center
        else: anchor, x = 'ls', x_left
        d.text((x + 6, y + 8), txt, font=f, fill=(0, 0, 0), anchor=anchor)   # soft drop shadow
        d.text((x, y), txt, font=f, fill=col, anchor=anchor)
    return np.array(pil)[:, :, ::-1].copy()

WHITE, GOLD = (255, 255, 255), (232, 170, 70)

def footprint_scene():
    surf, c = warp_bg(560, 520)
    img = to_np(surf)
    img = (img.astype(np.float32) * 0.55).astype(np.uint8)          # keep space dark
    # beam layer
    bs = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); bc = cairo.Context(bs)
    beam(bc, 575, 330, 1080, 120)
    bl = to_np(bs); bl = cv2.GaussianBlur(bl, (0, 0), 30)
    img = cv2.addWeighted(img, 1, bl, 0.9, 0)
    # foot layer: shape + controlled glow
    fs = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); fc = cairo.Context(fs)
    footprint(fc, 560, 560, 1.5, (1.0, 0.80, 0.45, 1))
    foot = to_np(fs)
    small = cv2.resize(foot, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    halo = cv2.resize(cv2.GaussianBlur(small, (0, 0), 14), (W, H))
    halo2 = cv2.resize(cv2.GaussianBlur(small, (0, 0), 4), (W, H))
    img = cv2.addWeighted(img, 1, halo, 0.9, 0)
    img = cv2.addWeighted(img, 1, halo2, 0.6, 0)
    # crisp foot on top, warm white centre
    fs2 = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c2 = cairo.Context(fs2)
    footprint(c2, 560, 560, 1.5, (1.0, 0.88, 0.62, 1))
    a = np.frombuffer(fs2.get_data(), np.uint8).reshape(H, W, 4).astype(np.float32) / 255
    img = (img.astype(np.float32) * (1 - a[..., 3:4]) + a[..., :3] * 255).clip(0, 255).astype(np.uint8)
    fs3 = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c3 = cairo.Context(fs3)
    footprint(c3, 560, 560, 1.5, (1.0, 0.98, 0.92, 1))
    inner = np.frombuffer(fs3.get_data(), np.uint8).reshape(H, W, 4)[..., 3]
    inner = cv2.erode(inner, np.ones((25, 25), np.uint8)); inner = cv2.GaussianBlur(inner, (0, 0), 10).astype(np.float32)[..., None] / 255
    img = (img.astype(np.float32) * (1 - inner * 0.8) + np.array([235, 250, 255], np.float32) * inner * 0.8).clip(0, 255).astype(np.uint8)
    return img

def save(img, name):
    Image.fromarray(img[:, :, ::-1]).resize((1280, 720), Image.LANCZOS).save(f'{OUT}/{name}', quality=94)

# T1: ONE STEP (pairs with "One Step Here = 10,000 Years on Earth")
fp = footprint_scene()
save(text_block(fp, [('ONE', 420, 500, WHITE), ('STEP', 420, 960, GOLD)], x_right=1860), 'thumb-f-one-step.jpg')

# T2: 1 STEP = 10,000 YEARS (number-led variant)
save(text_block(fp, [('1 STEP =', 250, 420, WHITE), ('10,000', 330, 770, GOLD), ('YEARS', 230, 1010, GOLD)], x_right=1860),
     'thumb-g-1-step-10000-years.jpg')

# T3: black hole, 1 NIGHT / 56 YEARS (pairs with "Sleep Here One Night, Wake Up 56 Years Later")
bh = cv2.imread('bg2.png')
bh = cv2.resize(bh, (W, H))
xx = np.arange(W, dtype=np.float32); m = np.clip((xx - 850) / 450, 0, 1) * 0.70
bh = (bh.astype(np.float32) * (1 - m)[None, :, None]).astype(np.uint8)
save(text_block(bh, [('1 NIGHT', 330, 450, WHITE), ('56 YEARS', 330, 900, GOLD)], x_right=1870), 'thumb-h-1-night-56-years.jpg')
print('ok')
