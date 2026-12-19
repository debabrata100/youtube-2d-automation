"""Thumbnail D for long video 2: two clocks. Yours is frozen at one second; Earth's hands are a blur of 10,000 years.
One hand-drawn arrow points at the strange one (yours). Writes 1280x720 JPEG.
  python3 episodes/lv2/thumb_d.py out.jpg [--lang hi]
--lang hi: the Hindi thumbnail for the Hindi audio track (Teko, a condensed Devanagari face that matches Bebas Neue;
FONTS/Teko[wght].ttf, OFL, from github.com/google/fonts). Needs Pillow with raqm for Devanagari shaping."""
import sys, os, math, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'scripts'))
from longform.kinetic import FONTS

W, H = 1920, 1080; R = 300; YC = 470
ICE = (255, 214, 150); GOLD = (90, 196, 255)          # BGR


def glow(img, sig, k):
    sm = cv2.GaussianBlur(cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), sig / 4)
    return cv2.resize(sm, (W, H)).astype(np.float32) * k


def clock(layer, cx, col, hands, blur=False):
    cv2.circle(layer, (cx, YC), R, (34, 26, 22), -1, cv2.LINE_AA)
    cv2.circle(layer, (cx, YC), R, col, 16, cv2.LINE_AA)
    for k in range(60):
        q = 2 * math.pi * k / 60; r0 = R * (.80 if k % 5 == 0 else .88)
        cv2.line(layer, (int(cx + r0 * math.cos(q)), int(YC + r0 * math.sin(q))), (int(cx + R * .94 * math.cos(q)), int(YC + R * .94 * math.sin(q))),
                 (225, 228, 232), 9 if k % 5 == 0 else 3, cv2.LINE_AA)
    if blur:                                                # hands spun round thousands of times: a disc of streaks
        for j in range(72):                                 # ghost hands all the way round, brightest near the newest
            q = 2 * math.pi * j / 72; k = .10 + .45 * (j / 72) ** 3; c = tuple(int(v * k) for v in (230, 235, 245))
            cv2.line(layer, (cx, YC), (int(cx + R * .80 * math.cos(q - math.pi / 2)), int(YC + R * .80 * math.sin(q - math.pi / 2))), c, 6, cv2.LINE_AA)
    for ang, ln, wd in hands:
        q = ang - math.pi / 2; cv2.line(layer, (cx, YC), (int(cx + R * ln * math.cos(q)), int(YC + R * ln * math.sin(q))), (250, 250, 252), wd, cv2.LINE_AA)
    cv2.circle(layer, (cx, YC), 16, col, -1, cv2.LINE_AA)


def main(out, lang='en'):
    rng = np.random.default_rng(9); yy, xx = np.mgrid[:H, :W].astype(np.float32)
    img = np.zeros((H, W, 3), np.float32); img[:] = (16, 10, 6)
    for x0, c in ((480, (60, 34, 14)), (1440, (14, 40, 70))):
        img += np.exp(-((xx - x0) ** 2 + (yy - YC) ** 2) / (2 * 420 ** 2))[..., None] * np.array(c, np.float32) * .45
    for _ in range(700):                                    # faint stars
        x, y = rng.integers(0, W), rng.integers(0, H); b = rng.uniform(40, 160); cv2.circle(img, (int(x), int(y)), 1, (b, b, b), -1)
    lay = np.zeros((H, W, 3), np.uint8)
    clock(lay, 480, ICE, ((0.0, .52, 18), (2 * math.pi / 60 * 1 / 60, .80, 10), (2 * math.pi / 60, .86, 4)))   # 12:00:01
    clock(lay, 1440, GOLD, ((2 * math.pi * .97, .80, 10),), blur=True)
    rims = np.zeros((H, W, 3), np.uint8)
    for x, c in ((480, ICE), (1440, GOLD)): cv2.circle(rims, (x, YC), R, c, 18, cv2.LINE_AA)
    face = (np.hypot(xx - 480, yy - YC) < R) | (np.hypot(xx - 1440, yy - YC) < R)
    img = np.where(face[..., None], lay.astype(np.float32), img + lay.astype(np.float32))
    img = np.clip(img + glow(rims, 40, 1.0) * (~face)[..., None] + glow(rims, 140, .5), 0, 255).astype(np.uint8)

    pil = Image.fromarray(img[..., ::-1]); dr = ImageDraw.Draw(pil)
    if lang == 'hi':
        def teko(size, wght):
            f = ImageFont.truetype(str(FONTS / 'Teko[wght].ttf'), size, layout_engine=ImageFont.Layout.RAQM); f.set_variation_by_axes([wght]); return f
        big, small = teko(184, 600), teko(92, 560)
        labels = ((480, '1 सेकंड', 'आप', (150, 214, 255)), (1440, '10,000 साल', 'पृथ्वी', (255, 196, 90)))
        y1, y2 = 918, 118
    else:
        big = ImageFont.truetype(str(FONTS / 'BebasNeue-Regular.ttf'), 190); small = ImageFont.truetype(str(FONTS / 'BebasNeue-Regular.ttf'), 70)
        labels = ((480, '1 SECOND', 'YOU', (150, 214, 255)), (1440, '10,000 YEARS', 'EARTH', (255, 196, 90)))
        y1, y2 = 940, 120
    for x, l1, l2, c in labels:
        dr.text((x, y1), l1, font=big, fill=c, anchor='mm', stroke_width=10, stroke_fill=(0, 0, 0))
        dr.text((x, y2), l2, font=small, fill=(235, 235, 240), anchor='mm', stroke_width=6, stroke_fill=(0, 0, 0))
    pts = [(1010 - 250 * s, 70 + 190 * s ** 1.4 - 70 * math.sin(math.pi * s)) for s in np.linspace(0, 1, 30)]     # the arrow: at your clock
    for w, c in ((26, (0, 0, 0)), (13, (255, 255, 255))):
        dr.line(pts, fill=c, width=w, joint='curve')
        tip = pts[-1]; dx, dy = tip[0] - pts[-4][0], tip[1] - pts[-4][1]; n = math.hypot(dx, dy); dx, dy = dx / n, dy / n
        for s in (1, -1):
            q = math.atan2(dy, dx) + math.pi - s * .55
            dr.line([tip, (tip[0] + 64 * math.cos(q), tip[1] + 64 * math.sin(q))], fill=c, width=w)
    pil.resize((1280, 720), Image.LANCZOS).save(out, quality=92)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'thumb-d.jpg', sys.argv[sys.argv.index('--lang') + 1] if '--lang' in sys.argv else 'en')
