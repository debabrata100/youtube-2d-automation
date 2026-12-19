"""Thumbnail C for long video 2: a beam of light racing into a clock face down a curved spacetime funnel, with two bold
lines of text and a hand-drawn arrow. Writes 1280x720 JPEG.
  python3 episodes/lv2/thumb_c.py out.jpg [--lang hi]
--lang hi: the Hindi thumbnail for the Hindi audio track, in Martel Heavy (a Devanagari serif close to the English
one; assets/fonts/Martel-Heavy.ttf, OFL, from github.com/google/fonts). Needs Pillow with raqm."""
import os, sys, math, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1920, 1080; CX, CY, R = 1520, 650, 280
SERIF = '/usr/share/texmf/fonts/opentype/public/tex-gyre/texgyrebonum-bold.otf'


def glow(img, sig, k):
    sm = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    sm = cv2.GaussianBlur(sm, (0, 0), sig / 4)
    return cv2.resize(sm, (W, H)) * k


HI1, HI2, HY1, HY2 = 180, 190, -20, 175          # Hindi sizes and baselines (Martel sits low in its box)


def main(out, lang='en'):
    yy, xx = np.mgrid[:H, :W].astype(np.float32)
    img = np.zeros((H, W, 3), np.float32)
    img += np.exp(-((xx - CX) ** 2 + (yy - CY) ** 2) / (2 * 700 ** 2))[..., None] * np.array([26, 12, 4], np.float32)   # faint blue haze

    # spacetime funnel: rings shrinking toward the clock, and lines converging on it
    grid = np.zeros((H, W, 3), np.uint8)
    for k in range(1, 26):
        s = k / 25; rx = 40 + 1700 * s ** 1.6; ry = 30 + 720 * s ** 1.9; x0 = CX - 1500 * s ** 1.3
        cv2.ellipse(grid, (int(x0), CY), (int(rx * .18 + 20), int(ry)), 0, 0, 360, (255, 160, 60), 2, cv2.LINE_AA)
    for a in np.linspace(-1.4, 1.4, 19):
        pts = [(CX - 1900 * s, CY + math.sin(a) * (40 + 780 * s ** 1.9)) for s in np.linspace(0, 1, 40)]
        cv2.polylines(grid, [np.int32(pts)], False, (255, 150, 50), 2, cv2.LINE_AA)
    fade = np.clip((CX - xx) / 1400, 0, 1) ** .6 * (1 - np.clip((CX - xx - 1300) / 600, 0, 1) * .5)
    img += grid.astype(np.float32) * (.32 * fade)[..., None]

    # the beam: a hot core with a golden halo, brightest where it meets the clock
    d = np.abs(yy - CY); along = np.clip(xx / CX, 0, 1) ** 1.5 * (xx < CX + 40)
    along = np.clip(xx / (CX - R), 0, 1) ** 1.8 * (xx < CX - R + 6)
    core = np.exp(-(d / 5) ** 2) * along; halo = (np.exp(-(d / 26) ** 2) * .7 + np.exp(-(d / 100) ** 2) * .3) * along
    img += core[..., None] * np.array([235, 250, 255], np.float32) * 1.6 + halo[..., None] * np.array([60, 175, 255], np.float32) * 1.5
    fx, fy = CX - R, CY                                                                  # flare where the light hits the clock
    r2 = (xx - fx) ** 2 + (yy - fy) ** 2
    img += (np.exp(-r2 / (2 * 18 ** 2)) * 1.0 + np.exp(-r2 / (2 * 90 ** 2)) * .45)[..., None] * np.array([200, 235, 255], np.float32) * 1.3
    rng = np.random.default_rng(4)                                                      # speed streaks
    for _ in range(170):
        x = rng.uniform(0, CX - R - 120); y = CY + rng.normal(0, 90 + 60 * (1 - x / CX)); L = rng.uniform(30, 180)
        c = rng.uniform(.3, 1) * (.4 + .6 * x / CX)
        cv2.line(img, (int(x), int(y)), (int(x + L), int(y)), (60 * c, 170 * c, 255 * c), 2, cv2.LINE_AA)

    # the clock
    face = np.zeros((H, W, 3), np.uint8)
    cv2.circle(face, (CX, CY), R, (30, 22, 18), -1, cv2.LINE_AA)
    inside = (np.hypot(xx - CX, yy - CY) < R)[..., None]
    img = np.where(inside, face.astype(np.float32) * (1 - .35 * np.hypot(xx - CX, yy - CY)[..., None] / R) + 10, img)
    rim = np.zeros((H, W, 3), np.uint8)
    cv2.circle(rim, (CX, CY), R, (120, 220, 255), 14, cv2.LINE_AA)
    for k in range(60):
        q = 2 * math.pi * k / 60; r0 = R * (.80 if k % 5 == 0 else .88)
        cv2.line(rim, (int(CX + r0 * math.cos(q)), int(CY + r0 * math.sin(q))), (int(CX + R * .94 * math.cos(q)), int(CY + R * .94 * math.sin(q))),
                 (235, 240, 245), 9 if k % 5 == 0 else 3, cv2.LINE_AA)
    for ang, ln, wd in ((-math.pi / 2 - .05, .52, 16), (-math.pi / 2 + .02, .80, 9)):   # hands at a minute to twelve
        cv2.line(rim, (CX, CY), (int(CX + R * ln * math.cos(ang)), int(CY + R * ln * math.sin(ang))), (245, 245, 250), wd, cv2.LINE_AA)
    cv2.circle(rim, (CX, CY), 16, (120, 220, 255), -1, cv2.LINE_AA)
    for _ in range(90):                                                                  # sparks off the rim, mostly where the light hits
        q = math.pi + rng.normal(0, 1.1); r0 = R + 8; L = rng.uniform(15, 140) * (.5 + .5 * max(0, -math.cos(q)))
        cv2.line(rim, (int(CX + r0 * math.cos(q)), int(CY + r0 * math.sin(q))), (int(CX + (r0 + L) * math.cos(q)), int(CY + (r0 + L) * math.sin(q))),
                 (80, 190, 255), 2, cv2.LINE_AA)
    img += rim.astype(np.float32)
    g8 = np.clip(img, 0, 255).astype(np.uint8); img += glow(g8, 40, .8) + glow(g8, 140, .35)
    img = np.clip(img, 0, 255).astype(np.uint8)

    # text and arrow
    pil = Image.fromarray(img[..., ::-1]); dr = ImageDraw.Draw(pil)
    if lang == 'hi':
        HI = os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'fonts', 'Martel-Heavy.ttf')
        f1 = ImageFont.truetype(HI, HI1, layout_engine=ImageFont.Layout.RAQM); f2 = ImageFont.truetype(HI, HI2, layout_engine=ImageFont.Layout.RAQM)
        L = (('एक कदम =', f1, HY1, (255, 255, 255)), ('10,000 साल', f2, HY2, (255, 196, 70)))
    else:
        f1 = ImageFont.truetype(SERIF, 150); f2 = ImageFont.truetype(SERIF, 158)
        L = (('ONE STEP =', f1, 50, (255, 255, 255)), ('10,000 YEARS', f2, 210, (255, 196, 70)))
    sh = Image.new('L', (W, H), 0); ds = ImageDraw.Draw(sh)
    for (txt, f, y, _) in L:
        ds.text((70, y), txt, font=f, fill=255, stroke_width=14, stroke_fill=255)
    sh = sh.filter(ImageFilter.GaussianBlur(10))
    pil.paste(Image.new('RGB', (W, H), (0, 0, 0)), mask=sh.point(lambda v: int(v * .85)))
    dr = ImageDraw.Draw(pil)
    for (txt, f, y, col) in L: dr.text((70, y), txt, font=f, fill=col)
    pts = [(1110 + 300 * s, 120 + 210 * s ** 1.6 - 40 * math.sin(math.pi * s)) for s in np.linspace(0, 1, 30)]
    for w, c in ((22, (0, 0, 0)), (11, (255, 255, 255))):
        dr.line(pts, fill=c, width=w, joint='curve')
        tip = pts[-1]; dx, dy = tip[0] - pts[-4][0], tip[1] - pts[-4][1]; n = math.hypot(dx, dy); dx, dy = dx / n, dy / n
        for s in (1, -1):
            q = math.atan2(dy, dx) + math.pi - s * .55
            dr.line([tip, (tip[0] + 58 * math.cos(q), tip[1] + 58 * math.sin(q))], fill=c, width=w)
    pil.resize((1280, 720), Image.LANCZOS).save(out, quality=92)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'thumb-c.jpg', sys.argv[sys.argv.index('--lang') + 1] if '--lang' in sys.argv else 'en')
