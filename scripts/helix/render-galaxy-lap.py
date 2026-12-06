#!/usr/bin/env python3
"""Galaxy section of "how we really move": NASA/JPL-Caltech PIA10748 (rotated 180 deg, Sun above the centre).

Local time u = 0 at the cut (story time T0):
  0.0-3.8  exponential zoom out from the Sun to the whole galaxy
  4.3-8.3  a gold line traces one lap clockwise (viewed from galactic north) from the Sun back to the Sun
  8.3-end  slow push back toward the Sun

Writes f_00000.jpg.. and camera.json (per frame: sun xy, centre xy, lap progress).
"""
import argparse, json, math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H, FPS = 1080, 1920, 30
SRC = 'assets/nasa/small-world/milky-way-pia10748-r180.webp'
N = 5600
SUN = np.array([2800.0, 1410.0])
GC = np.array([2800.0, 2800.0])
R_ORB = float(np.linalg.norm(SUN - GC))
FIT = 1080 / N * 1.10           # whole galaxy across the frame
S0 = 1080 / N * 4.5             # zoomed on the Sun
ZOOM_END, LAP0, LAP1 = 3.6, 4.0, 8.9
PUSH0, PUSH1 = 12.4, 14.6          # loop: push into the Sun, darken around its glow (story 33.0-35.2)
SUN_LOOP = np.array([540.0, 640.0]) # the Sun's screen position in the helix footage's frame 0
CENTRE_END = (540.0, 1000.0)


def smooth(x):
    x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)


def view(u):
    """scale (screen px per source px), screen position of galaxy centre.
    Starts on the whole galaxy, slightly close, and eases out (centred on the galaxy, not the Sun, so it doesn't repeat
    Short 27's zoom-out from the Sun)."""
    k = smooth(u / ZOOM_END)
    sc = FIT * (1.35 - 0.35 * k)
    if u > LAP1:
        sc = FIT * (1 + 0.10 * smooth((u - LAP1) / 3.0))
    end_c = np.array(CENTRE_END)
    c = end_c.copy()
    if u > PUSH0:  # push into the Sun: exponential zoom with the Sun gliding to its frame-0 position
        kp = smooth((u - PUSH0) / (PUSH1 - PUSH0))
        sc0 = FIT * (1 + 0.10 * smooth((PUSH0 - LAP1) / 3.0))
        sc = sc0 * math.exp(math.log(14.0) * kp)
        sun0 = end_c + sc0 * (SUN - GC)
        sun_at = sun0 + (SUN_LOOP - sun0) * kp
        c = sun_at - sc * (SUN - GC)
    return sc, c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out'); ap.add_argument('--seconds', type=float, default=11.5); ap.add_argument('--frames', default='')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    full = Image.open(SRC).convert('RGB')
    half = full.resize((N // 2, N // 2), Image.LANCZOS)
    quarter = full.resize((N // 4, N // 4), Image.LANCZOS)
    frames = [int(x) for x in a.frames.split(',')] if a.frames else range(int(a.seconds * FPS))
    cam = []
    for f in frames:
        u = f / FPS
        sc, c = view(u)
        # pick a source level so we downsample at most ~2x
        src, k = (full, 1) if sc > 0.5 else ((half, 2) if sc > 0.25 else (quarter, 4))
        s = sc * k                                    # screen px per level px
        # screen (0,0) -> level coords
        x0 = (GC[0] / k) - c[0] / s; y0 = (GC[1] / k) - c[1] / s
        box = (x0, y0, x0 + W / s, y0 + H / s)
        img = src.transform((W, H), Image.EXTENT, box, Image.BICUBIC, fillcolor=(0, 0, 0))
        prog = smooth((u - LAP0) / (LAP1 - LAP0)) if u > LAP0 else 0.0
        sun_xy = c + sc * (SUN - GC)
        if u > 0.4 and u < PUSH0 + 0.3:
            ov = Image.new('RGB', (W * 2, H * 2), (0, 0, 0)); d = ImageDraw.Draw(ov)
            th0 = math.atan2(SUN[1] - GC[1], SUN[0] - GC[0])
            n = max(2, int(360 * prog)) if prog > 0 else 0
            pts = [] if n else [(sun_xy[0] * 2, sun_xy[1] * 2)]
            for i in range(n + 1 if n else 0):
                th = th0 + 2 * math.pi * prog * i / n   # clockwise on screen (y down) = increasing angle
                p = c + sc * R_ORB * np.array([math.cos(th), math.sin(th)])
                pts.append((p[0] * 2, p[1] * 2))
            if prog > 0: d.line(pts, fill=(255, 190, 60), width=9, joint='curve')
            hx, hy = pts[-1]
            d.ellipse([hx - 16, hy - 16, hx + 16, hy + 16], fill=(255, 240, 200))
            ov = ov.resize((W, H), Image.LANCZOS)
            g = ov.filter(ImageFilter.GaussianBlur(10))
            arr = np.asarray(img, np.float32) + np.asarray(ov, np.float32) * 0.85 + np.asarray(g, np.float32) * 0.7
            img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
            head = [hx / 2, hy / 2]
        else:
            head = list(sun_xy)
        if u > PUSH0:
            kd = smooth((u - (PUSH0 + 0.5)) / (PUSH1 - PUSH0 - 0.5))
            yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
            d2 = ((xx - sun_xy[0]) ** 2 + (yy - sun_xy[1]) ** 2)
            glow = np.exp(-d2 / (2 * (38 + 30 * kd) ** 2))[..., None] * np.array([255, 238, 200], np.float32)
            core = np.exp(-d2 / (2 * 16.0 ** 2))[..., None] * np.array([255, 245, 225], np.float32)
            arr = np.asarray(img, np.float32) * (1 - 0.97 * kd) + (glow * 0.9 + core) * kd
            img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        img.save(os.path.join(a.out, f'f_{f:05d}.jpg'), quality=92)
        cam.append({'f': f, 'sun': [round(float(sun_xy[0]), 1), round(float(sun_xy[1]), 1)], 'centre': [round(float(c[0]), 1), round(float(c[1]), 1)],
                    'scale': round(sc, 5), 'lap': round(prog, 4), 'head': [round(float(head[0]), 1), round(float(head[1]), 1)]})
    if not a.frames:
        json.dump({'fps': FPS, 'frames': cam}, open(os.path.join(a.out, 'camera.json'), 'w'))
    else:
        for r in cam: print(r)


if __name__ == '__main__':
    main()
