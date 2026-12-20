"""Video 34 v3.4: put the new spinning-black-hole frames (kerr.c, jobs/v34-bh/frames) into trip 5, with the labels
redrawn and the YOU/EARTH clocks lifted from v3.3, and write three picture-only segments.
usage: python3 v34_bh_composite.py SEG(A|B|C) [first last]   (run on the Mac/VM; reads the SSD)"""
import os, sys, math, subprocess, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

HOME = os.path.expanduser('~')
SSD = f'{HOME}/mnt/Gahanarka-SSD'
J = f'{SSD}/jobs/v34-bh'
V33 = f'{SSD}/gahanarka-upload/34-time-dilation-long/one-second-here-10000-years-on-earth-v3.3.mp4'
FONTS = f'{HOME}/mnt/youtube-2d-automation/assets/fonts'
W, H, FPS = 1920, 1080, 30
SEGS = {'A': (8534, 10102), 'B': (10271, 10334), 'C': (10413, 10597)}
POV = (328.67, 344.6)


def bebas(sz): return ImageFont.truetype(f'{FONTS}/BebasNeue-Regular.ttf', sz)


def oswald(sz, wt=600):
    f = ImageFont.truetype(f'{FONTS}/Oswald[wght].ttf', sz); f.set_variation_by_axes([wt]); return f


AMBER = (255, 196, 92); WHITE = (255, 255, 255); GREY = (200, 202, 210)


def ease(x): x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)


def env(t, a, b, fi=0.4, fo=0.5): return ease((t - a) / fi) * ease((b - t) / fo)


def tracked(d, xy, s, font, fill, track=0, anchor='ms', alpha=1.0, shadow=True):
    """Centered text with letter spacing."""
    x, y = xy; widths = [d.textlength(c, font=font) for c in s]; tw = sum(widths) + track * (len(s) - 1)
    x0 = x - tw / 2 if anchor == 'ms' else x
    col = tuple(int(c) for c in fill) + (int(255 * alpha),)
    for pas in ((0, 1) if shadow else (1,)):
        xx = x0
        for c, w in zip(s, widths):
            if pas == 0: d.text((xx + 3, y + 3), c, font=font, fill=(0, 0, 0, int(150 * alpha)), anchor='ls')
            else: d.text((xx, y), c, font=font, fill=col, anchor='ls')
            xx += w + track


def labels(t):
    """List of (draw-function) for time t."""
    ops = []
    a = env(t, 284.6, 290.2, 0.45, 0.6)
    if a > 0:
        def f(d, a=a):
            tracked(d, (W / 2, 400), 'TRIP 5', bebas(64), AMBER, track=10, alpha=a)
            d.line([(W / 2 - 270, 425), (W / 2 + 270, 425)], fill=AMBER + (int(230 * a),), width=4)
            tracked(d, (W / 2, 560), "ONE NIGHT'S SLEEP", bebas(150), WHITE, track=2, alpha=a)
            tracked(d, (W / 2, 650), 'A BLACK HOLE', oswald(44, 500), WHITE, track=6, alpha=a)
        ops.append(f)
    a = env(t, 298.7, 303.2)
    if a > 0: ops.append(lambda d, a=a: tracked(d, (W / 2, 930), 'SPINNING AT 99.9% OF THE MAXIMUM', oswald(32), AMBER, track=4, alpha=a))
    a = env(t, 304.0, 309.3)
    if a > 0: ops.append(lambda d, a=a: tracked(d, (W / 2, 930), 'YOUR ORBIT: AS TIGHT AS PHYSICS ALLOWS', oswald(32), AMBER, track=4, alpha=a))
    a = env(t, 309.8, 315.7)
    if a > 0:
        def f(d, a=a):
            tracked(d, (W / 2, 930), 'THE SIDE SPINNING TOWARD YOU SHINES BRIGHTER', oswald(32), AMBER, track=4, alpha=a)
            tracked(d, (W / 2, 975), 'REAL EFFECT: DOPPLER BEAMING', oswald(24, 500), WHITE, track=4, alpha=0.85 * a)
        ops.append(f)
    a = env(t, 316.0, 320.3, 0.3, 0.4)
    if a > 0:
        def f(d, a=a):
            tracked(d, (W / 2, 930), '1 HOUR = 7 YEARS', bebas(150), WHITE, track=8, alpha=a)
            tracked(d, (W / 2, 1005), "KIP THORNE'S CALCULATION", oswald(30), AMBER, track=4, alpha=a)
        ops.append(f)
    a = env(t, 320.5, 328.4, 0.4, 0.5)
    if a > 0:
        def f(d, a=a):
            tracked(d, (W / 2, 930), 'THE LIMIT PHYSICS ALLOWS', bebas(120), AMBER, track=6, alpha=a)
            tracked(d, (W / 2, 1005), 'NO SUCH BLACK HOLE FOUND YET', oswald(30), WHITE, track=4, alpha=a)
        ops.append(f)
    return ops


def credit(d, t, pov):
    s = 'OUR RENDER · REAL LIGHT BENDING · SPINNING BLACK HOLE' if not pov else 'VIEW FROM YOUR CAPSULE · OUR RENDER · REAL LIGHT BENDING'
    # in the capsule view the YOU/EARTH clocks fill the top band, so the credit goes bottom-left
    d.text((60, 72) if not pov else (60, H - 34), s, font=oswald(22, 500), fill=GREY + (190,), anchor='ls')
    if pov: d.text((W - 60, H - 34), 'ILLUSTRATION', font=oswald(20, 500), fill=GREY + (170,), anchor='rs')


class Orig:
    """Sequential reader for v3.3 frames."""
    def __init__(self, f0):
        self.cap = cv2.VideoCapture(V33); self.cap.set(cv2.CAP_PROP_POS_FRAMES, f0); self.f = f0
    def read(self):
        ok, fr = self.cap.read(); self.f += 1; return fr


def hud_from(orig):
    """The clocks band at the top of a v3.3 capsule frame, as (colour, alpha)."""
    band = orig[:260].astype(np.float32) / 255
    lum = band.max(2)
    alpha = np.clip((lum - 0.10) / 0.25, 0, 1)
    alpha[40:100, :600] *= 0     # drop only v3.3's old credit line (keeps the YOU clock's value, e.g. "11 MIN")
    return band, alpha


def main():
    seg = sys.argv[1]; a, b = SEGS[seg]
    if len(sys.argv) > 3: a, b = int(sys.argv[2]), int(sys.argv[3])
    out = f'{J}/v34bh_seg{seg}_{a}_{b}.mp4'
    p = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '14', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    o = Orig(a); A0, B0 = SEGS[seg]
    for f in range(a, b + 1):
        t = f / FPS
        orig = o.read()
        fr = cv2.imread(f'{J}/frames/f_{f:05d}.ppm')
        if fr is None: raise SystemExit(f'missing frame {f}')
        pov = POV[0] <= t < POV[1]
        if pov:
            # sleep: the view dims as you fall asleep and returns when you wake
            k = 1.0
            if 329.4 <= t < 331.6: k = 1 - 0.85 * ease((t - 329.4) / 1.1)
            if t >= 331.6: k = min(1.0, 0.15 + 0.85 * ease((t - 331.6) / 0.8)) if t < 332.6 else 1.0
            fr = (fr.astype(np.float32) * k).astype(np.uint8)
            if t < 337.0 and orig is not None:
                band, al = hud_from(orig)
                top = fr[:260].astype(np.float32) / 255
                fr[:260] = (np.clip(top * (1 - al[..., None]) + band * al[..., None], 0, 1) * 255).astype(np.uint8)
        im = Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)).convert('RGBA')
        layer = Image.new('RGBA', im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
        credit(d, t, pov)
        for op in labels(t): op(d)
        im = Image.alpha_composite(im, layer).convert('RGB')
        fr = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)
        # crossfade with v3.3 at the segment's first and last 8 frames
        n = 8
        if orig is not None:
            if f - A0 < n: w = (f - A0 + 1) / (n + 1); fr = cv2.addWeighted(fr, w, orig, 1 - w, 0)
            if B0 - f < n: w = (B0 - f + 1) / (n + 1); fr = cv2.addWeighted(fr, w, orig, 1 - w, 0)
        p.stdin.write(fr.tobytes())
    p.stdin.close(); p.wait(); print('done', out)


if __name__ == '__main__':
    main()
