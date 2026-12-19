"""LV1 thumbnail A in Hindi, for the Hindi audio track: the published English thumbnail with its baked-in text
removed (refilled from the star field, then the right band softly blurred), and Hindi text in Teko.
The film's own background (hero.core_still) needs the Step 4 flight render, which is no longer on disk.

  python3 scripts/lv1/thumb_hindi_a.py A-earth-at-the-centre.jpg OUT.jpg"""
import os, sys, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'assets', 'fonts', 'Teko[wght].ttf')


def detext(im):
    H, W = im.shape[:2]; hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    white = (hsv[..., 2] > 200) & (hsv[..., 1] < 60)
    blue = (hsv[..., 0] > 90) & (hsv[..., 0] < 115) & (hsv[..., 1] > 120) & (hsv[..., 2] > 150)
    box = np.zeros((H, W), bool); box[100:620, 780:1270] = True
    mask = ((white | blue) & box).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(mask, 8); keep = np.zeros_like(mask)
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] > 40: keep[lab == i] = 1          # letters, not single stars
    mask = cv2.dilate(keep, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (35, 35))).astype(bool)   # + the text's shadow
    out = im.copy(); todo = mask.copy()
    for r in range(30, 700, 23):                                       # copy star field from above/below, same column
        for dx in (0, 11, -11, 23, -23):
            for dy in (r, -r):
                if not todo.any(): break
                ys, xs = np.nonzero(todo); sy, sx = ys + dy, xs + dx
                ok = (sy >= 0) & (sy < H) & (sx >= 0) & (sx < W); ok[ok] &= ~mask[sy[ok], sx[ok]]
                out[ys[ok], xs[ok]] = im[sy[ok], sx[ok]]; todo[ys[ok], xs[ok]] = False
    f = out.astype(np.float32); bl = cv2.GaussianBlur(f, (0, 0), 7) * .82  # soft, darker band behind the text
    r = np.clip((np.arange(W, dtype=np.float32) - 760) / 160, 0, 1)[None, :, None]
    return np.clip(f * (1 - r) + bl * r, 0, 255).astype(np.uint8)


def main(src, dst):
    bg = cv2.resize(detext(cv2.imread(src)), (1920, 1080), interpolation=cv2.INTER_CUBIC)
    pil = Image.fromarray(bg[..., ::-1]); dr = ImageDraw.Draw(pil); y = 70
    for txt, size, col in (('पृथ्वी', 270, (255, 255, 255)), ('गैलेक्सी के', 205, (255, 255, 255)), ('बीच में?', 270, (90, 190, 255))):
        f = ImageFont.truetype(FONT, size, layout_engine=ImageFont.Layout.RAQM); f.set_variation_by_axes([600])
        l, t, r, b = dr.textbbox((0, 0), txt, font=f)
        dr.text((1880 - r, y - t), txt, font=f, fill=col, stroke_width=8, stroke_fill=(0, 0, 0)); y += (b - t) + 40
    pil.resize((1280, 720), Image.LANCZOS).save(dst, quality=92)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
