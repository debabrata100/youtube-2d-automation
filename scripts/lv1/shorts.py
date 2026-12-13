"""Two vertical launch Shorts cut from long video 1 (reusing the paid narration: no new paid requests).

python3 scripts/lv1/shorts.py night  OUT.mp4 [--stills t1,t2]
python3 scripts/lv1/shorts.py suns   OUT.mp4 [--stills t1,t2]

Env: LV1_ASSETS, LV1_FLIGHTS, LV1_TIMING (final timing JSON), LV1_VOICE (voice-only stem on the same timeline),
LV1_ORIG (folder with 4K originals).
Night: "If Earth sat at the centre of our galaxy, night would never come." -> ... -> "dark enough to wonder" (loops).
Suns:  "a black hole 4.3 million times heavier than the Sun" -> "Would it swallow us?" -> "No..." -> flares (loops).
"""
import os, sys, json, math, subprocess, wave, functools, numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
KIND = sys.argv[1]; OUT = sys.argv[2]; ARGS = sys.argv[3:]
sys.argv = ['cut.py']
import cut as C, layers as LY, coldopen as CO, hero as HR, coldopen_audio as CA
from full_lines import LINES
from overlays import ramp, ease, lerp

VW, VH, FPS = 1080, 1920, 30
C.W, C.H = VW, VH                     # cut.py helpers (put, kb, clip, crowd, grade) now draw on the vertical canvas
TIMING = json.load(open(os.environ.get('LV1_TIMING', '/tmp/lv1radio/timing-final-v5.json')))
LT = {x['i']: x for x in TIMING['lines']}
ROOT = os.path.dirname(os.path.dirname(HERE)); A = ROOT + '/assets'
ORIG = os.environ.get('LV1_ORIG', '/mnt/user-data/uploads/youtube-2d-automation/assets/footage/originals')

def wt(i, w):
    txt = LINES[i][1]; k = max(0, txt.find(w)); return LT[i]['start'] + LT[i]['cofs'][min(k, len(LT[i]['cofs']) - 1)]

# ------------------------------------------------------------------ audio: cut the paid narration into the Short
SR = 48000
def voice_src():
    with wave.open(os.environ.get('LV1_VOICE', '/tmp/lv1radio/voice-v5.wav')) as w:
        return np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32) / 32767

def build_plan(segs):
    """segs: [(line, from_word or None, pause_after)] -> list of dict(line, a, b, t0) where [a, b] is the cut on the long
    timeline and t0 its start in the Short."""
    plan = []; t = 0.0
    for (i, w, pause) in segs:
        a = (wt(i, w) - .06) if w else LT[i]['start'] - .04; b = LT[i]['end'] + .08
        plan.append(dict(line=i, a=a, b=b, t0=t, word=w)); t += (b - a) + pause
    return plan, t

def ts(plan, i, word=None):
    """Short-timeline time of a word of line i (or the line start)."""
    p = next(p for p in plan if p['line'] == i); x = wt(i, word) if word else max(p['a'], LT[i]['start'])
    return p['t0'] + (x - p['a'])

def te(plan, i):
    p = next(p for p in plan if p['line'] == i); return p['t0'] + (LT[i]['end'] - p['a'])

def mix(plan, total, cues, hits):
    V = voice_src(); N = int(total * SR); v = np.zeros(N, np.float32)
    for p in plan:
        s = V[int(p['a'] * SR):int(p['b'] * SR)].copy(); f = int(.01 * SR); s[:f] *= np.linspace(0, 1, f); s[-f:] *= np.linspace(1, 0, f)
        i = int(p['t0'] * SR); v[i:i + len(s)] += s[:N - i]
    m = np.zeros((N, 2), np.float32)
    for (path, track_t, a, b, gdb, fi, fo) in cues:        # music: (file, track time at a, start, end, gain, fade in, fade out)
        seg = CA.load(path, b - a, track_t) * 10 ** (gdb / 20); n = len(seg)
        if fi: k = int(fi * SR); seg[:k] *= np.linspace(0, 1, k)[:, None]
        if fo: k = int(fo * SR); seg[-k:] *= np.linspace(1, 0, k)[:, None]
        i = int(a * SR); m[i:i + n] += seg[:N - i]
    env = np.convolve(np.abs(v), np.ones(int(.3 * SR)) / int(.3 * SR), 'same')
    m *= 10 ** (-7 / 20) * (.32 + .68 / (1 + (env / .02) ** 1.3))[:, None]
    m[-int(.6 * SR):] *= np.linspace(1, .5, int(.6 * SR))[:, None]          # soften the very end for the loop
    for (path, off, dur, at, gdb) in hits:
        x = CA.load(path, dur, off) * 10 ** (gdb / 20); i = int(at * SR); m[i:i + len(x)] += x[:N - i]
    out = np.stack([v, v], 1) + m; out /= max(1.0, np.abs(out).max() / .95)
    raw = f'{OUT}.raw.wav'
    with wave.open(raw, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out * 32767).astype('<i2').tobytes())
    return raw

# ------------------------------------------------------------------ captions: 1-3 words, keyword coloured, in the caption band
GOLD = (90, 190, 255)
def chunks(plan, keys):
    out = []
    for p in plan:
        i = p['line']; txt = LINES[i][1]; start = txt.find(p['word']) if p['word'] else 0
        words = []; k = start
        for w in txt[start:].split(' '):
            j = txt.find(w, k); words.append((w, p['t0'] + (LT[i]['start'] + LT[i]['cofs'][min(j, len(LT[i]['cofs']) - 1)] - p['a']))); k = j + len(w)
        cur = []
        for (w, t) in words:
            cur.append((w, t))
            if len(cur) == 3 or w[-1] in ',.?:!' or (len(cur) == 2 and len(''.join(x for x, _ in cur)) > 12):
                out.append(cur); cur = []
        if cur: out.append(cur)
    res = []
    for n, c in enumerate(out):
        a = 0.0 if n == 0 else c[0][1]; b = out[n + 1][0][1] if n + 1 < len(out) else a + 1.2
        res.append((a, min(b, a + 2.2), ' '.join(w for w, _ in c), keys))
    return res

def caption(img, t, caps):
    for (a, b, text, acc) in caps:
        if a - .02 <= t < b:
            words = text.upper().split(' '); x = VW / 2; y = 1330
            spr = [C.sprite(w, name='bebas', size=112, weight=None, track=0.02, color=GOLD if w.strip(',.?:!').lower() in acc else (255, 255, 255)) for w in words]
            gap = 26; tw = sum(s[0].shape[1] for s in spr) + gap * (len(spr) - 1); xx = x - tw / 2
            sh = np.zeros_like(img)
            for (s, dx, dy) in spr:
                h, w = s.shape[:2]; Y = int(y + dy); X = int(xx)
                if 0 <= Y and Y + h <= VH and 0 <= X and X + w <= VW:
                    sh[Y:Y + h, X:X + w] = np.maximum(sh[Y:Y + h, X:X + w], (s[..., 3:4] * 255).astype(np.uint8).repeat(3, 2))
                xx += w + gap
            sh = cv2.GaussianBlur(sh, (0, 0), 9)
            img = cv2.subtract(img, (sh.astype(np.float32) * .85).astype(np.uint8))
            xx = x - tw / 2
            for (s, dx, dy) in spr:
                h, w = s.shape[:2]; Y = int(y + dy); X = int(xx)
                if 0 <= Y and Y + h <= VH and 0 <= X and X + w <= VW:
                    al = s[..., 3:4]; roi = img[Y:Y + h, X:X + w].astype(np.float32); img[Y:Y + h, X:X + w] = (roi * (1 - al) + s[..., :3] * al).astype(np.uint8)
                xx += w + gap
            break
    return img

def tag(img, text, op=1.0):
    return C.put(img, text, 60, 70, align='l', op=.85 * op, size=26, weight=500, track=0.12, color=(225, 225, 232)) if text else img

# ------------------------------------------------------------------ vertical views of our 2x layers
LAY = dict(real=LY.real_sky(), centre=LY.centre_sky(), roof=LY.rooftop_wide())
def vview(img2x, z, cx, cy, interp=cv2.INTER_AREA):
    k = z * VH / img2x.shape[0]; M = np.float32([[k, 0, VW / 2 - k * cx], [0, k, VH / 2 - k * cy]])
    return cv2.warpAffine(img2x, M, (VW, VH), flags=interp, borderMode=cv2.BORDER_REFLECT)

def rooftop_v(layer, z, cx, cy):
    sky = vview(LAY[layer], z, cx, cy); roof = vview(LAY['roof'], z, cx, cy, cv2.INTER_LINEAR)
    return LY.over(sky, roof)

@functools.lru_cache(maxsize=1)
def dark_v(): return C.darken(vview(LAY['real'], 1.0, 1700, 900), .3)

_caps = {}
def vclip(path, t, z0=1.0, z1=1.08, cx=.5, cy=.5, d=4.0):
    if path not in _caps: _caps[path] = [cv2.VideoCapture(path), -1, None]
    cap = _caps[path]; fps = cap[0].get(cv2.CAP_PROP_FPS) or 30; fi = int(t * fps)
    if fi != cap[1] + 1: cap[0].set(cv2.CAP_PROP_POS_FRAMES, fi)
    if fi != cap[1]:
        ok, fr = cap[0].read()
        if ok and 'JWST' in path: fr = CO.unlabel(fr)
        cap[2] = fr if ok else cap[2]; cap[1] = fi
    return C.kb(cap[2], t, d, z0, z1, (cx, cy), (cx, cy))

# ------------------------------------------------------------------ Short 1: night never comes
def short_night():
    plan, total = build_plan([(0, None, .25), (1, None, .35), (3, None, .55), (42, None, .45), (43, None, .5)])
    t1, t3, t42, t43, tgot = ts(plan, 1), ts(plan, 3), ts(plan, 42), ts(plan, 43), ts(plan, 43, 'We got')
    tuni, t27 = ts(plan, 42, 'universe'), ts(plan, 3, 'twenty-seven')
    star4k = f'{ORIG}/stargazing-milky-way_pexels-38929837_4k.mp4'
    def pic(t):
        if t < t1 - .1:                                  # blazing sky over our rooftop, the clock runs
            u = t / (t1 - .1); return rooftop_v('centre', 1.0 + .06 * u, 640, 1080 - 30 * u), 'ILLUSTRATION · IF EARTH SAT AT THE CENTRE', None
        if t < t3 - .1:                                  # deeper into that sky
            u = (t - t1) / (t3 - t1); return vview(LAY['centre'], 1.25 + .5 * ease(u), 1650, 820), 'ILLUSTRATION', None
        if t < t27 - .15:                                # our real, quiet sky
            u = (t - t3) / (t27 - t3); a = rooftop_v('centre', 1.06, 660, 1050); b = rooftop_v('real', 1.06 + .04 * u, 660, 1050)
            return C.blend(a, b, ease(ramp(t, t3 - .1, t3 + .6))), 'OUR REAL SKY', None
        if t < t42 - .1:                                 # ...27,000 light-years from all that: the far-off centre in our own sky
            u = ease((t - t27) / (t42 - t27)); return rooftop_v('real', lerp(1.6, 1.2, u), lerp(1850, 1600, u), lerp(760, 900, u)), 'OUR REAL SKY · THE CENTRE IS THAT WAY', None
        if t < tuni - .1:                                # that darkness...: the VLT laser into the galactic centre
            return C.kb(C.still('potw1045a.tif', 4000), t - t42, tuni - t42, 1.0, 1.15, (.5, .55), (.5, .45)), 'REAL PHOTO', 'ESO/Yuri Beletsky (CC BY 4.0)'
        if t < tgot - .1:                                # ...how we discovered the universe / not the brightest spot
            return C.kb(C.still('weic2209a.tif', 4000), t - tuni, tgot - tuni, 1.0, 1.2, (.5, .5), (.47, .5)), 'REAL PHOTO (WEBB)', 'NASA, ESA, CSA, STScI'
        return vclip(star4k, 3.0 + (t - tgot), 1.0, 1.08, .5, .5, total - tgot), None, 'Pexels'
    def over(img, t):
        if t < t1:                                       # the clock: hours pass, night never comes
            u = ramp(t, 0, t1 - .2) ** 1.5; mins = int(20 * 60 + u * 8 * 60) // 5 * 5; hh, mm = (mins // 60) % 24, mins % 60
            C.put(img, f'{(hh - 1) % 12 + 1}:{mm:02d} {"PM" if hh >= 12 else "AM"}', VW / 2, 300, align='c', name='bebas', size=150, weight=None, color=(255, 236, 205))
            C.put(img, 'AND STILL NO NIGHT' if u > .5 else 'TONIGHT', VW / 2, 470, align='c', size=34, weight=500, track=0.26, color=GOLD if u > .5 else (230, 230, 236))
        if t1 + .5 <= t < t3 - .2:
            C.put(img, '1,000,000×', VW / 2, 330, align='c', op=ramp(t, t1 + .5, t1 + .8), name='bebas', size=170, weight=None, color=(255, 214, 150))
            C.put(img, 'MORE STARS', VW / 2, 520, align='c', op=ramp(t, t1 + .7, t1 + 1.0), size=40, weight=500, track=0.25)
        if t27 - .1 <= t < t42 - .2:
            C.put(img, '27,000 LIGHT-YEARS', VW / 2, 330, align='c', op=ramp(t, t27 - .1, t27 + .2), name='bebas', size=110, weight=None, color=(255, 214, 150))
            C.put(img, 'FROM THE CENTRE', VW / 2, 470, align='c', op=ramp(t, t27 + .1, t27 + .4), size=34, weight=500, track=0.25)
        return img
    keys = {'night', 'never', 'million', 'stars', 'quiet', 'suburbs', 'darkness', 'universe', 'brightest', 'wonder'}
    M = A + '/music/'
    cues = [(M + '10-curio-majestic-12.mp3', 24.0, 0.0, t42 + .2, 0, 0, .8),
            (M + '9-home-red-shift.mp3', 150.0 - (t42 - .3 - (t42 - 1.0)), t42 - 1.0, total, 1, 1.0, 0)]
    hits = [(A + '/sfx/big-explosion-distant.mp3', .88, 1.4, t1 + .45, -16)]
    return plan, total, pic, over, keys, cues, hits

# ------------------------------------------------------------------ Short 2: 4.3 million Suns
def crowd_v(t, t_grow, t_full, base):
    img = base.copy(); u = ease(ramp(t, t_grow, t_full)); N = max(1, int(round(C.NSUN ** u)))
    if N == 1:
        sp, a = C.big_sun(170); h = sp.shape[0]; X, Y = int(VW / 2 - h / 2), int(VH * .42 - h / 2)
        img[Y:Y + h, X:X + h] = (img[Y:Y + h, X:X + h] * (1 - a[..., None]) + sp * a[..., None]).astype(np.uint8); return img, N
    cols = int(math.ceil(math.sqrt(N * 9 / 16))); rows = int(math.ceil(N / cols))
    c = lerp(340, VW * 1.03, u) / cols; ci = int(min(64, max(3, round(c))))
    blk = np.tile(C.sun_sprite(ci), (rows, cols, 1)); last = N - (rows - 1) * cols
    if last < cols: blk[(rows - 1) * ci:, last * ci:] = 0
    sx = c / ci; vw = min(blk.shape[1], int(VW / sx) + 2); vh = min(blk.shape[0], int(VH / sx) + 2)
    ox, oy = (blk.shape[1] - vw) // 2, (blk.shape[0] - vh) // 2
    out = cv2.resize(blk[oy:oy + vh, ox:ox + vw], (max(1, int(round(vw * sx))), max(1, int(round(vh * sx)))), interpolation=cv2.INTER_AREA if sx < 1 else cv2.INTER_LINEAR)
    h, w = out.shape[:2]; X, Y = int(VW / 2 - w / 2), int(lerp(.42, .5, u) * VH - h / 2)
    a0, b0 = max(0, Y), max(0, X); a1, b1 = min(VH, Y + h), min(VW, X + w)
    img[a0:a1, b0:b1] = cv2.add(img[a0:a1, b0:b1], out[a0 - Y:a1 - Y, b0 - X:b1 - X]); return img, N

def short_suns():
    plan, total = build_plan([(32, 'a black hole', 1.1), (33, None, .7), (34, None, .5), (36, None, .6)])
    tfour, tsun = ts(plan, 32, 'four'), ts(plan, 32, 'Sun.'); t33, t34, t36 = ts(plan, 33), ts(plan, 34), ts(plan, 36)
    tth, twebb, tfive = ts(plan, 34, 'thousands'), ts(plan, 36, 'Webb'), ts(plan, 36, 'five'); tpull = ts(plan, 34, 'it would')
    end32 = te(plan, 32)
    def pic(t):
        if t < t33 - .15:                                # one Sun -> 4.3 million -> collapse into a black hole
            base = dark_v(); tc = tsun + .2
            if t < tc: img, N = crowd_v(t, tfour - .3, tsun, base)
            else:
                full, N = crowd_v(tsun, tfour - .3, tsun, np.zeros_like(base)); u = ramp(t, tc, t33 - .35); k = max(.002, 1 - ease(u) ** 1.7)
                M = cv2.getRotationMatrix2D((VW / 2, VH / 2), 0, k); sh = cv2.warpAffine(full, M, (VW, VH), flags=cv2.INTER_AREA)
                yy, xx = np.ogrid[0:VH, 0:VW]; Rb = lerp(1200, 520, ease(ramp(u, 0, .25))) * k
                rad = np.clip((Rb - np.hypot(xx - VW / 2, yy - VH / 2)) / (.35 * Rb + 1), 0, 1).astype(np.float32) ** 1.5
                img = cv2.add(base, cv2.convertScaleAbs((sh * rad[..., None]).astype(np.uint8), alpha=1 + 1.5 * u))
                v = ease(ramp(u, .6, 1))
                if v > 0:
                    r = int(4 + 90 * v); ov = img.copy(); cv2.circle(ov, (VW // 2, VH // 2), r + 10, (70, 160, 255), 8, cv2.LINE_AA); cv2.circle(ov, (VW // 2, VH // 2), r, (0, 0, 0), -1, cv2.LINE_AA)
                    img = cv2.addWeighted(ov, min(1, v * 2), img, 1 - min(1, v * 2), 0)
            pic.N = N if t < tc + .3 else -1
            return img, 'ILLUSTRATION', None
        pic.N = -1
        if t < t34 - .1:                                 # would it swallow us?
            return C.darken(vclip(f'{C.A}/BH_AccretionDisk_Sim_360_wide_16x9_1080.mp4', 11.0 + t - t33, 1.0, 1.05), .9), 'SIMULATION', "NASA's Goddard Space Flight Center / J. Schnittman"
        if tpull - .1 <= t < t36 - .1:                   # the pull on Earth: our Sun's vs the black hole's
            return gravity_v(t - (tpull - .1), t36 - tpull, tth - tpull), 'ILLUSTRATION', 'Earth: NASA'
        if t < t36 - .1:                                 # No. 3 light-years away
            img = dark_v().copy(); u = t - t34
            bh = C.still('eso2208-eht-mwa.tif', 3000); s = 300; bhs = cv2.resize(bh, (s, int(s * bh.shape[0] / bh.shape[1])), interpolation=cv2.INTER_AREA)
            hh, ww = bhs.shape[:2]; yy, xx = np.ogrid[0:hh, 0:ww]; rm = np.clip(1.6 - 2.2 * np.hypot((xx - ww / 2) / (ww / 2), (yy - hh / 2) / (hh / 2)), 0, 1)
            bhs = (bhs * rm[..., None]).astype(np.uint8); bx, by = VW // 2, 420
            img[by - hh // 2:by - hh // 2 + hh, bx - ww // 2:bx - ww // 2 + ww] = np.maximum(img[by - hh // 2:by - hh // 2 + hh, bx - ww // 2:bx - ww // 2 + ww], bhs)
            ey = 1080; g = ease(ramp(u, .2, 1.2)); ye = int(lerp(by + 180, ey - 110, g)); ov = img.copy()
            for yy_ in range(by + 180, ye, 34): cv2.line(ov, (bx, yy_), (bx, min(yy_ + 18, ye)), (230, 230, 230), 4, cv2.LINE_AA)
            img = cv2.addWeighted(ov, ramp(u, .2, .4), img, 1 - ramp(u, .2, .4), 0)
            img = HR.paste(img, HR.earth_lit(180, 0, -.9, 0.0), bx, ey)
            C.put(img, '3 LIGHT-YEARS', bx + 40, (by + ey) / 2 - 40, align='l', op=ramp(u, .7, 1.0), name='bebas', size=64, weight=None)
            C.put(img, 'SAGITTARIUS A*', bx, by - 230, align='c', op=ramp(u, .1, .4), size=30, weight=500, track=0.15)
            return img, 'ILLUSTRATION · NOT TO SCALE', 'Black hole: EHT Collaboration (CC BY 4.0) · Earth: NASA'
        if t < twebb - .1:                               # the real threat: a flare
            return vclip(f'{C.A}/JWST_SAG_A_STAR_FINAL_WIDE.mp4', 98.0 + t - t36, 1.05, 1.1), "ARTIST'S VIEW", "NASA's Goddard Space Flight Center"
        if t < tfive + .3:                               # Webb sees it flare (real data)
            return vclip(f'{C.A}/JWST_SAG_A_STAR_FINAL_WIDE.mp4', 36.0 + t - twebb, 1.3, 1.35), 'REAL WEBB DATA', 'NASA, ESA, CSA, Webb'
        return flare_clock_v(t - (tfive + .3), total - (tfive + .3)), 'ILLUSTRATION', 'Flare rate: Yusef-Zadeh et al. 2025'
    pic.N = -1
    def over(img, t):
        if pic.N > 0:
            band = img[150:560].astype(np.float32); g = np.linspace(.25, .5, 410)[:, None, None]; img[150:560] = (band * g + band * 0).astype(np.uint8)
            N = pic.N; C.put(img, f'{N:,} ×', VW / 2, 250, align='c', name='bebas', size=150, weight=None, color=(255, 214, 150))
            C.put(img, 'THE SUN, IN MASS', VW / 2, 430, align='c', size=36, weight=500, track=0.25)
        if twebb - .1 <= t < tfive + .3:
            C.put(img, 'WEBB TELESCOPE', VW / 2, 330, align='c', op=ramp(t, twebb - .1, twebb + .2), name='bebas', size=100, weight=None, color=(255, 214, 150))
            C.put(img, 'REAL DATA: THE CENTRE FLARING', VW / 2, 470, align='c', op=ramp(t, twebb + .1, twebb + .4), size=30, weight=500, track=0.12)
        if t36 <= t < twebb - .2:
            C.put(img, 'A FLARE', VW / 2, 300, align='c', op=ramp(t, t36, t36 + .3), name='bebas', size=130, weight=None, color=(255, 214, 150))
            C.put(img, 'HOT GAS AROUND THE BLACK HOLE ERUPTS', VW / 2, 470, align='c', op=ramp(t, t36 + .2, t36 + .5), size=30, weight=500, track=0.1)
        return img
    keys = {'black', 'hole', 'million', 'sun.', 'sun', 'swallow', 'no.', 'weakly', 'temper.', 'temper', 'five', 'six', 'every', 'day.'}
    M = A + '/music/'
    cues = [(M + '11-danger-deep-space-sector-9.mp3', 63.0 - (t33 + 1.0), 0.0, t33 + 1.3, 0, 0, .25),
            (M + '6-space-singularity.mp3', 2.0, t34 - .3, total, 3, .3, 0)]
    hits = [(A + '/sfx/big-explosion-distant.mp3', .88, 1.4, t33 - .9, -6)]
    d = total - (tfive + .3); uu = np.linspace(0, 1, 2001); ee = uu * uu * (3 - 2 * uu)
    for f in (0.09, 0.27, 0.41, 0.58, 0.77, 0.9):
        hits.append((A + '/sfx/thunder-crack.mp3', 0, 1.2, tfive + .3 + .15 + float(np.interp(f, ee, uu)) * (d - .6), -22))
    return plan, total, pic, over, keys, cues, hits

def gravity_v(t, d, t_th):
    """Earth with two arrows: our Sun's pull (big) and the black hole's from 3 light-years (tiny, 1/8,400)."""
    img = dark_v().copy(); ex, ey = VW // 2, 760; z = 1 + .04 * t / max(d, .1)
    img = HR.paste(img, HR.earth_lit(int(300 * z) // 4 * 4, -.2, .9, 0.0), ex, ey)
    a1 = ease(ramp(t, .1, .7)); ov = img.copy()
    cv2.arrowedLine(ov, (ex, ey + 180), (ex, int(ey + 180 + 300 * a1)), (120, 210, 255), 20, cv2.LINE_AA, tipLength=.16)
    img = cv2.addWeighted(ov, ramp(t, .1, .2), img, 1 - ramp(t, .1, .2), 0)
    C.put(img, "OUR SUN'S PULL", ex + 40, ey + 290, align='l', op=ramp(t, .4, .7), name='bebas', size=58, weight=None, color=(150, 220, 255))
    a2 = ramp(t, t_th - .3, t_th + .1); ov = img.copy()
    if a2 > 0: cv2.arrowedLine(ov, (ex, ey - 190), (ex, ey - 200), (255, 255, 255), 5, cv2.LINE_AA, tipLength=1)
    img = cv2.addWeighted(ov, a2, img, 1 - a2, 0)
    C.put(img, "BLACK HOLE'S PULL", ex, ey - 330, align='c', op=a2, name='bebas', size=58, weight=None)
    C.put(img, '1/8,400 AS STRONG', ex, ey - 255, align='c', op=ramp(t, t_th, t_th + .3), name='bebas', size=50, weight=None, color=(255, 214, 150))
    return img

def flare_clock_v(t, d):
    img = dark_v().copy(); cx, cy, R = VW // 2, 760, 360
    u = ease(ramp(t, .15, d - .45)) if d > .7 else 1.0; ang = -90 + 360 * u; flares = [0.09, 0.27, 0.41, 0.58, 0.77, 0.9]
    ov = img.copy(); cv2.circle(ov, (cx, cy), R, (200, 200, 210), 2, cv2.LINE_AA)
    for k in range(24):
        a = math.radians(-90 + 15 * k); r0 = R - (24 if k % 6 == 0 else 13)
        cv2.line(ov, (int(cx + r0 * math.cos(a)), int(cy + r0 * math.sin(a))), (int(cx + R * math.cos(a)), int(cy + R * math.sin(a))), (200, 200, 210), 2, cv2.LINE_AA)
    img = cv2.addWeighted(ov, ramp(t, 0, .25), img, 1 - ramp(t, 0, .25), 0); glow = 0.0; n = 0
    for f in flares:
        if u >= f:
            n += 1; a = math.radians(-90 + 360 * f); cv2.circle(img, (int(cx + R * math.cos(a)), int(cy + R * math.sin(a))), 13, (90, 190, 255), -1, cv2.LINE_AA)
            glow = max(glow, math.exp(-((u - f) / .045)))
    a = math.radians(ang); cv2.line(img, (cx, cy), (int(cx + (R - 34) * math.cos(a)), int(cy + (R - 34) * math.sin(a))), (255, 255, 255), 4, cv2.LINE_AA)
    if glow > .02:
        ov = np.zeros_like(img); cv2.circle(ov, (cx, cy), int(80 + 130 * glow), (120, 200, 255), -1, cv2.LINE_AA); img = cv2.add(img, cv2.GaussianBlur(ov, (0, 0), 45))
    cv2.circle(img, (cx, cy), 68, (60, 150, 255), 7, cv2.LINE_AA); cv2.circle(img, (cx, cy), 61, (0, 0, 0), -1, cv2.LINE_AA)
    C.put(img, '24 HOURS', cx, cy - R - 80, align='c', op=ramp(t, 0, .3), size=36, weight=500, track=0.25)
    C.put(img, f'BIG FLARES: {n}', cx, 190, align='c', op=ramp(t, .1, .3), name='bebas', size=120, weight=None, color=(255, 214, 150))
    return img

# ------------------------------------------------------------------ render
def main():
    plan, total, pic, over, keys, cues, hits = short_night() if KIND == 'night' else short_suns()
    caps = chunks(plan, keys)
    def frame(t):
        img, lab, cr = pic(t)
        img = C.grade(img, t); img = over(img, t)
        img = tag(img, lab); img = C.put(img, cr, 60, 112, align='l', op=.7, size=22, weight=400, track=0.04, color=(205, 205, 212)) if cr else img
        img = caption(img, t, caps)
        if t >= total - 2.0:                             # quiet pointer to the Related-video link (no voice, the loop stays clean)
            o = ramp(t, total - 2.0, total - 1.7) * .9
            C.put(img, 'FULL JOURNEY', 64, 1505, align='l', op=o, name='bebas', size=58, weight=None, color=(255, 236, 205))
            ov = img.copy(); cv2.arrowedLine(ov, (110, 1585), (110, 1655), (255, 236, 205), 7, cv2.LINE_AA, tipLength=.45)
            img = cv2.addWeighted(ov, o, img, 1 - o, 0)
        return img
    if '--stills' in ARGS:
        os.makedirs(OUT, exist_ok=True)
        for s in ARGS[ARGS.index('--stills') + 1].split(','):
            cv2.imwrite(f'{OUT}/v_{float(s):06.2f}.jpg', frame(float(s)), [cv2.IMWRITE_JPEG_QUALITY, 88])
        print('total', round(total, 2)); return
    raw = mix(plan, total, cues, hits)
    n = int(total * FPS)
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{VW}x{VH}', '-r', str(FPS), '-i', '-',
                          '-i', raw, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-ar', '48000', '-c:a', 'aac', '-b:a', '192k',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-shortest', '-movflags', '+faststart', OUT], stdin=subprocess.PIPE)
    for f in range(n):
        p.stdin.write(frame(f / FPS).tobytes())
        if f % 150 == 0: print('frame', f, '/', n, flush=True)
    p.stdin.close(); p.wait(); os.remove(raw); print('wrote', OUT, round(total, 2), 's')

if __name__ == '__main__':
    main()
