# LV3 thumbnails: three concepts for YouTube Test & Compare, rendered free from our own engines.
# Run: PYTHONPATH=scripts python3 episodes/lv3/thumbs.py OUT_DIR [1,2,3] [--ss N]
import sys, os, math, ctypes, numpy as np, cv2, cairocffi as cairo
from longform.film import Film

F = Film('episodes/lv3/spec4.json'); P = F.plugins
W, H = P.W, P.H
BEBAS = 'Bebas Neue'


def big_text(c, s, x, y, size, col, align='l', stroke=None, glow=None):
    """Thumbnail text: a wide dark outline and soft shadow, so it reads at phone size on any background."""
    c.select_font_face(BEBAS, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
    xb, yb, ew, eh, _, _ = c.text_extents(s)
    x0 = x - xb if align == 'l' else (x - ew / 2 - xb if align == 'c' else x - ew - xb)
    sw = stroke or size * .085
    for k, a in ((3.2, .18), (2.0, .3)):                  # soft dark halo
        c.new_path(); c.move_to(x0, y); c.text_path(s); c.set_source_rgba(0, 0, 0, a); c.set_line_width(sw * k)
        c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
    c.new_path(); c.move_to(x0, y); c.text_path(s); c.set_source_rgba(0, 0, 0, .95); c.set_line_width(sw); c.stroke()
    c.new_path(); c.move_to(x0, y); c.text_path(s); c.set_source_rgb(*col); c.fill()
    return x0, ew


def fire_trail(c, x0, y0, x1, y1, w, a=1.0, hot=(1.0, .62, .22)):
    """A meteor trail from (x0, y0) (tail) to (x1, y1) (head): tapering, orange to white-hot at the head."""
    n = 40
    for i in range(n):
        u0, u1 = i / n, (i + 1) / n
        c.set_source_rgba(*[lerp_(h, 1.0, u1 ** 3) for h in hot], a * u1 ** 1.4 * .85)
        c.set_line_width(max(1.0, w * (.15 + .85 * u1))); c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.move_to(x0 + (x1 - x0) * u0, y0 + (y1 - y0) * u0); c.line_to(x0 + (x1 - x0) * u1, y0 + (y1 - y0) * u1); c.stroke()


def lerp_(a, b, u): return a + (b - a) * u


def grade(u8, sat=1.18, con=1.08):
    """Thumbnail punch: a little more saturation and contrast, applied once."""
    hsv = cv2.cvtColor(u8, cv2.COLOR_BGR2HSV).astype(np.float32); hsv[..., 1] = np.clip(hsv[..., 1] * sat, 0, 255)
    o = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
    o = (o - 128) * con + 128 + 4; return np.clip(o, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------ 1. "6 HITS": six burning rocks closing on our Moon
def thumb_six():
    cx, cy, R = 1300, 560, 520; lon0, lat0 = -176, -30
    bg = (P.stars() .astype(np.float32) * .8).astype(np.uint8)
    img = P.M.render(W, H, cx, cy, R, lon0, lat0, P.M.sun_phase(48, 18), gain=.95, bg=bg, tex=P.moon_no_basin())
    f = P.u2f(img)
    # one rock has already hit: white-hot flash and a fountain of molten debris on the right limb
    SITE = (-150.0, -14.0); sx, sy, _ = P.M.project(*SITE, cx, cy, R, lon0, lat0)
    nx, ny = sx - cx, sy - cy; nn = math.hypot(nx, ny); nx, ny = nx / nn, ny / nn
    f = P.TR.glow(f, sx, sy, 38, (1.0, .82, .55), 1.4)
    for k in range(2): f = P._spray(f, sx, sy, nx, ny, .32, n=7000, speed=900, spread=.5, seed=5 + k, size=2.0)
    f = P._spray(f, sx, sy, nx, ny, .32, n=3000, speed=330, spread=1.3, seed=9, size=1.6)
    # five more rocks closing in (x, y, radius in px); each flies straight at the Moon's centre
    pos = []
    for x, y, r in [(610, 215, 50), (290, 430, 30), (712, 700, 24), (1000, 75, 22), (1845, 95, 32)]:
        pos.append((x, y, r, math.atan2(y - cy, x - cx)))
    u8 = P.f2u(np.clip(f, 0, 1))

    def trails(c):
        for x, y, r, a in pos:
            L = r * 9; fire_trail(c, x + L * math.cos(a), y + L * math.sin(a), x, y, r * 1.6)
    u8 = P.draw(u8, trails); f = P.u2f(u8)
    for i, (x, y, r, a) in enumerate(pos):
        f = P.TR.glow(f, x, y, r * .9, (1.0, .5, .18), .55)
        f = P.globe(f, P.rock_tex(11 + i, (.5, .42, .36))[0], x, y, r, lon0=i * 50, sun=(math.cos(a + math.pi) * .7, math.sin(a + math.pi) * .7, .5),
                    amb=.05, lumpy=.18)
        f = P.TR.glow(f, x - r * .55 * math.cos(a), y - r * .55 * math.sin(a), r * .45, (1.0, .75, .45), .7)   # heat on the leading face
    u8 = grade(P.f2u(np.clip(f, 0, 1)))

    def text(c):
        x0, w0 = big_text(c, '6', 50, 1045, 470, (1.0, .62, .2))
        big_text(c, 'HITS', 330, 1045, 300, (1, 1, 1))
    return P.draw(u8, text)


# ------------------------------------------------------------------ 2. "IT HAPPENED ONCE": Theia meets the young Earth
def thumb_theia():
    s = [s for s in F.shots if s['spec'].get('fn') == 'theia3d'][0]
    t_hit = F.tl.at('W58:collision') - s['a']
    img = s['fn'](t_hit + .16, s['b'] - s['a'])
    # push in on the contact point
    z = 1.28; fx, fy = 900, 560
    img = cv2.warpAffine(img, np.float32([[z, 0, (1 - z) * fx], [0, z, (1 - z) * fy + 20]]), (W, H), flags=cv2.INTER_CUBIC)
    u8 = grade(img, 1.12, 1.06)

    def text(c):
        big_text(c, 'IT HAPPENED', W / 2, 205, 225, (1, 1, 1), align='c')
        big_text(c, 'ONCE', W / 2, 1040, 270, (1.0, .74, .3), align='c')
    return P.draw(u8, text)


def sys_render(C, moon, sun, spin, moon_r, ss=2):
    """tide3d engine (Earth with clouds, the Moon), like v3q3d._sys_render but with a chosen Moon size."""
    e, cl, lm, m = P._tide_tex(); f = np.ascontiguousarray(P._space() * .9, np.float32)
    sun = np.array(sun, float); sun /= np.linalg.norm(sun); S = P._TScene()
    S.cam[:] = C['cam']; S.fwd[:] = C['f']; S.right[:] = C['r']; S.up[:] = C['u']; S.fov = C['fov']
    S.sun[:] = sun; S.spin = spin; S.bulge[:] = (1, 0, 0); S.amp = 0; S.water_a = 0
    S.moon[:] = moon; S.moon_r = moon_r; S.moon_rot = math.atan2(moon[1], moon[0]); S.cloud_rot = .02; S.time = 1.0; S.glow_tip = 0; S.lead_axis[:] = (1, 0, 0)
    P._tlib.render(f.ctypes.data, W, H, ctypes.byref(S), e.ctypes.data, e.shape[1], e.shape[0], cl.ctypes.data, cl.shape[1], cl.shape[0],
                   lm.ctypes.data, lm.shape[1], lm.shape[0], m.ctypes.data, m.shape[1], m.shape[0], ss)
    return f


# ------------------------------------------------------------------ 3. "CLOSER? / OR GONE?": the two futures
def thumb_paths(ss=2):
    D = 4.3; phi = math.radians(25)
    moon = np.array([D * math.cos(phi), D * math.sin(phi), 0.0])
    C = P._look(np.array([5.6, -1.2, 2.6]), np.array([1.7, 1.5, 0.0]), 50)
    f = sys_render(C, moon, sun=(.55, -.75, .55), spin=1.4, moon_r=.5, ss=ss)
    e = P._proj(C, np.zeros(3)); er = abs(e[1] - P._proj(C, C['u'])[1])
    m = P._proj(C, moon); mr = abs(m[1] - P._proj(C, moon + C['u'] * .5)[1])
    # the rock arriving at the Moon's limb, white-hot
    hx, hy = m[0] + mr * .72, m[1] + mr * .55
    f = P.TR.glow(f, hx, hy, 8, (1.0, .7, .4), .9)
    f = P._bloom(f, thr=.92, k=.5)
    u8 = P.f2u(np.clip(f, 0, 1))

    def arrow(c, pts, col, w):
        c.new_path(); c.move_to(*pts[0]); c.curve_to(*pts[1], *pts[2], *pts[3])
        c.set_source_rgba(*col, .28); c.set_line_width(w * 3.2); c.set_line_cap(cairo.LINE_CAP_ROUND); c.stroke_preserve()
        c.set_source_rgba(0, 0, 0, .0); c.new_path(); c.move_to(*pts[0]); c.curve_to(*pts[1], *pts[2], *pts[3])
        c.set_source_rgb(*col); c.set_line_width(w); c.stroke()
        (x2, y2), (x3, y3) = pts[2], pts[3]; dx, dy = x3 - x2, y3 - y2; n = math.hypot(dx, dy); dx, dy = dx / n, dy / n; L = w * 4.2
        c.new_path(); c.move_to(x3 + dx * L * .9, y3 + dy * L * .9)
        c.line_to(x3 - dx * L * .3 - dy * L * .75, y3 - dy * L * .3 + dx * L * .75)
        c.line_to(x3 - dx * L * .3 + dy * L * .75, y3 - dy * L * .3 - dx * L * .75); c.close_path(); c.fill()

    def fn(c):
        fire_trail(c, W + 60, H + 140, hx + 6, hy + 5, 22)
        # back toward Earth (red) / away for good (blue)
        a0 = (m[0] - mr * .95, m[1] - mr * .3)
        arrow(c, [a0, (a0[0] - 260, a0[1] - 40), (e[0] + er + 260, e[1] + er * .55), (e[0] + er * 1.08, e[1] + er * .2)], (1.0, .3, .24), 16)
        b0 = (m[0] + mr * .2, m[1] - mr * 1.05)
        arrow(c, [b0, (b0[0] + 40, b0[1] - 260), (b0[0] + 260, 330), (W - 150, 150)], (.38, .72, 1.0), 16)
    u8 = grade(P.draw(u8, fn))

    def text(c):
        big_text(c, 'CLOSER?', 60, 1030, 230, (1.0, .38, .3))
        big_text(c, 'OR GONE?', 1360, 210, 200, (.55, .8, 1.0), align='r')
    return P.draw(u8, text)


if __name__ == '__main__':
    out = sys.argv[1]; which = sys.argv[2] if len(sys.argv) > 2 else '123'; os.makedirs(out, exist_ok=True)
    for k, (name, fn) in enumerate([('lv3-thumb-1-six-hits', thumb_six), ('lv3-thumb-2-it-happened-once', thumb_theia),
                                    ('lv3-thumb-3-closer-or-gone', thumb_paths)], 1):
        if str(k) not in which: continue
        im = fn()
        cv2.imwrite(f'{out}/{name}-1920.png', im)
        cv2.imwrite(f'{out}/{name}.jpg', cv2.resize(im, (1280, 720), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 92])
        cv2.imwrite(f'{out}/{name}-small.jpg', cv2.resize(im, (320, 180), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 90])
        print('wrote', name)
