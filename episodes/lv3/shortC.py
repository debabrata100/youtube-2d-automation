"""LV3 launch Short C: "This Rock Moved Our Whole Moon". Vertical (1080x1920), ~25 s.
Narration: four pieces cut from the approved LV3 take (out/shortC/phrases.json, cuts.json). Scenes: (1) NASA's real 2013
flash film above our globe with the site ringed; (2) LRO's real before/after photos, stacked; (3) the powers-of-ten dive
to one atom (zoom_nudge, limb moved for a tall frame); (4) NASA's 300 measured flash positions popping onto the Moon.
Usage (repo root, PYTHONPATH=scripts): python3 episodes/lv3/shortC.py info | stills OUT t1,t2 [ss] | frames OUT A B"""
import os, sys, math, json, re, numpy as np, cv2, cairocffi as cairo
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, HERE)
from longform import api as A
SPEC = json.load(open(os.path.join(HERE, 'spec4.json')))
W, H, FPS = 1080, 1920, 30
A.configure(W, H, FPS, [os.path.join(ROOT, p) for p in SPEC['assets']], None, None)
from longform.film import load_module
P = load_module(os.path.join(HERE, 'plugins.py'), 'lv3_plugins_vertical_c')
P.TR.W, P.TR.H = W, H
P.ZN_LX = 600.0                                    # zoom_nudge: the Moon's limb inside a tall frame
import cut_phrases as CP
eio, eo, lerp, ramp = P.eio, P.eo, P.lerp, P.ramp
BEBAS = 'Bebas Neue'; GOLD = (1.0, .78, .38); WHITE = (1, 1, 1); BLUE = (.45, .75, 1.0)

OUT = os.path.join(ROOT, 'out', 'shortC')
CUTS = json.load(open(os.path.join(OUT, 'cuts.json')))
STARTS = [0.0, 7.05, 12.55, 17.95]          # v1.1: 0.25 s less silence before "By how much?"
D = round(STARTS[-1] + CUTS[-1]['dur'] + .5, 2)
SC = [0.0, STARTS[1] - .15, STARTS[2] - .2, STARTS[3] - .15, D]

_text, _st, _en, _raw, _r = CP.load()
WORDS = []
for pi, (c, t0) in enumerate(zip(CUTS, STARTS)):
    k = _text.find(c['phrase'])
    for m in re.finditer(r"[\w'’,.:?-]+", c['phrase']):
        WORDS.append((t0 + max(0.0, _st[k + m.start()] - c['t_in']), m.group(0), pi))


def wt(word, piece, nth=0):
    return [w for w in WORDS if w[2] == piece and w[1].strip(',.:?').lower() == word.lower()][nth][0]


T_BY, T_ATOM, T_SO = wt('By', 2), wt('atom', 2), wt('So', 2)
T_EIGHTEEN = wt('eighteen', 1)


def chunks():
    out = []
    for pi in range(len(CUTS)):
        cur = []
        for w in [w for w in WORDS if w[2] == pi]:
            cur.append(w)
            if len(cur) == 3 or re.search(r'[,.:?]$', w[1]) or (len(cur) == 2 and len(''.join(x[1] for x in cur)) > 14):
                out.append(cur); cur = []
        if cur: out.append(cur)
    res = []
    for i, ch in enumerate(out):
        nxt = out[i + 1][0][0] - .04 if i + 1 < len(out) else D
        pend = STARTS[ch[0][2]] + CUTS[ch[0][2]]['dur'] + .15
        res.append((ch[0][0] - .04, min(nxt, pend), ' '.join(w[1].strip(',.:') for w in ch).upper()))
    return res


CAP = chunks()
KEYS = ('REAL', 'WHOLE', 'EIGHTEEN', 'ATOM', 'MUCH?', 'THREE', 'HUNDRED', 'DRIFTING', 'NOT')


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


# ---------------------------------------------------------------- scene 1: NASA's real film + our globe
def scene_flash(t):
    cx, cy, R = 540, 1270, 330
    lon = -16 + 1.6 * t                                         # the globe turns slowly (motion from frame 0)
    img = P.M.render(W, H, cx, cy, R, lon, 8, P.M.sun_phase(12, 0), earthshine=.05, gain=1.12, bg=P.stars())
    x, y, _ = P.M.project(*P.FLASH_SITE, cx, cy, R, lon, 8)
    pulse = .5 + .5 * math.sin(t * 6)
    img = P.add_glow(img, x, y, 6 + 3 * pulse, (255, 252, 240), .9)
    fr = P.tel_frames(); X0, Y0, iw, ih = 40, 380, 1000, 562
    vt = .58 + t / 3; i = min(int(vt * 10), len(fr) - 1)           # the flash peaks ~0.3 s in, then fades: motion from frame 0
    ins = cv2.resize(fr[i], (iw, ih), interpolation=cv2.INTER_CUBIC)
    fx, fy = (P.FLASH_XY[0] - P.TEL[0]) / (P.TEL[2] - P.TEL[0]) * iw, (P.FLASH_XY[1] - P.TEL[1]) / (P.TEL[3] - P.TEL[1]) * ih
    br = max(0.0, min(1.0, (vt - .55) / .05)) * (1 if vt < 1.45 else max(0.0, 1 - (vt - 1.45) / 1.2))
    ins = P.add_glow(ins, fx, fy, 9, (255, 252, 240), .8 * br)
    z = 1 + .06 * t / 7; ins = cv2.warpAffine(ins, np.float32([[z, 0, (1 - z) * fx], [0, z, (1 - z) * fy]]), (iw, ih), flags=cv2.INTER_LINEAR)
    img[Y0:Y0 + ih, X0:X0 + iw] = ins

    def fn(c):
        c.set_source_rgba(1, .84, .59, 1); c.set_line_width(3); c.rectangle(X0 - 2, Y0 - 2, iw + 4, ih + 4); c.stroke()
        outline_text(c, 'REAL NASA FOOTAGE · 17 MARCH 2013', X0, Y0 + ih + 46, 40, WHITE, ramp(t, .8, 1.1), align='l')
        outline_text(c, 'TELESCOPE VIEW · SLOWED 3×', X0, Y0 + ih + 88, 30, GOLD, ramp(t, .8, 1.1), align='l', font='Oswald')
        P.ring(c, x, y, 40 + 8 * pulse, ramp(t, 1.4, 1.8), lw=5)
        c.set_source_rgba(1, .84, .59, .6 * ramp(t, 1.6, 2.0)); c.set_line_width(2); c.set_dash([6, 8])
        c.move_to(X0 + fx, Y0 + ih + 2); c.line_to(x, y - 46); c.stroke(); c.set_dash([])
    out = P.draw(img, fn)
    z = 1 + .07 * t / 6.9                                       # slow push-in toward the flash site
    return cv2.warpAffine(out, np.float32([[z, 0, (1 - z) * x], [0, z, (1 - z) * (y - 200)]]), (W, H), flags=cv2.INTER_LINEAR)


# ---------------------------------------------------------------- scene 2: LRO before / after, stacked
def _lro(name):
    return cv2.imread(P.asset_path(name))


def scene_lro(t, d):
    a, b = _lro('March_17_crater_before.png'), _lro('March_17_crater_after.png')
    f = np.zeros((H, W, 3), np.uint8); S_ = 680; X0 = (W - S_) // 2; Y1, Y2 = 250, 1000
    z = 1 + .12 * eio(t / d)
    for im, y0 in ((a, Y1), (b, Y2)):
        h, w = im.shape[:2]; M_ = np.float32([[S_ / w * z, 0, S_ / 2 * (1 - z)], [0, S_ / h * z, S_ / 2 * (1 - z)]])
        f[y0:y0 + S_, X0:X0 + S_] = cv2.warpAffine(im, M_, (S_, S_), flags=cv2.INTER_CUBIC)

    def fn(c):
        c.set_source_rgba(1, 1, 1, .8); c.set_line_width(2)
        for y0 in (Y1, Y2): c.rectangle(X0 - 1, y0 - 1, S_ + 2, S_ + 2); c.stroke()
        outline_text(c, 'BEFORE · 2012', X0, Y1 - 24, 48, WHITE, 1, align='l')
        outline_text(c, 'AFTER · 2013', X0, Y2 - 24, 48, GOLD, ramp(t, .3, .6), align='l')
        a2 = ramp(t, T_EIGHTEEN - SC[1] - .2, T_EIGHTEEN - SC[1] + .2)
        P.ring(c, X0 + S_ / 2, Y2 + S_ / 2, 70 * z, a2, prog=eo((t - (T_EIGHTEEN - SC[1] - .2)) / .5), col=GOLD, lw=5)
        outline_text(c, 'A NEW CRATER · 18 M', X0 + S_ / 2, Y2 + S_ / 2 - 100 * z, 56, GOLD, a2)
        outline_text(c, "REAL PHOTOS · NASA'S LUNAR RECONNAISSANCE ORBITER", W / 2, 1900, 24, (.85, .85, .9), .8, font='Oswald')
    return P.draw(f, fn)


# ---------------------------------------------------------------- scene 4: the 300 measured flashes
def scene_map(t, d):
    fl = P.flash_list(); n = len(fl); tpop, tend = .3, d * .8
    cx, cy, R = 540, 1060, 470
    img = P.M.render(W, H, cx, cy, R, 0, 0, P.M.sun_phase(0), earthshine=0, gain=.72, bg=P.stars())
    img = (img.astype(np.float32) * .8).astype(np.uint8)
    k = int(n * min(max((t - tpop) / (tend - tpop), 0), 1) ** 1.25)
    ov = np.zeros((H, W, 3), np.float32)
    for i, r in enumerate(fl[:k]):
        x, y, vis = P.M.project(r['lon'], r['lat'], cx, cy, R)
        cv2.circle(ov, (int(x), int(y)), 4, (180, 225, 255), -1, cv2.LINE_AA)
        if i >= k - 6: ov = P.TR.glow(ov, x, y, 6, (.85, .95, 1.0), .6)
    img = cv2.add(img, np.clip(ov, 0, 255).astype(np.uint8))
    img = cv2.warpAffine(img, np.float32([[1 + .05 * t / d, 0, -.05 * t / d * cx], [0, 1 + .05 * t / d, -.05 * t / d * cy]]), (W, H))
    yr = fl[min(max(k - 1, 0), n - 1)]['date'][:4] if k else '2005'

    def fn(c):
        outline_text(c, f'{k}', W / 2, 400, 190, GOLD)
        outline_text(c, 'IMPACT FLASHES FILMED', W / 2, 462, 50, WHITE)
        outline_text(c, f'2005 – {yr}', W / 2, 512, 40, (.85, .85, .9), font='Oswald')
        outline_text(c, "REAL POSITIONS · NASA'S LUNAR IMPACT MONITORING", W / 2, 1900, 24, (.85, .85, .9), .8, font='Oswald')
    return P.draw(img, fn)


_txt0 = P.txt


def _zoom_big(*a, **k):
    """zoom_nudge with phone-size labels."""
    P.txt = lambda c, s, x, y, size, *aa, **kk: _txt0(c, s, x, y, size * 1.5, *aa, **kk)
    try: return P.zoom_nudge(*a, **k)
    finally: P.txt = _txt0


def picture(t):
    if t < SC[1]: return scene_flash(t)
    if t < SC[2]: return scene_lro(t - SC[1], SC[2] - SC[1])
    if t < SC[3]:
        t0 = SC[2]; return _zoom_big(t - t0, SC[3] - t0, mode='atom', t_by=T_BY - t0, t_obj=T_ATOM - t0, t_after=T_SO - t0)
    return scene_map(t - SC[3], D - SC[3])


def overlay(img, t):
    def fn(c):
        a = 1 - ramp(t, SC[1] - .3, SC[1])                         # the promise, readable at frame 0
        if a > 0:
            c.new_path(); c.set_source_rgba(.02, .02, .05, .62 * a); x0, y0, w, h, r = 50, 150, W - 100, 150, 34
            c.arc(x0 + r, y0 + r, r, math.pi, 1.5 * math.pi); c.arc(x0 + w - r, y0 + r, r, 1.5 * math.pi, 2 * math.pi)
            c.arc(x0 + w - r, y0 + h - r, r, 0, .5 * math.pi); c.arc(x0 + r, y0 + h - r, r, .5 * math.pi, math.pi); c.close_path(); c.fill()
            outline_text(c, 'THIS ROCK MOVED OUR WHOLE MOON', W / 2, 258, 84, WHITE, a, keys=('WHOLE',))
        if SC[2] <= t < SC[3]:
            outline_text(c, 'ILLUSTRATION · REAL SCALES', 50, 62, 27, (.85, .85, .9), .85, align='l', font='Oswald')
        for a0, b0, s in CAP:
            if a0 <= t < b0:
                k = 1 + .12 * (1 - eo((t - a0) / .12)); size = (118 if len(s) <= 10 else 96 if len(s) <= 16 else 80) * k
                y = 1560
                outline_text(c, s, W / 2, y, size, WHITE, ramp(t, a0, a0 + .05), keys=KEYS)
    return P.draw(img, fn)


def frame(t, ss=2): return overlay(picture(t), t)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'info':
        print('D', D, 'SC', SC, 'T_BY', T_BY, 'T_ATOM', T_ATOM, 'T_SO', T_SO)
        for a, b, s in CAP: print(f'{a:6.2f} {b:6.2f} {s}')
    elif cmd == 'stills':
        out = sys.argv[2]; os.makedirs(out, exist_ok=True)
        for x in sys.argv[3].split(','): cv2.imwrite(f'{out}/c_{float(x):05.2f}.jpg', frame(float(x)), [cv2.IMWRITE_JPEG_QUALITY, 92])
    elif cmd == 'frames':
        out = sys.argv[2]; os.makedirs(out, exist_ok=True); a, b = int(sys.argv[3]), int(sys.argv[4])
        for i in range(a, b):
            p = f'{out}/f_{i:05d}.jpg'
            if os.path.exists(p): continue
            cv2.imwrite(p + '.tmp.jpg', frame(i / FPS), [cv2.IMWRITE_JPEG_QUALITY, 95]); os.replace(p + '.tmp.jpg', p)
        print('frames done', a, b)
