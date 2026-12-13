"""Scene 1 of long video 2: one step onto a streak of light. A thin white-blue path runs to the horizon in perspective;
a glowing footprint lands on it with a flash and a ripple, and the stars start to stream past (the speed to come).
Abstract on purpose: a footprint in light, not a drawn foot.

  frame(t) -> BGR uint8 1920x1080; t in seconds, impact at T_STEP.
CLI: python3 scripts/relativity/footstep.py OUT.jpg t1,t2,...  (contact sheet)
"""
import sys, math, functools, numpy as np, cv2, cairocffi as cairo

W, H = 1920, 1080
T_STEP = 0.9
VX, VY = W * 0.5, H * 0.40            # vanishing point
FY = H * 0.80                          # footprint centre (screen y)


def ease(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)


@functools.lru_cache(1)
def stars(seed=5):
    rng = np.random.default_rng(seed); n = 900
    ang = rng.uniform(0, 2 * math.pi, n); rad = rng.uniform(0.05, 1.2, n) ** 0.8; b = rng.power(5, n)
    return ang, rad, b


def surf():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); return s, cairo.Context(s)


def to_np(s):
    return np.ndarray((H, W, 4), np.uint8, s.get_data())[..., :3].astype(np.float32)


def footprint(c, x, y, sc):
    """Right footprint outline in path space (ellipse heel + ball, five toes), squashed by perspective."""
    c.save(); c.translate(x, y); c.scale(sc, sc * 0.42)
    def ell(px, py, rx, ry, rot=0):
        c.save(); c.translate(px, py); c.rotate(rot); c.scale(rx, ry); c.arc(0, 0, 1, 0, 2 * math.pi); c.restore()
    c.new_path(); ell(0, 70, 34, 42); c.fill()                       # heel
    c.new_path(); ell(6, 0, 30, 50, 0.08); c.fill()                   # arch (narrow)
    c.new_path(); ell(12, -62, 44, 40, 0.1); c.fill()                 # ball
    for i, (px, py, r) in enumerate([(-22, -118, 15), (2, -126, 11.5), (21, -122, 10.5), (37, -112, 9.5), (50, -97, 8.5)]):
        c.new_path(); ell(px, py, r, r * 1.2); c.fill()
    c.restore()


def frame(t):
    img = np.zeros((H, W, 3), np.float32)
    # stars: still before the step, then streaming outward from the vanishing point
    ang, rad, b = stars(); s, c = surf(); c.set_line_cap(cairo.LINE_CAP_ROUND)
    v = ease((t - T_STEP) / 3.0) * 0.05
    R = max(W, H) * 0.75
    for a, r, bb in zip(ang, rad, b):
        r1 = r * (1 + v * 2.2 * r); r0 = r
        x0, y0 = VX + math.cos(a) * r0 * R, VY + math.sin(a) * r0 * R * 0.75
        x1, y1 = VX + math.cos(a) * r1 * R, VY + math.sin(a) * r1 * R * 0.75
        c.set_source_rgba(0.75, 0.85, 1.0, 0.18 + 0.55 * bb); c.set_line_width(1.1 + 1.6 * bb)
        c.move_to(x0, y0); c.line_to(x1 + 0.01, y1); c.stroke()
    img += to_np(s)
    # the path: a thin wedge of light from the bottom to the vanishing point, drawn in from the far end
    s, c = surf(); grow = ease(t / 0.7)
    yb = H + 20; half_b = 62; yt = VY + (yb - VY) * (1 - grow)
    half_t = half_b * (yt - VY) / (yb - VY)
    g = cairo.LinearGradient(0, VY, 0, yb); g.add_color_stop_rgba(0, 0.6, 0.8, 1, 0.0); g.add_color_stop_rgba(0.25, 0.7, 0.85, 1, 0.30); g.add_color_stop_rgba(1, 0.8, 0.9, 1, 0.50)
    c.set_source(g); c.move_to(VX - half_t, yt); c.line_to(VX + half_t, yt); c.line_to(VX + half_b, yb); c.line_to(VX - half_b, yb); c.close_path(); c.fill()
    path = to_np(s)
    core = cv2.GaussianBlur(path, (0, 0), 1.2)
    glow = cv2.resize(cv2.GaussianBlur(cv2.resize(path, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 8), (W, H))
    img += core * 0.5 + glow * 0.9
    # impact
    k = t - T_STEP
    if k > -0.15:
        land = ease((k + 0.15) / 0.15)
        s, c = surf(); c.set_source_rgba(1, 1, 1, 1); footprint(c, VX + 6, FY, 1.45); fp = to_np(s)
        flash = math.exp(-max(k, 0) * 3.0) if k > 0 else 0
        fpcol = np.array([0.62, 0.86, 1.0], np.float32)                     # BGR: warm gold-white print
        print_glow = cv2.resize(cv2.GaussianBlur(cv2.resize(fp, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 4), (W, H))
        img = img * (1 - fp / 255 * 0.8 * land) + (fp * (0.85 + 0.6 * flash) * fpcol + print_glow * (0.7 + 2.5 * flash) * np.array([0.35, 0.7, 1.0], np.float32)) * land
        if k > 0:                                                            # ripple rings racing along the path
            s, c = surf()
            for j in range(3):
                kk = k - j * 0.18
                if kk <= 0: continue
                rr = 60 + 1400 * (1 - math.exp(-kk * 1.6)); a = math.exp(-kk * 1.4) * (0.9 - 0.25 * j)
                c.save(); c.translate(VX, FY); c.scale(1, 0.30); c.arc(0, 0, rr, 0, 2 * math.pi); c.restore()
                c.set_source_rgba(0.75, 0.9, 1.0, max(a, 0)); c.set_line_width(3.0); c.stroke()
            rip = to_np(s); img += rip + cv2.resize(cv2.GaussianBlur(cv2.resize(rip, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 3), (W, H)) * 1.2
            yy, xx = np.ogrid[:H, :W]; bloom = np.exp(-((xx - VX) ** 2 / (2 * 260 ** 2) + (yy - FY) ** 2 / (2 * 110 ** 2))).astype(np.float32)
            img += (flash * 140 * bloom)[..., None] * np.array([0.6, 0.85, 1.0], np.float32)   # brief warm bloom at the footfall
    img = img / 255; img = img / (1 + img * 0.35) * 1.35
    return (np.clip(img, 0, 1) ** (1 / 1.1) * 255).astype(np.uint8)


if __name__ == '__main__':
    out = sys.argv[1]; ts = [float(x) for x in sys.argv[2].split(',')]
    ims = [cv2.resize(frame(t), (960, 540)) for t in ts]
    for im, t in zip(ims, ts): cv2.putText(im, f't={t:.2f}s', (16, 520), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 215, 255), 2, cv2.LINE_AA)
    rows = [np.hstack(ims[i:i + 2]) for i in range(0, len(ims), 2)]
    cv2.imwrite(out, np.vstack(rows))
