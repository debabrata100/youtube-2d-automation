"""Short 43 "Which Country Gets 2027 First?" on the Earth-lighting engine.
Timing comes from timing.json (the real narration) when present, otherwise from an estimate
at R1's pace (13.8 characters/s), so the whole film re-times itself to the paid take."""
import json, math, os, sys, functools
import numpy as np, cv2, cairocffi as cairo
from datetime import timedelta
import earth

W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
LINES = [
    "Twenty twenty-seven won't arrive everywhere at once. Midnight takes twenty-six hours to cross the Earth.",
    "Guess who gets it first. Japan? New Zealand?",
    "Neither. A tiny Pacific island called Christmas Island beats New Zealand by an hour.",
    "But look at these two neighbours.",
    "Samoa celebrates just one hour after it. American Samoa, seventy kilometres away, waits a whole day longer.",
    "In twenty eleven, Samoa jumped the date line. Friday, December thirtieth, never happened there.",
    "And the last place to see twenty twenty-seven? Two islands where nobody lives.",
]
# caption chunks per line: (display text, number of spoken words it covers, gold words)
CAPS = [
    [("2027", 2, "2027"), ("WON'T ARRIVE", 2, ""), ("EVERYWHERE", 1, ""), ("AT ONCE", 2, ""), ("MIDNIGHT TAKES", 2, "MIDNIGHT"),
     ("26 HOURS", 2, "26 HOURS"), ("TO CROSS", 2, ""), ("THE EARTH", 2, "")],
    [("GUESS", 1, "GUESS"), ("WHO GETS IT", 3, ""), ("FIRST", 1, "FIRST"), ("JAPAN?", 1, "JAPAN?"), ("NEW ZEALAND?", 2, "NEW ZEALAND?")],
    [("NEITHER", 1, "NEITHER"), ("A TINY", 2, ""), ("PACIFIC ISLAND", 2, ""), ("CALLED", 1, ""), ("CHRISTMAS ISLAND", 2, "CHRISTMAS ISLAND"),
     ("BEATS", 1, ""), ("NEW ZEALAND", 2, ""), ("BY AN HOUR", 3, "AN HOUR")],
    [("BUT LOOK", 2, ""), ("AT THESE", 2, ""), ("TWO NEIGHBOURS", 2, "TWO NEIGHBOURS")],
    [("SAMOA", 1, "SAMOA"), ("CELEBRATES", 1, ""), ("JUST ONE HOUR", 3, "ONE HOUR"), ("AFTER IT", 2, ""),
     ("AMERICAN SAMOA", 2, "AMERICAN SAMOA"), ("70 KM AWAY", 3, "70 KM"), ("WAITS", 1, ""), ("A WHOLE DAY", 3, "WHOLE DAY"), ("LONGER", 1, "")],
    [("IN 2011", 3, "2011"), ("SAMOA JUMPED", 2, ""), ("THE DATE LINE", 3, "DATE LINE"), ("FRIDAY", 1, "FRIDAY"),
     ("DECEMBER 30", 2, "DECEMBER 30"), ("NEVER HAPPENED", 2, "NEVER"), ("THERE", 1, "")],
    [("AND THE LAST", 3, "LAST"), ("PLACE TO SEE", 3, ""), ("2027?", 2, "2027?"), ("TWO ISLANDS", 2, ""), ("WHERE NOBODY", 2, "NOBODY"), ("LIVES", 1, "")],
]


# ------------------------------------------------------------------ timing
def _words(s): return s.replace('-', ' ').split()


def est_timing(cps=13.8, pause=0.30):
    t, out = 0.25, []
    for ln in LINES:
        ws = ln.split(); tot = len(ln)
        wl, tt = [], t
        for w in ws:
            d = (len(w) + 1) / cps
            if w[-1] in '.?,': d += 0.12
            for part in w.split('-') if '-' in w and not w.startswith('twenty-') else [w]:
                pass
            wl.append({'w': w, 's': round(tt, 3), 'e': round(tt + d - .05, 3)}); tt += d
        out.append({'s': t, 'e': tt, 'words': wl}); t = tt + pause
    return {'lines': out, 'total': t + 2.0, 'estimate': True}


TP = os.path.join(HERE, 'timing.json')
TIM = json.load(open(TP)) if os.path.exists(TP) else est_timing()
L = TIM['lines']; D = TIM['total']; NF = int(round(D * FPS))


def ls(i): return L[i]['s']
def le(i): return L[i]['e']
def wt(i, key, end=False):
    """Start (or end) of the first word in line i that starts with `key` (case-insensitive)."""
    for w in L[i]['words']:
        if w['w'].lower().strip('.,?').startswith(key.lower()): return w['e'] if end else w['s']
    raise KeyError((i, key))


# ------------------------------------------------------------------ helpers
def cl(x, a=0., b=1.): return a if x < a else (b if x > b else x)
def ease(x): x = cl(x); return x * x * (3 - 2 * x)
def eio(x): x = cl(x); return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2
def env(t, a, b, fi=.3, fo=.3): return min(ease((t - a) / fi), 1 - ease((t - b) / fo)) if fo > 0 else ease((t - a) / fi)
def vec(lat, lon): return earth.vec(lat, lon)
def anti_lon(h): return earth.latlon(-earth.sun_dir(earth.T0 + timedelta(hours=h)))[1]


def slerp(a, b, u):
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na < 1e-9 or nb < 1e-9: return a * (1 - u) + b * u
    ua, ub = a / na, b / nb; d = cl(float(ua @ ub), -1, 1); om = math.acos(d)
    if om < 1e-6: v = ua
    else: v = (math.sin((1 - u) * om) * ua + math.sin(u * om) * ub) / math.sin(om)
    return v * (na * (nb / na) ** u)


def cam_pt(P, T, roll=0.0):
    f = T - P; f = f / np.linalg.norm(f)
    up = np.array([0, 0, 1.]); r = np.cross(f, up)
    if np.linalg.norm(r) < 1e-6: r = np.array([0, 1., 0])
    r /= np.linalg.norm(r); u = np.cross(r, f)
    if roll:
        a = math.radians(roll); r, u = r * math.cos(a) + u * math.sin(a), -r * math.sin(a) + u * math.cos(a)
    return P, f, r, u


# ------------------------------------------------------------------ the shots
KIR = (1.88, -157.40)
APIA = (-13.83, -171.76); SAMOA_C = (-13.75, -172.15); TUT = (-14.30, -170.70)
SAM_SHORE = (-14.052, -171.441); AS_SHORE = (-14.319, -170.831)
BAKER = (0.195, -176.477); HOWL = (0.807, -176.618)
JAPAN = (36.2, 138.3); NZ = (-40.9, 174.9)

def T_SWEEP0(): return wt(0, 'midnight')
def T_SWEEP1(): return le(0) + .05
def T_REW(): return (le(0) + ls(1)) / 2 + .05
def T_ASAM(): return max(wt(4, 'waits') + 1.1, le(4) - .15)


def story_h(t):
    """Hours since the first 2027 midnight (Kiritimati), the film's clock."""
    if t < T_SWEEP0(): return -0.06 + 1.66 * (t / T_SWEEP0()) ** 1.3
    if t < T_SWEEP1(): return 1.6 + 24.5 * eio((t - T_SWEEP0()) / (T_SWEEP1() - T_SWEEP0()))
    r0, r1 = T_SWEEP1(), ls(1) - .05
    if t < r1: return 26 + (-0.35 - 26) * ease((t - r0) / (r1 - r0))
    tc = wt(2, 'christmas')
    if t < tc: return -0.35 + 0.35 * ease((t - wt(2, 'neither', True)) / (tc - wt(2, 'neither', True)))
    tb0, tb1 = wt(2, 'beats'), wt(2, 'hour', True) + .2
    if t < tb0: return 0.0
    if t < ls(3): return min(1.0, 0.0 + 0.95 * ease((t - tb0) / (tb1 - tb0)))
    ts = wt(4, 'celebrates')
    if t < ts: return 0.95 + 0.05 * ease((t - ls(4)) / (ts - ls(4)))
    tw0, tw1 = wt(4, 'waits'), T_ASAM()
    if t < tw0: return 1.0
    if t < ls(5): return 1.0 + 24.0 * eio((t - tw0) / (tw1 - tw0))
    if t < ls(6): return 25.0
    tl0, tl1 = wt(6, 'two'), wt(6, 'two') + .6
    return 25.0 + 1.0 * ease((t - (tl0 - .9)) / (tl1 - (tl0 - .9)))


def utc(t): return earth.T0 + timedelta(hours=story_h(t))


# camera states: (P position vector, T look-at vector, fov)
def CS_globe(h, extra=0.0, dist=4.0):
    lon = anti_lon(h) + 30 + extra
    return vec(6, lon) * dist, np.zeros(3), 55.0
CS_ASIA = (vec(-3, 156) * 3.75, vec(-14, 156) * 0.30, 55.0)
CS_KIR = (vec(-3.0, -157.8) * 1.16, vec(*KIR), 46.0)
CS_NZKIR = (vec(-24, -176) * 2.9, vec(-40, -178) * 0.6, 55.0)
CS_SAMOA = (vec(-15.9, -171.45) * 1.06, vec(-13.85, -171.45), 56.0)
CS_IDL = (vec(-16.6, -171.3) * 1.30, vec(-16.6, -171.3) * 0.0, 50.0)
CS_BAKER = (vec(-2.5, -176.55) * 1.04, vec(0.0, -176.55), 50.0)


def mix(a, b, u):
    u = cl(u)
    return slerp(a[0], b[0], u), a[1] * (1 - u) + b[1] * u, a[2] * (1 - u) + b[2] * u


def cam_state(t):
    h = story_h(t)
    if t < T_SWEEP1():
        k = min(1.0, t / T_SWEEP0()); drift = 14 * k
        return CS_globe(h, drift - 14, 4.6 - 0.6 * ease(k))
    if t < ls(1) + .1:
        u = eio((t - T_SWEEP1()) / (ls(1) + .1 - T_SWEEP1()))
        return mix(CS_globe(26), CS_ASIA, u)
    tn = wt(2, 'neither') + .05
    if t < tn: return mix(CS_ASIA, (CS_ASIA[0] * .92, CS_ASIA[1], CS_ASIA[2]), ease((t - (ls(1) + .1)) / (tn - ls(1) - .1)))
    tk = wt(2, 'christmas') + .1
    if t < tk: return mix((CS_ASIA[0] * .92, CS_ASIA[1], CS_ASIA[2]), CS_KIR, eio((t - tn) / (tk - tn)))
    tb = wt(2, 'beats') - .1
    if t < tb: return CS_KIR
    t3 = ls(3) - .05; tz = wt(2, 'new', True) + .1
    if t < tz: return mix(CS_KIR, CS_NZKIR, eio((t - tb) / (tz - tb)))
    if t < t3: return CS_NZKIR
    t4 = wt(3, 'two') + .1
    if t < t4: return mix(CS_NZKIR, CS_SAMOA, eio((t - t3) / (t4 - t3)))
    t5 = min(ls(5) + .5, wt(5, 'jumped') - .8)
    if t < t5:
        k = (t - t4) / (t5 - t4)
        P, T, f = CS_SAMOA
        return P * (1 - .004 * ease(k)), T, f - 6.0 * ease(k)
    t6 = wt(5, 'jumped') - .1
    if t < t6: return mix((CS_SAMOA[0] * .996, CS_SAMOA[1], CS_SAMOA[2] - 6.0), CS_IDL, eio((t - t5) / (t6 - t5)))
    t7 = ls(6) + .05
    if t < t7: return CS_IDL[0] * (1 - .02 * ease((t - t6) / (t7 - t6))), CS_IDL[1], CS_IDL[2]
    t8 = wt(6, 'two') - .1
    if t < t8:
        u = (t - t7) / (t8 - t7); MID = (vec(-6, -174.5) * 1.9, vec(-3, -175) * 0.3, 52.0)
        return mix(CS_IDL, MID, eio(u / .5)) if u < .5 else mix(MID, CS_BAKER, eio((u - .5) / .5))
    t9 = le(6) + .25
    if t < t9: return CS_BAKER[0] * (1 + .01 * (t - t8)), CS_BAKER[1], CS_BAKER[2]
    return mix(CS_BAKER, CS_globe(-0.06, -14, 4.6), eio((t - t9) / (D - .7 - t9)))


def camera_and_fov(t):
    P, T, fov = cam_state(t)
    return cam_pt(P, T), fov


# ------------------------------------------------------------------ text
FONT = 'Oswald'
GOLD = (1.0, .80, .32)


def _font(c, size, bold=True):
    c.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)


def text(c, st, x, y, size, rgb=(1, 1, 1), a=1.0, bold=True, anchor='c', halo=.6):
    if a <= .01 or not st: return 0
    _font(c, size, bold)
    xb, yb, w, h, xa, ya = c.text_extents(st)
    xx = x - w / 2 - xb if anchor == 'c' else (x - xb if anchor == 'l' else x - w - xb)
    if halo:
        c.move_to(xx, y); c.text_path(st); c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.set_source_rgba(0, 0, 0, halo * a); c.set_line_width(size * .22); c.stroke()
    c.move_to(xx, y); c.set_source_rgba(*rgb, a); c.show_text(st)
    return w


def rich(c, st, gold, x, y, size, a=1.0):
    """Centered line where the `gold` substring is drawn in gold."""
    if a <= .01: return
    _font(c, size)
    full = c.text_extents(st)[4]
    x0 = x - full / 2
    if gold and gold in st:
        i = st.index(gold); parts = [(st[:i], (1, 1, 1)), (gold, GOLD), (st[i + len(gold):], (1, 1, 1))]
    else: parts = [(st, (1, 1, 1))]
    for s, col in parts:
        if not s: continue
        c.move_to(x0, y); c.text_path(s); c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.set_source_rgba(0, 0, 0, .7 * a); c.set_line_width(size * .24); c.stroke()
        c.move_to(x0, y); c.set_source_rgba(*col, a); c.show_text(s)
        x0 += c.text_extents(s)[4]


def pill(c, x, y, w, h, fill, edge, a, lw=2.5):
    r = h / 2
    c.new_path(); c.arc(x - w / 2 + r, y, r, math.pi / 2, 3 * math.pi / 2); c.arc(x + w / 2 - r, y, r, -math.pi / 2, math.pi / 2); c.close_path()
    c.set_source_rgba(*fill, a); c.fill_preserve(); c.set_source_rgba(*edge, a); c.set_line_width(lw); c.stroke()


def cap_chunks():
    out = []
    for i, chunks in enumerate(CAPS):
        ws = L[i]['words']; k = 0
        for disp, n, gold in chunks:
            s = ws[k]['s']; e = ws[min(k + n, len(ws)) - 1]['e']; k += n
            out.append((s, e, disp, gold, i))
        assert k == len(ws), (i, k, len(ws))
    # hold each chunk until the next one starts (no gaps inside a line)
    res = []
    for j, (s, e, d, g, i) in enumerate(out):
        nxt = out[j + 1][0] if j + 1 < len(out) and out[j + 1][4] == i else e + .25
        res.append((s, max(e, nxt), d, g))
    return res


CAPCH = None


# ------------------------------------------------------------------ fireworks
class Burst:
    def __init__(s, t0, where, scale, col, seed, n=70, world=True):
        s.t0, s.where, s.scale, s.col, s.world = t0, where, scale, col, world
        rng = np.random.default_rng(seed)
        s.a = rng.uniform(0, 2 * math.pi, n); s.v = rng.uniform(.55, 1.0, n) ** .5
        s.tw = rng.uniform(0, 6.28, n); s.life = rng.uniform(1.1, 1.8, n)


PALETTE = [(1.0, .82, .35), (1.0, .55, .45), (1.0, .95, .80), (.55, .85, 1.0), (1.0, .65, .25), (.85, .60, 1.0)]


def draw_burst(c, b, t, x, y):
    dt = t - b.t0
    if dt < 0 or dt > 2.0: return
    R = b.scale
    if dt < .18:  # flash
        g = cairo.RadialGradient(x, y, 0, x, y, R * .9)
        g.add_color_stop_rgba(0, 1, .95, .8, .9 * (1 - dt / .18)); g.add_color_stop_rgba(1, 1, .8, .4, 0)
        c.set_source(g); c.arc(x, y, R * .9, 0, 6.2832); c.fill()
    k = 1 - math.exp(-dt * 3.2)
    for i in range(len(b.a)):
        if dt > b.life[i]: continue
        fade = (1 - dt / b.life[i]) ** 1.3 * (.65 + .35 * math.sin(b.tw[i] + dt * 22))
        r1 = R * b.v[i] * k; r0 = R * b.v[i] * (1 - math.exp(-max(0, dt - .09) * 3.2))
        gy = R * .35 * dt * dt
        x1, y1 = x + r1 * math.cos(b.a[i]), y + r1 * math.sin(b.a[i]) + gy
        x0, y0 = x + r0 * math.cos(b.a[i]), y + r0 * math.sin(b.a[i]) + gy * .8
        c.set_source_rgba(*b.col, fade); c.set_line_width(max(1.2, R * .022))
        c.move_to(x0, y0); c.line_to(x1, y1); c.stroke()
        c.set_source_rgba(1, 1, .95, fade); c.arc(x1, y1, max(1.0, R * .016), 0, 6.2832); c.fill()


@functools.lru_cache(1)
def city_pts(): return {int(k): v for k, v in json.load(open(os.path.join(HERE, 'citypts.json'))).items()}


@functools.lru_cache(1)
def bursts():
    """All fireworks in the film, decided once (deterministic)."""
    B = []; rng = np.random.default_rng(43)
    # zone sparkles while midnight sweeps the globe
    hs = [story_h(f / FPS) for f in range(NF)]
    ZH = earth.ZH; cp = city_pts()
    for f in range(1, NF):
        t = f / FPS
        if not (0 <= t <= T_SWEEP1()): continue
        lo, hi = hs[f - 1], hs[f]
        for z in np.nonzero((ZH > lo) & (ZH <= hi))[0]:
            for j, (la, lo_, v) in enumerate(cp.get(int(z), [])[:7]):
                B.append(Burst(t + .04 * j, (la, lo_), 16 + 20 * v, PALETTE[rng.integers(6)], int(rng.integers(1e9)), n=26))
    # opening tease: the very first fireworks of 2027 flash somewhere in the Pacific (unlabelled)
    t_first = next((f / FPS for f in range(1, NF) if hs[f - 1] < 0 <= hs[f]), None)
    if t_first is not None:
        for j in range(4): B.append(Burst(-.25 + .22 * j, (KIR[0] + .5 * j - .7, KIR[1] - .4 * j + .4), 70 + 10 * j, PALETTE[j], 50 + j, n=60))
    tk = wt(2, 'christmas')
    for j in range(7):
        B.append(Burst(tk + .02 + .26 * j, (KIR[0] + 1.6 + rng.normal(0, .35), KIR[1] + rng.normal(0, .8)), 200 + 50 * rng.random(), PALETTE[j % 6], 100 + j, n=120))
    # New Zealand at +1 h
    tnz = wt(2, 'beats') + .55
    for j, (la, lo_, v) in enumerate(city_pts().get(int(earth.ZONE[int((90 - NZ[0]) / 180 * earth.ZONE.shape[0]), int((NZ[1] + 180) / 360 * earth.ZONE.shape[1])]), [])[:8]):
        B.append(Burst(tnz + .08 * j, (la, lo_), 26 + 18 * v, PALETTE[j % 6], 200 + j, n=40))
    ts = wt(4, 'celebrates')
    for j in range(7):
        B.append(Burst(ts + .05 + .28 * j, (-13.75 + rng.normal(0, .1), -172.0 - abs(rng.normal(0, .25))), 110 + 40 * rng.random(), PALETTE[j % 6], 300 + j, n=90))
    ta = T_ASAM()
    for j in range(5):
        B.append(Burst(ta + .05 + .25 * j, (TUT[0] + rng.normal(0, .05), TUT[1] + rng.normal(0, .12)), 110 + 30 * rng.random(), PALETTE[(j + 2) % 6], 400 + j, n=80))
    tb = wt(6, 'two') + .45
    for j in range(2):
        B.append(Burst(tb + .4 * j, [BAKER, HOWL][j], 70, (.75, .85, 1.0), 500 + j, n=46))
    B.append(Burst(wt(6, 'lives'), (0.5, -176.55), 150, (1.0, .82, .35), 510, n=110))
    return B


# ------------------------------------------------------------------ date line
@functools.lru_cache(1)
def idl_parts():
    import shapefile
    r = shapefile.Reader(os.path.join(HERE, 'data', 'ne_10m_geographic_lines'))
    for s, rec in zip(r.shapes(), r.records()):
        if 'Date' in rec.as_dict()['name']:
            pts = s.points; parts = list(s.parts) + [len(pts)]
            return [np.array(pts[parts[i]:parts[i + 1]]) for i in range(len(parts) - 1)]


def idl_samoa(u):
    """The southern date-line section near Samoa; u=0 as drawn before 2011 (simplified), u=1 today."""
    sec = [p for p in idl_parts() if p[:, 1].min() < -11 and p[:, 1].max() > -6][0]
    new = sec.copy()
    old = new.copy()
    # before 2011 the line ran west of Samoa and Tokelau (simplified): move the -169.4..-172.5 jog to -174.5
    for k, (lo, la) in enumerate(new):
        if -15.01 <= la <= -5.83 and lo <= -169.3:
            old[k, 0] = -174.5 if la < -6.0 else lo + (-174.5 - lo) * cl((-5.84 - la) / .16)
    return old * (1 - u) + new * u


def project(cam, fov, lat, lon):
    return earth.project(cam, fov, W, H, lat, lon)


def draw_polyline_geo(c, cam, fov, pts, rgba, lw, glow=0):
    segs, cur = [], []
    for lo, la in pts:
        p = project(cam, fov, la, lo)
        if p is None or not p[2]:
            if len(cur) > 1: segs.append(cur)
            cur = []; continue
        cur.append(p[:2])
    if len(cur) > 1: segs.append(cur)
    for sg in segs:
        for wid, al in ([(lw * 4, .18), (lw * 2, .35)] if glow else []) + [(lw, 1.0)]:
            c.new_path(); c.move_to(*sg[0])
            for q in sg[1:]: c.line_to(*q)
            c.set_source_rgba(rgba[0], rgba[1], rgba[2], rgba[3] * al); c.set_line_width(wid); c.set_line_cap(cairo.LINE_CAP_ROUND)
            c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()


@functools.lru_cache(1)
def islands(): return json.load(open(os.path.join(HERE, 'islands.json')))


def draw_island(c, cam, fov, name, near, fill, edge, a, lw=2.0, maxd=1.5):
    for poly in islands()[name]:
        ring = np.array(poly[0])
        cx, cy = ring.mean(0)
        if abs(cy - near[0]) > maxd or abs(((cx - near[1] + 180) % 360) - 180) > maxd: continue
        pts = [project(cam, fov, la, lo) for lo, la in ring]
        if any(p is None or not p[2] for p in pts): continue
        c.new_path(); c.move_to(*pts[0][:2])
        for p in pts[1:]: c.line_to(*p[:2])
        c.close_path()
        c.set_source_rgba(*fill, a); c.fill_preserve(); c.set_source_rgba(*edge, a); c.set_line_width(lw); c.stroke()


def ring_at(c, x, y, r, rgb, a, lw=4):
    c.new_path(); c.set_source_rgba(*rgb, a); c.set_line_width(lw); c.arc(x, y, r, 0, 6.2832); c.stroke()
    c.new_path(); c.set_source_rgba(*rgb, a * .3); c.set_line_width(lw * 3); c.arc(x, y, r + lw * 1.5, 0, 6.2832); c.stroke()


def tag(c, x, y, title, sub, a, col=(1, 1, 1), size=40, subcol=GOLD):
    text(c, title, x, y, size, col, a)
    if sub: text(c, sub, x, y + size * .9, size * .62, subcol, a, bold=False)


# ------------------------------------------------------------------ overlay
def overlay(t, cam, fov, h):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    # --- fireworks (under the text)
    c.set_operator(cairo.OPERATOR_ADD)
    for b in bursts():
        if not (b.t0 - .05 <= t <= b.t0 + 2.0): continue
        p = project(cam, fov, *b.where)
        if p is None or not p[2]: continue
        draw_burst(c, b, t, p[0], p[1])
    c.set_operator(cairo.OPERATOR_OVER)

    # --- top shade for readability, then question + progress
    gr = cairo.LinearGradient(0, 0, 0, 420); gr.add_color_stop_rgba(0, 0, 0, 0, .55); gr.add_color_stop_rgba(1, 0, 0, 0, 0)
    c.set_source(gr); c.rectangle(0, 0, W, 420); c.fill()
    last = t >= ls(6) - .1
    qa = 1.0
    q = 'WHO GETS 2027 LAST?' if last else 'WHO GETS 2027 FIRST?'
    pop = 1 + .08 * math.sin(math.pi * cl((t - (ls(6) - .1)) / .35)) if last else 1
    c.save(); c.translate(W / 2, 205); c.scale(pop, pop)
    rich(c, q, '2027', 0, 0, 74, qa)
    c.restore()
    # 26-hour bar
    x0, x1, yb = 150, 930, 290
    c.set_source_rgba(1, 1, 1, .28); c.set_line_width(4); c.move_to(x0, yb); c.line_to(x1, yb); c.stroke()
    hh = cl(h, 0, 26); xc = x0 + (x1 - x0) * hh / 26
    if h >= 0:
        c.set_source_rgba(*GOLD, .95); c.set_line_width(6); c.move_to(x0, yb); c.line_to(xc, yb); c.stroke()
    for xx in (x0, x1):
        c.set_source_rgba(1, 1, 1, .7); c.arc(xx, yb, 6, 0, 6.2832); c.fill()
    text(c, 'FIRST', x0, yb + 42, 26, (1, 1, 1), .75, bold=False)
    text(c, 'LAST', x1, yb + 42, 26, (1, 1, 1), .75, bold=False)
    g = cairo.RadialGradient(xc, yb, 0, xc, yb, 26); g.add_color_stop_rgba(0, 1, .9, .6, .9); g.add_color_stop_rgba(1, 1, .8, .3, 0)
    c.set_source(g); c.arc(xc, yb, 26, 0, 6.2832); c.fill()
    lab = 'NOT YET' if h < -0.02 else f'+{max(h, 0):.0f} H' if h < 25.98 else '+26 H'
    text(c, lab, min(max(xc, 210), 870), yb - 26, 30, GOLD if h >= 0 else (1, 1, 1), .95)

    # --- per-shot labels
    # S1: "26 HOURS" under the globe during the sweep
    a = env(t, wt(0, 'twenty', False) if False else T_SWEEP0() + .2, T_SWEEP1() - .1, .3, .3)
    # S2: pins on Japan and New Zealand
    for key, pos, name in (('japan', JAPAN, 'JAPAN?'), ('new', NZ, 'NEW ZEALAND?')):
        t0 = wt(1, key); t1 = wt(2, 'neither', True) + .55
        a = env(t, t0 - .05, t1, .2, .25)
        if a > .01:
            p = project(cam, fov, *pos)
            if p and p[2]:
                x, y = p[:2]
                popr = 1 + .3 * math.exp(-max(0, t - t0) * 6)
                ring_at(c, x, y, 16 * popr, (1, 1, 1), a)
                text(c, name, x, y - 40, 46, (1, 1, 1), a)
                xa = env(t, wt(2, 'neither'), t1, .15, .25)
                if xa > .01:
                    c.set_source_rgba(1, .3, .3, xa); c.set_line_width(9); c.set_line_cap(cairo.LINE_CAP_ROUND)
                    c.move_to(x - 24, y - 24); c.line_to(x + 24, y + 24); c.move_to(x + 24, y - 24); c.line_to(x - 24, y + 24); c.stroke()
    # guess beat: a pulsing question while the viewer picks
    ga = env(t, wt(1, 'new', True) - .05, wt(2, 'neither') + .05, .15, .15)
    if ga > .01:
        pz = 1 + .06 * math.sin(t * 14)
        c.save(); c.translate(W / 2, 850); c.scale(pz, pz)
        pill(c, 0, 0, 380, 96, (.05, .06, .10), GOLD, .94 * ga, 3)
        text(c, 'YOUR GUESS?', 0, 20, 54, GOLD, ga, halo=0)
        c.restore()
    # S3: Kiritimati
    tk = wt(2, 'christmas')
    a = env(t, tk - .35, ls(3) + .1, .25, .3)
    if a > .01:
        p = project(cam, fov, *KIR)
        if p and p[2]:
            x, y = p[:2]
            a *= cl((y - 560) / 120)
        if p and p[2] and a > .01:
            draw_island(c, cam, fov, 'Kiribati', KIR, (1, .85, .45), (1, .95, .7), a * (.35 + .65 * (h >= 0)), maxd=.6)
            ring_at(c, x, y, 34 + 6 * math.sin(t * 6), GOLD if h >= 0 else (1, 1, 1), a)
            tag(c, x, y + 190, 'KIRITIMATI', 'CHRISTMAS ISLAND \u00b7 KIRIBATI', a, size=54)
            fa = env(t, tk, ls(3) + .1, .2, .3)
            pill(c, x, y + 92, 330, 62, (.85, .62, .18), (1, .9, .5), .92 * fa)
            text(c, 'FIRST \u00b7 UTC+14', x, y + 104, 34, (.08, .06, .02), fa, halo=0)
    ca = env(t, wt(2, 'tiny') - .1, wt(2, 'christmas') + .55, .25, .3)
    if ca > .01:
        secs = (t - tk) * 1.0
        clk = '00:00:00' if secs >= 0 else f'23:59:{60 + int(math.floor(secs)):02d}'
        pill(c, W / 2, 520, 420, 84, (.05, .06, .10), GOLD if secs >= 0 else (1, 1, 1), .92 * ca, 3)
        text(c, clk, W / 2, 540, 56, GOLD if secs >= 0 else (1, 1, 1), ca, halo=0)
        text(c, '1 JAN 2027' if secs >= 0 else '31 DEC 2026', W / 2, 600, 30, GOLD if secs >= 0 else (.8, .85, .95), ca)
    # S3b: +1 hour at New Zealand
    a = env(t, wt(2, 'new', True) - .1, ls(3) + .2, .3, .3)
    if a > .01:
        p = project(cam, fov, *NZ)
        if p and p[2]:
            x, y = p[:2]
            pill(c, x, y - 70, 250, 58, (.06, .08, .14), (1, .9, .5), .9 * a)
            text(c, '+1 HOUR', x, y - 58, 34, GOLD, a, halo=0)
            text(c, 'NEW ZEALAND', x, y + 60, 34, (1, 1, 1), a)
    # S4/S5: Samoa and American Samoa
    t40 = wt(3, 'two') - .25; t5 = min(ls(5) + .5, wt(5, 'jumped') - .8)
    a = env(t, t40, t5, .35, .25)
    if a > .01:
        sam_on = h >= 1.0; as_on = h >= 25.0
        draw_island(c, cam, fov, 'Samoa', SAMOA_C, (1, .78, .35) if sam_on else (.30, .36, .45), (1, .95, .7) if sam_on else (.8, .85, .95), a * (.75 if sam_on else .85), lw=3)
        draw_island(c, cam, fov, 'American Samoa', TUT, (1, .78, .35) if as_on else (.30, .36, .45), (1, .95, .7) if as_on else (.8, .85, .95), a * (.75 if as_on else .85), lw=3, maxd=.8)
        ps = project(cam, fov, -13.55, -172.15); pa = project(cam, fov, -14.0, -170.70)
        if ps and pa:
            tag(c, ps[0], ps[1] - 150, 'SAMOA', '2027' if sam_on else '2026', a, size=56, subcol=GOLD if sam_on else (.75, .8, .9))
            tag(c, pa[0], pa[1] - 120, 'AMERICAN SAMOA', '2027' if as_on else '2026', a, size=46, subcol=GOLD if as_on else (.75, .8, .9))
        # ruler between the closest shores
        ra = env(t, wt(4, 'seventy') - .1, t5 - .2, .3, .3)
        p1 = project(cam, fov, *SAM_SHORE); p2 = project(cam, fov, *AS_SHORE)
        if ra > .01 and p1 and p2:
            c.set_source_rgba(1, 1, 1, ra); c.set_line_width(4); c.set_dash([14, 10]); c.move_to(*p1[:2]); c.line_to(*p2[:2]); c.stroke(); c.set_dash([])
            mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
            pill(c, mx, my + 64, 190, 56, (.06, .08, .14), (1, 1, 1), .9 * ra)
            text(c, '70 KM', mx, my + 76, 34, (1, 1, 1), ra, halo=0)
        # +24 hours clock chip
        ca = env(t, wt(4, 'waits') - .05, t5 - .2, .25, .3)
        if ca > .01:
            hrs = cl(h - 1, 0, 24)
            pill(c, W / 2, 540, 420, 76, (.06, .08, .14), GOLD, .92 * ca, 3)
            text(c, f'+{hrs:.0f} HOURS LATER' if hrs < 23.95 else '+24 HOURS LATER', W / 2, 556, 42, GOLD, ca, halo=0)
    # S6: the date line and the lost Friday
    a = env(t, min(ls(5) + .5, wt(5, 'jumped') - .8) + .35, ls(6) + .2, .35, .35)
    if a > .01:
        u = ease((t - wt(5, 'jumped')) / .9)
        draw_polyline_geo(c, cam, fov, idl_samoa(u), (1, .35, .35, a), 4.5, glow=1)
        for p in idl_parts():
            if p[:, 1].min() < -11 and p[:, 1].max() > -6: continue
            draw_polyline_geo(c, cam, fov, p, (1, .35, .35, a), 4.5, glow=1)
        pdl = project(cam, fov, -18.5, -172.5)
        if pdl: text(c, 'DATE LINE', pdl[0] - 22, pdl[1], 38, (1, .55, .55), a, anchor='r')
        ps = project(cam, fov, -13.45, -172.2); pa = project(cam, fov, -14.0, -170.7)
        if ps: text(c, 'SAMOA', ps[0], ps[1] - 34, 44, (1, 1, 1), a)
        if pa: text(c, 'AM. SAMOA', pa[0] + 10, pa[1] + 70, 36, (1, 1, 1), a)
        draw_island(c, cam, fov, 'Samoa', SAMOA_C, (.95, .9, .8), (1, 1, 1), a * .9, lw=1.5)
        draw_island(c, cam, fov, 'American Samoa', TUT, (.95, .9, .8), (1, 1, 1), a * .9, lw=1.5, maxd=.8)
        ya = env(t, ls(5), ls(6) + .2, .3, .3)
        pill(c, W / 2, 420, 240, 70, (.06, .08, .14), (1, .55, .55), .9 * ya)
        text(c, '2011', W / 2, 438, 48, (1, .75, .75), ya, halo=0)
        if u > 0.02 and u < .98:
            ff = math.sin(math.pi * u)
            p = project(cam, fov, *APIA)
            if p:
                gg = cairo.RadialGradient(p[0], p[1], 0, p[0], p[1], 160); gg.add_color_stop_rgba(0, 1, .9, .8, .7 * ff); gg.add_color_stop_rgba(1, 1, .5, .4, 0)
                c.set_source(gg); c.arc(p[0], p[1], 160, 0, 6.2832); c.fill()
        calendar(c, t)
    # S7: Baker and Howland
    a = env(t, wt(6, 'two') - .5, le(6) + .25, .35, .35)
    if a > .01:
        for pos, nm, dy in ((BAKER, 'BAKER', 60), (HOWL, 'HOWLAND', -60)):
            p = project(cam, fov, *pos)
            if p and p[2]:
                on = h >= 26
                ring_at(c, p[0], p[1], 22 + 3 * math.sin(t * 5), GOLD if on else (1, 1, 1), a)
                text(c, nm, p[0] + 44, p[1] + 14, 40, (1, 1, 1), a, anchor='l')
        pb = project(cam, fov, *BAKER)
        if pb:
            na = env(t, wt(6, 'nobody') - .1, le(6) + .25, .25, .3)
            pill(c, W / 2, 520, 470, 76, (.06, .08, .14), (.75, .85, 1.0), .92 * na)
            text(c, 'LAST \u00b7 UTC\u221212 \u00b7 POPULATION 0', W / 2, 534, 36, (.85, .92, 1.0), na, halo=0)

    # --- captions
    global CAPCH
    if CAPCH is None: CAPCH = cap_chunks()
    for (s0, s1, d, gold) in CAPCH:
        if s0 - .02 <= t < s1:
            k = cl((t - s0) / .12)
            c.save(); c.translate(W / 2, 1450); sc = .9 + .1 * ease(k); c.scale(sc, sc)
            rich(c, d, gold, 0, 0, 84, 1.0)
            c.restore()
            break
    # --- credit line
    text(c, 'REAL EARTH: NASA \u00b7 TIME ZONES: \u00a9 OPENSTREETMAP CONTRIBUTORS', W / 2, H - 60, 20, (1, 1, 1), .45, bold=False, halo=0)
    s.flush()
    return s


def calendar(c, t):
    a = env(t, wt(5, 'friday') - .15, ls(6) + .15, .3, .3)
    if a <= .01: return
    x, y, w, h = W / 2, 1180, 700, 250
    c.save(); c.translate(x, y + 40 * (1 - ease((t - wt(5, 'friday') + .15) / .3))); zz = 1 + .06 * cl((t - wt(5, 'friday')) / 2.5); c.scale(zz, zz)
    c.new_path(); r = 22
    c.arc(-w / 2 + r, -h / 2 + r, r, math.pi, 1.5 * math.pi); c.arc(w / 2 - r, -h / 2 + r, r, 1.5 * math.pi, 2 * math.pi)
    c.arc(w / 2 - r, h / 2 - r, r, 0, .5 * math.pi); c.arc(-w / 2 + r, h / 2 - r, r, .5 * math.pi, math.pi); c.close_path()
    c.set_source_rgba(.96, .95, .92, .96 * a); c.fill()
    c.rectangle(-w / 2, -h / 2 + 20, w, 46); c.set_source_rgba(.75, .18, .18, a); c.fill()
    c.arc(-w / 2 + 22, -h / 2 + 22, 22, math.pi, 1.5 * math.pi); c.arc(w / 2 - 22, -h / 2 + 22, 22, 1.5 * math.pi, 2 * math.pi); c.close_path(); c.fill()
    text(c, 'DECEMBER 2011 \u00b7 SAMOA', 0, -h / 2 + 52, 34, (1, 1, 1), a, halo=0)
    days = [('THU', '29'), ('FRI', '30'), ('SAT', '31')]
    tn = wt(5, 'never'); gone = ease((t - tn) / .45)
    for k, (dn, dd) in enumerate(days):
        cx = (k - 1) * 220
        al = a * (1 - .85 * gone if k == 1 else 1)
        dy = 60 * gone if k == 1 else 0
        text(c, dn, cx, -h / 2 + 118 + dy, 32, (.35, .35, .38), al, halo=0)
        text(c, dd, cx, -h / 2 + 205 + dy, 90, (.12, .12, .14) if k != 1 else (.75, .18, .18), al, halo=0)
    if gone > .01:
        c.set_source_rgba(.85, .15, .15, a * gone); c.set_line_width(10); c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.move_to(-80, -40); c.line_to(80, 100); c.move_to(80, -40); c.line_to(-80, 100); c.stroke()
    c.restore()


def composite(rgb, s):
    a = np.frombuffer(s.get_data(), np.uint8).reshape(H, W, 4)
    al = a[..., 3:4].astype(np.float32) / 255
    over = a[..., 2::-1].astype(np.float32)  # BGRA premultiplied -> RGB
    return np.clip(rgb.astype(np.float32) * (1 - al) + over, 0, 255).astype(np.uint8)


def glow(img, s):
    """Bloom for the fireworks and bright text: quarter-size blur of the overlay added back."""
    a = np.frombuffer(s.get_data(), np.uint8).reshape(H, W, 4)[..., 2::-1]
    q = cv2.resize(a, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    q = cv2.GaussianBlur(q, (0, 0), 6)
    q = cv2.resize(q, (W, H), interpolation=cv2.INTER_LINEAR)
    return cv2.addWeighted(img, 1.0, q, .55, 0)


# ------------------------------------------------------------------ one frame
def zone_arrays(h, t):
    g, en = earth.zone_state(h)
    names = [n for n, _ in earth.ZONES]
    for i, n in enumerate(names):
        if n.startswith('Etc/'): g[i + 1] = 0
    return g, en


def render_raw(t):
    h = story_h(t)
    cam, fov = camera_and_fov(t)
    g, en = zone_arrays(h, t)
    dist = float(np.linalg.norm(cam[0]))
    far = cl((dist - 1.35) / 1.0)            # 0 close-up .. 1 whole globe
    img = earth.render(W, H, cam, fov, earth.T0 + timedelta(hours=h), g * far, en, border=.9 * far, linew=2.4,
                       lights=2.4, night=.11 + .10 * (1 - far), atmo=1.0, stars=1.0)
    s = overlay(t, cam, fov, h)
    out = composite(img, s)
    out = glow(out, s)
    return out


@functools.lru_cache(1)
def _frame0(): return render_raw(0.0)


def shake(img, t):
    dt = t - wt(2, 'christmas')
    if not (0 <= dt < .55): return img
    a = (1 - dt / .55) ** 2; dx = 14 * a * math.sin(dt * 71); dy = 10 * a * math.cos(dt * 53); z = 1 + .03 * a
    M = np.float32([[z, 0, (1 - z) * W / 2 + dx], [0, z, (1 - z) * H / 2 + dy]])
    return cv2.warpAffine(img, M, (W, H), borderMode=cv2.BORDER_REFLECT)


def render(t):
    img = shake(render_raw(t), t)
    if t > D - .7:
        u = eio((t - (D - .7)) / .7 * (NF / (NF - 1)))
        img = cv2.addWeighted(img, 1 - u, _frame0(), u, 0)
    return img


if __name__ == '__main__':
    if sys.argv[1] == 'stills':
        ts = [float(x) for x in sys.argv[2].split(',')]
        ims = [cv2.resize(render(t), (360, 640)) for t in ts]
        rows = [np.hstack(ims[i:i + 6] + [np.zeros_like(ims[0])] * (6 - len(ims[i:i + 6]))) for i in range(0, len(ims), 6)]
        cv2.imwrite(sys.argv[3], cv2.cvtColor(np.vstack(rows), cv2.COLOR_RGB2BGR))
    elif sys.argv[1] == 'frames':
        a, b, outd = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
        os.makedirs(outd, exist_ok=True)
        for f in range(a, min(b, NF)):
            p = os.path.join(outd, f'{f:05d}.jpg')
            if os.path.exists(p): continue
            cv2.imwrite(p + '.tmp.jpg', cv2.cvtColor(render(f / FPS), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 93])
            os.replace(p + '.tmp.jpg', p)
    elif sys.argv[1] == 'info':
        print('D', D, 'NF', NF)
        for i, l in enumerate(L): print(i, round(l['s'], 2), round(l['e'], 2), LINES[i][:50])
