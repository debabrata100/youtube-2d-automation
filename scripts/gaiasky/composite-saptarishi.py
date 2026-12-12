"""Short 29: turn the Gaia Sky segments (flight-saptarishi.py) into one 1080x1920 footage sequence on the story timeline,
with glows on the 8 real stars, the Saptarishi lines and star labels baked in (they must follow the moving stars).

    python3 scripts/gaiasky/composite-saptarishi.py SRC_FOLDER OUT_FOLDER [--timing timing.json] [--frames 0,90,...]

SRC_FOLDER: flight-saptarishi.py output (segment jpgs + camera.json; full size or --preview).
OUT_FOLDER: f_00000.jpg ... (story frames) + stars.json (each story frame's star positions, for the plan script).
timing.json (optional): story times for the cuts; defaults below (re-fit after the narration take).
"""
import glob, json, math, os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SRC, OUT = sys.argv[1], sys.argv[2]
OPTS = {a.split('=')[0]: (a.split('=', 1)[1] if '=' in a else True) for a in sys.argv[3:]}
os.makedirs(OUT, exist_ok=True)
FPS = 30
CAM = json.load(open(os.path.join(SRC, 'camera.json')))
RW, RH = CAM['render']
SCALE = RH / 1920.0                      # preview renders are half size
T = {  # story seconds (defaults = Gaia Sky segment lengths; the plan script rewrites these to the narration)
    'A0': 0.0, 'B0': 3.6, 'C0': 6.0, 'D0': 16.0, 'E0': 24.0, 'F0': 29.0, 'END': 37.0,
    'lab_out': 7.0, 'group': 11.0, 'lab_future': 20.0, 'vash': 24.6, 'arun': 30.2,
}
if '--timing' in OPTS: T.update(json.load(open(OPTS['--timing'])))
FONT = '/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf'
F_NAME, F_SUB = ImageFont.truetype(FONT, 34), ImageFont.truetype(FONT, 25)
GOLD, WHITE, INK = (255, 206, 92), (255, 255, 255), (5, 10, 30)
SKT = {'Dubhe': 'KRATU', 'Merak': 'PULAHA', 'Phecda': 'PULASTYA', 'Megrez': 'ATRI', 'Alioth': 'ANGIRAS', 'Mizar': 'VASHISHTHA',
       'Alcor': 'ARUNDHATI', 'Alkaid': 'MARICHI'}
EARTH_LY = {'Dubhe': 123, 'Alkaid': 104}
LINE = ['Alkaid', 'Mizar', 'Alioth', 'Megrez', 'Phecda', 'Merak', 'Dubhe', 'Megrez']
FIVE = ['Merak', 'Phecda', 'Megrez', 'Alioth', 'Mizar']

ALLF = {s: sorted(glob.glob(os.path.join(SRC, f'{s}_*.jpg'))) for s in CAM['segments']}
if '--extra' in OPTS:                      # re-rendered segments (flight-saptarishi.py --only=...) override the originals
    X = OPTS['--extra']; CX = json.load(open(os.path.join(X, 'camera.json')))
    for sg, fr in CX['segments'].items():
        CAM['segments'][sg] = fr; ALLF[sg] = sorted(glob.glob(os.path.join(X, f'{sg}_*.jpg')))
_best = {}
def best_file(seg, i):
    """Gaia Sky writes each image a step or two after the camera/clock call: pick the file whose stars sit on the
    projected positions (camera.json), so glows and labels land exactly on the real stars."""
    if (seg, i) in _best: return _best[(seg, i)]
    fr = CAM['segments'][seg]; allf = ALLF[seg]; base = len(allf) - len(fr)
    best = None
    for off in (0, 1, 2, -1):
        k = base + i + off
        if not 0 <= k < len(allf): continue
        g = Image.open(allf[k]).convert('L'); w, h = g.size; sc = h / 1920.0
        score = 0
        for x, y, _ly in fr[i]['stars'].values():
            X, Y = int(w / 2 + (x - 540) * sc), int(y * sc)
            if 2 <= X < w - 2 and 2 <= Y < h - 2:
                score += max(g.getpixel((X + dx, Y + dy)) for dx in (-2, -1, 0, 1, 2) for dy in (-2, -1, 0, 1, 2))
        if best is None or score > best[0] + 20: best = (score, allf[k])
    _best[(seg, i)] = best[1]
    return best[1]

def ease(t): t = min(max(t, 0.0), 1.0); return t * t * (3 - 2 * t)
def win(t, a, b, fi=.35, fo=.35):
    """0..1 visibility for a window [a, b] with fades."""
    if t < a or t > b: return 0.0
    return min(ease((t - a) / fi) if fi else 1, ease((b - t) / fo) if fo else 1)

def source(t):
    """story time -> (segment, segment-local frame index (1-based files), push zoom)."""
    def seg_at(seg, u):                  # u = 0..1 through the segment
        n = len(CAM['segments'][seg]) - 1
        return seg, 1 + int(round(u * (n - 1)))
    if t < T['B0']: return seg_at('A', t / T['B0']) + (1.0 + .07 * t / T['B0'],)   # slow push-in from frame 0 (motion in the first 0.5 s)
    if t < T['C0']: return seg_at('B', (t - T['B0']) / (T['C0'] - T['B0'])) + (1.0,)
    if t < T['D0']: return seg_at('C', (t - T['C0']) / (T['D0'] - T['C0'])) + (1.0,)
    if t < T['E0']: return seg_at('D', (t - T['D0']) / (T['E0'] - T['D0'])) + (1.0,)
    if t < T['F0']: return seg_at('E', (t - T['E0']) / (T['F0'] - T['E0'])) + (1.0,)
    return seg_at('F', min(1.0, (t - T['F0']) / (T['END'] - T['F0']))) + (1.0,)

def styles(t):
    """line opacity, which stars glow (and how strong), labels."""
    line = 1.0
    if T['C0'] <= t < T['D0']: line = max(1 - ease((t - T['C0']) / .5), ease((t - (T['D0'] - 1.0)) / 1.0))
    fz = lambda u: T['F0'] + u / 8.0 * (T['END'] - T['F0'])      # F segment second -> story time
    if T['E0'] <= t < fz(5.9): line = 1 - ease((t - T['E0']) / 1.0)
    if t >= fz(5.9): line = ease((t - fz(5.9)) / .8)
    dim = 0.0
    if T['E0'] + .8 <= t < fz(6.0): dim = min(ease((t - T['E0'] - .8) / .8), 1 - ease((t - fz(5.6)) / .4))
    labels = []
    a = win(t, T['lab_out'], T['D0'] - .4)
    if a: labels += [('Dubhe', a, True), ('Alkaid', a, True)]
    g = win(t, T['group'], T['D0'] - .4)
    if g: labels += [('__five', g, False)]
    f = win(t, T['lab_future'], T['E0'] + .2)
    if f: labels += [('Dubhe', f, False), ('Alkaid', f, False)]
    v = win(t, T['vash'], fz(6.4))
    if v: labels += [('Mizar', v, False)]
    r = win(t, T['arun'], fz(6.6), .25)
    if r: labels += [('Alcor', r, False)]
    return line, dim, labels

def draw_label(d, x, y, name, sub, alpha, side='right'):
    col = GOLD + (int(255 * alpha),); sc = (205, 214, 232, int(235 * alpha)); ink = INK + (int(230 * alpha),)
    w = max(d.textlength(name, font=F_NAME), d.textlength(sub, font=F_SUB))
    x0 = x + 30 if side == 'right' else x - 30 - w
    d.text((x0, y - 44), name, font=F_NAME, fill=col, stroke_width=5, stroke_fill=ink)
    d.text((x0, y - 4), sub, font=F_SUB, fill=sc, stroke_width=4, stroke_fill=ink)

total = int(round(T['END'] * FPS))
want = None
if '--frames' in OPTS: want = {int(x) for x in OPTS['--frames'].split(',')}
if '--range' in OPTS:
    a_, b_ = map(int, OPTS['--range'].split(',')); want = set(range(a_, b_ + 1))
    want = {k for k in want if not os.path.exists(os.path.join(OUT, f'f_{k:05d}.jpg'))}   # resume: skip finished frames
stars_out = []
for k in range(total):
    t = k / FPS
    seg, idx, push = source(t)
    rec = CAM['segments'][seg][idx]
    stars = {n: (v[0], v[1]) for n, v in rec['stars'].items()}
    if push != 1.0:                       # push in around the frame centre
        stars = {n: (540 + (x - 540) * push, 960 + (y - 960) * push) for n, (x, y) in stars.items()}
    stars_out.append({'f': k, 'year': rec['year'], 'stars': {n: [round(x, 1), round(y, 1)] for n, (x, y) in stars.items()}})
    if want is not None and k not in want: continue
    im = Image.open(best_file(seg, idx))
    cw = int(1080 * SCALE)
    im = im.crop((RW // 2 - cw // 2, 0, RW // 2 + cw // 2, RH))
    if im.size != (1080, 1920): im = im.resize((1080, 1920), Image.LANCZOS)
    if push != 1.0:
        w2, h2 = int(1080 / push), int(1920 / push)
        im = im.crop((540 - w2 // 2, 960 - h2 // 2, 540 + w2 // 2, 960 + h2 // 2)).resize((1080, 1920), Image.LANCZOS)
    im = im.convert('RGBA')
    line, dim, labels = styles(t)
    if dim:                                # darken the field except around Vashishtha and Arundhati
        mz = stars.get('Mizar', (540, 960))
        m = Image.new('L', im.size, int(255 * .82 * dim)); md = ImageDraw.Draw(m)
        md.ellipse((mz[0] - 170, mz[1] - 170, mz[0] + 170, mz[1] + 170), fill=0)
        m = m.filter(ImageFilter.GaussianBlur(60))
        im = Image.composite(Image.new('RGBA', im.size, (0, 0, 0, 255)), im, m)
    glow = Image.new('RGBA', im.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
    for n, (x, y) in stars.items():
        s = (1.0 - (.65 * dim if n not in ('Mizar', 'Alcor') else -.25 * dim)) * (1 + .7 * math.exp(-((t - .35) / .28) ** 2))   # glow pulse at 0-0.8 s
        r = (22 if n != 'Alcor' else 13) * s
        gd.ellipse((x - r, y - r, x + r, y + r), fill=(255, 240, 200, int(170 * min(1, s))))
    im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(14)))
    ov = Image.new('RGBA', im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    if line > .01:
        pts = [stars[n] for n in LINE if n in stars]
        d.line(pts, fill=GOLD + (int(150 * line),), width=4, joint='curve')
    for n, (x, y) in stars.items():
        s = 1.0 - (.6 * dim if n not in ('Mizar', 'Alcor') else 0)
        r = (6 if n != 'Alcor' else 4) * max(s, .3)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, int(255 * max(s, .3))))
    for n, a, depth in labels:
        if n == '__five':
            xs = [stars[s][0] for s in FIVE if s in stars]; ys = [stars[s][1] for s in FIVE if s in stars]
            draw_label(d, max(xs) + 10, sum(ys) / len(ys), '5 STARS', '~80 light-years', a)
            continue
        if n not in stars: continue
        x, y = stars[n]
        sub = f"{n} · {EARTH_LY[n]} light-years" if depth else n
        side = 'left' if n == 'Alcor' else 'right'
        draw_label(d, x, y, SKT[n], sub, a, side)
    im = Image.alpha_composite(im, ov).convert('RGB')
    tmp = os.path.join(OUT, f'.f_{k:05d}.tmp.jpg'); im.save(tmp, quality=90); os.replace(tmp, os.path.join(OUT, f'f_{k:05d}.jpg'))
    if k % 120 == 0: print('frame', k, '/', total, flush=True)
json.dump({'fps': FPS, 'timing': T, 'frames': stars_out}, open(os.path.join(OUT, 'stars.json'), 'w'))
print('done', total, 'frames ->', OUT)
