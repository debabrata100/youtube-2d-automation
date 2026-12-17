"""LV3 launch Short B: "The Real Reason Our Moon Is Leaving". Vertical (1080x1920), ~32 s.
Narration: five pieces cut from the approved LV3 take (no new paid audio), see out/shortB/phrases.json + cuts.json.
Scenes: (1) Earth and Moon in space, the Moon drifting out; (2) the tide engine, re-shot vertically (v3.5 physics);
(3) the newborn Moon, ten times closer, a giant over the molten Earth, with today's Moon for scale; (4) a time-lapse
as it shrinks to today's Moon.
Usage (repo root, PYTHONPATH=scripts): python3 episodes/lv3/shortB.py stills OUT t1,t2 [ss] | frames OUT A B"""
import os, sys, math, json, re, numpy as np, cv2, cairocffi as cairo
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, HERE)
from longform import api as A
SPEC = json.load(open(os.path.join(HERE, 'spec4.json')))
W, H, FPS = 1080, 1920, 30
A.configure(W, H, FPS, [os.path.join(ROOT, p) for p in SPEC['assets']], None, None)
from longform.film import load_module
P = load_module(os.path.join(HERE, 'plugins.py'), 'lv3_plugins_vertical_b')
import cut_phrases as CP
P.TR.W, P.TR.H = W, H                                      # terrain's helpers keep their own frame size
eio, eo, lerp, ramp = P.eio, P.eo, P.lerp, P.ramp
BEBAS = 'Bebas Neue'; GOLD = (1.0, .78, .38); WHITE = (1, 1, 1); BLUE = (.45, .75, 1.0); EMBER = (1.0, .55, .25)

OUT = os.path.join(ROOT, 'out', 'shortB')
STARTS = [0.0, 2.25, 9.35, 19.55, 29.3]          # where each narration piece starts in the Short
CUTS = json.load(open(os.path.join(OUT, 'cuts.json')))
D = round(STARTS[-1] + CUTS[-1]['dur'] + .55, 2)

# ---------------------------------------------------------------- word times (from the take's alignment)
_text, _st, _en, _raw, _r = CP.load()
WORDS = []                                        # (t, word, piece)
for pi, (c, t0) in enumerate(zip(CUTS, STARTS)):
    k = _text.find(c['phrase'])
    for m in re.finditer(r"[\w'’,.:-]+", c['phrase']):
        WORDS.append((t0 + max(0.0, _st[k + m.start()] - c['t_in']), m.group(0), pi))


def wt(word, piece, nth=0):
    hits = [w for w in WORDS if w[2] == piece and w[1].strip(',.:').lower() == word.lower()]
    return hits[nth][0]


T_FOUR, T_NAILS = wt('four', 1), wt('fingernails', 1)
T_TIDES, T_SPIN, T_TUG = wt('tides', 2), wt('spin', 2), wt('tugging', 2)
T_NEWBORN, T_TEN, T_GIANT = wt('newborn', 3), wt('ten', 3), wt('giant', 3)
T_EVER = wt('leaving', 4)
SC = [0.0, STARTS[2] - .35, STARTS[3] - .25, STARTS[4] - .1, D]       # scene boundaries


# ---------------------------------------------------------------- captions: 1-3 words, as they are spoken
def chunks():
    out = []
    for pi in range(len(CUTS)):
        ws = [w for w in WORDS if w[2] == pi]; cur = []
        for w in ws:
            cur.append(w)
            if len(cur) == 3 or re.search(r'[,.:]$', w[1]) or (len(cur) == 2 and len(''.join(x[1] for x in cur)) > 14):
                out.append(cur); cur = []
        if cur: out.append(cur)
    res = []
    for i, ch in enumerate(out):
        a = ch[0][0] - .04
        nxt = out[i + 1][0][0] - .04 if i + 1 < len(out) else D
        pend = STARTS[ch[0][2]] + CUTS[ch[0][2]]['dur'] + .15
        res.append((a, min(nxt, pend), ' '.join(w[1].strip(',.:') for w in ch).upper()))
    return res


CAP = chunks()
KEYS = ('LEAVING', 'FOUR', 'CENTIMETRES', 'FINGERNAILS', 'TIDES', 'SPIN', 'AHEAD', 'WIDER', 'ORBIT', 'NEWBORN', 'TEN', 'GIANT', 'EVER')


def outline_text(c, s, x, y, size, col, a=1.0, align='c', keys=(), keycol=GOLD, font=BEBAS):
    if a <= 0: return
    c.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
    xb, _, ew, _, _, _ = c.text_extents(s)
    x0 = x - ew / 2 - xb if align == 'c' else (x if align == 'l' else x - ew - xb)
    sw = size * .1
    for k, al in ((3.0, .16), (1.9, .3)):
        c.new_path(); c.move_to(x0, y); c.text_path(s); c.set_source_rgba(0, 0, 0, al * a); c.set_line_width(sw * k)
        c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
    c.new_path(); c.move_to(x0, y); c.text_path(s); c.set_source_rgba(0, 0, 0, .92 * a); c.set_line_width(sw); c.stroke()
    xx = x0; parts = s.split(' ')
    for wi, word in enumerate(parts):
        part = word + (' ' if wi < len(parts) - 1 else '')
        c.new_path(); c.move_to(xx, y); c.set_source_rgba(*(keycol if any(word.startswith(k) for k in keys) else col), a); c.show_text(part)
        xx += c.text_extents(part)[4]


# ---------------------------------------------------------------- scene 1: the Moon drifting away (tide3d engine, no water)
import ctypes


def sys_render(C, moon, sun, spin, moon_r=.27, ss=2, t=0.0):
    e, cl, lm, m = P._tide_tex(); f = np.ascontiguousarray(P._space() * .9, np.float32)
    sun = np.array(sun, float); sun /= np.linalg.norm(sun); S = P._TScene()
    S.cam[:] = C['cam']; S.fwd[:] = C['f']; S.right[:] = C['r']; S.up[:] = C['u']; S.fov = C['fov']
    S.sun[:] = sun; S.spin = spin; S.bulge[:] = (1, 0, 0); S.amp = 0; S.water_a = 0
    S.moon[:] = moon; S.moon_r = moon_r; S.moon_rot = math.atan2(moon[1], moon[0]); S.cloud_rot = t * .02; S.time = t; S.glow_tip = 0
    S.lead_axis[:] = (1, 0, 0)
    P._tlib.render(f.ctypes.data, W, H, ctypes.byref(S), e.ctypes.data, e.shape[1], e.shape[0], cl.ctypes.data, cl.shape[1], cl.shape[0],
                   lm.ctypes.data, lm.shape[1], lm.shape[0], m.ctypes.data, m.shape[1], m.shape[0], ss)
    return f


def scene_drift(t, ss=2):
    d = SC[1]; u = t / d
    Dm = 4.3 + 1.1 * eio(u * .95)                        # exaggerated drift (labelled)
    phi = math.radians(8) - math.radians(1.1) * t
    moon = np.array([Dm * math.cos(phi), Dm * math.sin(phi), 0.0])
    cam = np.array([-3.0, .35, 3.0]) + np.array([-.25, -.05, .15]) * eio(u)        # over the Earth, the Moon up the screen
    C = P._look(cam, np.array([1.4, .3, .2]), 55)
    f = sys_render(C, moon, sun=(-.55, -.45, .7), spin=.4 + t * .35, moon_r=.32, ss=ss, t=t)
    f = P._bloom(f, thr=.9, k=.45)
    u8 = P.f2u(np.clip(f, 0, 1))
    qe, qm = P._proj(C, np.zeros(3)), P._proj(C, moon)

    def fn(c):
        if qe and qm:                                      # the Earth-Moon line, lengthening
            a = ramp(t, .5, 1.0)
            P._poly3d(c, C, [moon * s for s in np.linspace(.24, .93, 50)], WHITE, .55 * a, 2.5, [8, 10])
            mid = P._proj(C, moon * .62)
            if mid:
                km = 384400 + 0.038 * 1e-3 * 0                 # label only; the drift itself is exaggerated on screen
                outline_text(c, '384,400 KM', mid[0] + 26, mid[1] + 8, 46, WHITE, a, align='l')
        a = ramp(t, T_FOUR - .1, T_FOUR + .2)
        if a > 0 and qm:
            outline_text(c, '+3.8 CM', qm[0] + 70, qm[1] - 8, 96, GOLD, a, align='l')
            outline_text(c, 'EVERY YEAR', qm[0] + 74, qm[1] + 48, 46, WHITE, a, align='l')
    return P.draw(u8, fn)


# ---------------------------------------------------------------- scene 2: the tides (v3.5 tide engine, vertical camera)
def _tide_cam_v(t, d):
    """Start low and close over the tide; rise behind the Earth so the Moon sits straight up the screen (fixed direction,
    so the Moon visibly moves along its orbit and out)."""
    st = P._tide_state(.75 * d, T_SPIN - SC[1] + .1, T_TUG - SC[1], d); uf = st['moon'] / np.linalg.norm(st['moon'])
    end_cam = -uf * 3.2 + np.array([0, 0, 3.2]); end_tgt = uf * 1.5 + np.array([0, 0, .2])
    u = eio(t / (.48 * d)); w = eio((t - .48 * d) / (.52 * d))
    cam = lerp(np.array([-1.0, -2.55, 1.0]), end_cam, u) - uf * .35 * w
    tgt = lerp(np.array([.9, .25, .05]), end_tgt, u)
    return P._look(cam, tgt, lerp(50, 55, u))


P._tide_cam = _tide_cam_v                                  # tide3d looks this name up at call time
_txt0 = P.txt
def _txt_big(c, s, x, y, size, *a, **k): return _txt0(c, s, x, y, size * 1.55, *a, **k)


def scene_tides_labels_big(fn):
    def g(*a, **k):
        P.txt = _txt_big
        try: return fn(*a, **k)
        finally: P.txt = _txt0
    return g


@scene_tides_labels_big
def scene_tides(t):
    d = SC[2] - SC[1]; t0 = SC[1]
    return P.tide3d(t, d, t_reason=T_TIDES - t0, t_spin=T_SPIN - t0 + .1, t_tug=T_TUG - t0)


# ---------------------------------------------------------------- scenes 3 + 4: the newborn Moon, then today's
def _landscape(c, t, heat):
    gy = 1430; rng = np.random.default_rng(4)
    c.new_path(); c.move_to(0, H); c.line_to(0, gy)
    for x in range(0, W + 40, 30): c.line_to(x, gy - 60 * math.sin(x / 190) - 28 * math.sin(x / 61 + 1) - rng.uniform(0, 16))
    c.line_to(W, H); c.close_path(); c.set_source_rgb(.035, .03, .03); c.fill()
    for _ in range(12):
        x = rng.uniform(0, W); y = rng.uniform(gy + 40, H - 30); c.new_path(); c.move_to(x, y)
        for _ in range(4): x += rng.uniform(25, 80); y += rng.uniform(-12, 12); c.line_to(x, y)
        c.set_line_width(rng.uniform(1.5, 3.5)); c.set_source_rgba(1, .45 + rng.uniform(0, .25), .1, heat * (.6 + .35 * math.sin(t * 4 + x))); c.stroke()
    er = np.random.default_rng(12)
    for _ in range(70):
        x0 = er.uniform(0, W); sp = er.uniform(60, 200); ph = er.uniform(0, 3)
        y = H - ((t + ph) * sp) % (H - 300); x = x0 + 20 * math.sin(t * 2 + ph * 3)
        c.new_path(); c.set_source_rgba(1, .55, .15, heat * .7 * (y / H)); c.arc(x, y, er.uniform(1.2, 3), 0, 2 * math.pi); c.fill()


def scene_newborn(t_abs, ss=2):
    """t_abs: Short time. Scene 3 holds the giant; scene 4 (from SC[3]) shrinks it to today's Moon as the sky cools."""
    lap = eio((t_abs - (SC[3] + .25)) / (D - SC[3] - .6))          # 0 -> 1: 4.5 billion years -> today
    heat = 1 - lap
    yy = np.arange(H, dtype=np.float32)[:, None, None]
    sky_hot = np.clip((yy - 500) / 1000, 0, 1) ** 1.6 * np.array((.38, .13, .05), np.float32)[None]
    sky_now = np.clip((yy - 700) / 900, 0, 1) ** 1.8 * np.array((.05, .08, .16), np.float32)[None]
    f = P.u2f(P.stars(9)) * (.6 + .3 * lap) + sky_hot * heat * (.85 + .15 * math.sin(t_abs * 5)) + sky_now * lap
    t3 = t_abs - SC[2]
    R_big = lerp(380, 410, eio(t3 / (SC[3] - SC[2])))
    mR = R_big * (1 - lap) + 38 * lap                               # ten times closer = ten times wider in the sky
    mx, my = lerp(W / 2, 700, lap), lerp(760, 520, lap)
    alb, em = P.magma_tex(31, 'theia')
    if lap < .999:
        f = P.globe(f, alb * .75 + .08, mx, my, mR, lon0=t_abs * 14, sun=(-.75, .25, .6), amb=.04, emis=em, emis_k=(.9 + .2 * math.sin(t_abs * 3)) * heat, soft=.06)
    if lap > .001:                                                 # today's grey Moon fades in as it cools
        tm = P.M.render(W, H, mx, my, mR, 0, 0, P.M.sun_phase(25), gain=1.25, bg=None)
        m = np.zeros((H, W), np.float32); cv2.circle(m, (int(mx), int(my)), int(mR), 1.0, -1, cv2.LINE_AA)
        f = f * (1 - (m * lap)[..., None]) + P.u2f(tm) * (m * lap)[..., None]
    f = P.TR.glow(f, mx, my, mR * 1.15, (1.0, .45, .2), .2 * heat)
    u8 = P.f2u(np.clip(f, 0, 1))

    def fn(c):
        _landscape(c, t_abs, heat)
        # today's Moon, for scale, beside the giant (scene 3)
        a = ramp(t_abs, T_TEN - .1, T_TEN + .3) * (1 - ramp(t_abs, SC[3] - .25, SC[3]))
        if a > 0:
            tx, ty, tr = 900, 1230, 38
            c.new_path(); c.set_source_rgba(.85, .87, .9, .9 * a); c.arc(tx, ty, tr, 0, 2 * math.pi); c.fill()
            outline_text(c, 'TODAY', tx, ty + tr + 44, 40, WHITE, a)
            outline_text(c, '10× CLOSER', W / 2, 300, 110, GOLD, a)
            outline_text(c, '10× WIDER IN THE SKY', W / 2, 368, 48, WHITE, a)
        a = ramp(t_abs, SC[2] + .15, SC[2] + .5) * (1 - ramp(t_abs, T_TEN - .3, T_TEN))
        outline_text(c, '4.5 BILLION YEARS AGO', W / 2, 300, 72, GOLD, a)
        if lap > 0:                                                # the time-lapse clock
            a = ramp(t_abs, SC[3], SC[3] + .25)
            yrs = 4.5 * (1 - lap)
            outline_text(c, f'{yrs:.1f} BILLION YEARS AGO' if yrs > .05 else 'TODAY', W / 2, 300, 72, GOLD, a)
    return P.draw(u8, fn)


def picture(t, ss=2):
    if t < SC[1]: return scene_drift(t, ss)
    if t < SC[2]: return scene_tides(t - SC[1])
    return scene_newborn(t, ss)


def overlay(img, t):
    def fn(c):
        a = 1 - ramp(t, STARTS[1] - .1, STARTS[1] + .2)             # the open question, readable at frame 0
        if a > 0:
            c.new_path(); c.set_source_rgba(.02, .02, .05, .62 * a); x0, y0, w, h, r = 60, 150, W - 120, 150, 34
            c.arc(x0 + r, y0 + r, r, math.pi, 1.5 * math.pi); c.arc(x0 + w - r, y0 + r, r, 1.5 * math.pi, 2 * math.pi)
            c.arc(x0 + w - r, y0 + h - r, r, 0, .5 * math.pi); c.arc(x0 + r, y0 + h - r, r, .5 * math.pi, math.pi); c.close_path(); c.fill()
            outline_text(c, 'WHY IS OUR MOON LEAVING?', W / 2, 258, 96, WHITE, a, keys=('LEAVING',))
        # "WHY?" beat in the pause before the answer
        a = ramp(t, STARTS[1] + CUTS[1]['dur'] + .02, STARTS[1] + CUTS[1]['dur'] + .12) * (1 - ramp(t, STARTS[2] + .05, STARTS[2] + .2))
        outline_text(c, 'WHY?', W / 2, 1520, 190, GOLD, a)
        tag = ('ILLUSTRATION · DRIFT EXAGGERATED' if t < SC[1] else 'ILLUSTRATION · TIDE HEIGHT, LAG ANGLE AND DISTANCES EXAGGERATED' if t < SC[2]
               else 'ILLUSTRATION · THE YOUNG EARTH AND MOON')
        outline_text(c, tag, 50, 96, 27, (.85, .85, .9), .85 * ramp(t, 2.0, 2.4), align='l', font='Oswald')
        for a0, b0, s in CAP:
            if a0 <= t < b0:
                k = 1 + .12 * (1 - eo((t - a0) / .12))
                size = (118 if len(s) <= 10 else 96 if len(s) <= 16 else 80) * k
                outline_text(c, s, W / 2, 1520, size, WHITE, ramp(t, a0, a0 + .05), keys=KEYS)
    return P.draw(img, fn)


def frame(t, ss=2):
    return overlay(picture(t, ss), t)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'info':
        print('D', D, 'SC', [round(x, 2) for x in SC]); print('anchors', T_FOUR, T_NAILS, T_TIDES, T_SPIN, T_TUG, T_NEWBORN, T_TEN, T_GIANT, T_EVER)
        for a, b, s in CAP: print(f'{a:6.2f} {b:6.2f} {s}')
    elif cmd == 'stills':
        out = sys.argv[2]; os.makedirs(out, exist_ok=True); ss = int(sys.argv[4]) if len(sys.argv) > 4 else 2
        for x in sys.argv[3].split(','):
            cv2.imwrite(f'{out}/b_{float(x):05.2f}.jpg', frame(float(x), ss), [cv2.IMWRITE_JPEG_QUALITY, 92])
    elif cmd == 'frames':
        out = sys.argv[2]; os.makedirs(out, exist_ok=True); a, b = int(sys.argv[3]), int(sys.argv[4])
        for i in range(a, b):
            p = f'{out}/f_{i:05d}.jpg'
            if os.path.exists(p): continue
            cv2.imwrite(p + '.tmp.jpg', frame(i / FPS, 2), [cv2.IMWRITE_JPEG_QUALITY, 95]); os.replace(p + '.tmp.jpg', p)
        print('frames done', a, b)
