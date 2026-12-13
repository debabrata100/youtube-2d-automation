"""The two launch Shorts of long video 1 ("night", "suns"): their own shot functions (vertical, 1080 x 1920).

Shot functions read the Short's clock from api.NOW (seconds into the Short) and anchors with at(), because their
moves are timed to the narration, not to the shot's start. Everything generic comes from the toolkit.
"""
import os, sys, math, functools, importlib.util, numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, os.path.join(ROOT, 'scripts', 'lv1'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'realsky'))
from longform import api
from longform.api import LAY, still, kb, darken, blend, put, at, ramp, ease, lerp, asset
import coldopen as CO, layers as LY, hero as HR

_spec = importlib.util.spec_from_file_location('lv1_plugins', os.path.join(os.path.dirname(HERE), 'plugins.py'))
LV1 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(LV1)      # the long video's Sun sprites
VW, VH = 1080, 1920
STATE = {'N': -1}


def setup(film):
    LAY.update(real=LY.real_sky(), centre=LY.centre_sky(), roof=LY.rooftop_wide())


# ------------------------------------------------------------------ vertical views (ported from scripts/lv1/shorts.py)
def vview(img2x, z, cx, cy, interp=cv2.INTER_AREA):
    k = z * VH / img2x.shape[0]; M = np.float32([[k, 0, VW / 2 - k * cx], [0, k, VH / 2 - k * cy]])
    return cv2.warpAffine(img2x, M, (VW, VH), flags=interp, borderMode=cv2.BORDER_REFLECT)

def rooftop_v(layer, z, cx, cy):
    sky = vview(LAY[layer], z, cx, cy); roof = vview(LAY['roof'], z, cx, cy, cv2.INTER_LINEAR)
    return LY.over(sky, roof)

@functools.lru_cache(maxsize=1)
def dark_v(): return darken(vview(LAY['real'], 1.0, 1700, 900), .3)

_caps = {}
def vclip(path, t, z0=1.0, z1=1.08, cx=.5, cy=.5, d=4.0):
    if path not in _caps: _caps[path] = [cv2.VideoCapture(asset(path)), -1, None]
    cap = _caps[path]; fps = cap[0].get(cv2.CAP_PROP_FPS) or 30; fi = int(t * fps)
    if fi != cap[1] + 1: cap[0].set(cv2.CAP_PROP_POS_FRAMES, fi)
    if fi != cap[1]:
        ok, fr = cap[0].read()
        if ok and 'JWST' in path: fr = CO.unlabel(fr)
        cap[2] = fr if ok else cap[2]; cap[1] = fi
    return kb(cap[2], t, d, z0, z1, (cx, cy), (cx, cy))

def crowd_v(t, t_grow, t_full, base):
    img = base.copy(); u = ease(ramp(t, t_grow, t_full)); N = max(1, int(round(LV1.NSUN ** u)))
    if N == 1:
        sp, a = LV1.big_sun(170); h = sp.shape[0]; X, Y = int(VW / 2 - h / 2), int(VH * .42 - h / 2)
        img[Y:Y + h, X:X + h] = (img[Y:Y + h, X:X + h] * (1 - a[..., None]) + sp * a[..., None]).astype(np.uint8); return img, N
    cols = int(math.ceil(math.sqrt(N * 9 / 16))); rows = int(math.ceil(N / cols))
    c = lerp(340, VW * 1.03, u) / cols; ci = int(min(64, max(3, round(c))))
    blk = np.tile(LV1.sun_sprite(ci), (rows, cols, 1)); last = N - (rows - 1) * cols
    if last < cols: blk[(rows - 1) * ci:, last * ci:] = 0
    sx = c / ci; vw = min(blk.shape[1], int(VW / sx) + 2); vh = min(blk.shape[0], int(VH / sx) + 2)
    ox, oy = (blk.shape[1] - vw) // 2, (blk.shape[0] - vh) // 2
    out = cv2.resize(blk[oy:oy + vh, ox:ox + vw], (max(1, int(round(vw * sx))), max(1, int(round(vh * sx)))), interpolation=cv2.INTER_AREA if sx < 1 else cv2.INTER_LINEAR)
    h, w = out.shape[:2]; X, Y = int(VW / 2 - w / 2), int(lerp(.42, .5, u) * VH - h / 2)
    a0, b0 = max(0, Y), max(0, X); a1, b1 = min(VH, Y + h), min(VW, X + w)
    img[a0:a1, b0:b1] = cv2.add(img[a0:a1, b0:b1], out[a0 - Y:a1 - Y, b0 - X:b1 - X]); return img, N

def gravity_v(t, d, t_th):
    """Earth with two arrows: our Sun's pull (big) and the black hole's from 3 light-years (tiny, 1/8,400)."""
    img = dark_v().copy(); ex, ey = VW // 2, 760; z = 1 + .04 * t / max(d, .1)
    img = HR.paste(img, HR.earth_lit(int(300 * z) // 4 * 4, -.2, .9, 0.0), ex, ey)
    a1 = ease(ramp(t, .1, .7)); ov = img.copy()
    cv2.arrowedLine(ov, (ex, ey + 180), (ex, int(ey + 180 + 300 * a1)), (120, 210, 255), 20, cv2.LINE_AA, tipLength=.16)
    img = cv2.addWeighted(ov, ramp(t, .1, .2), img, 1 - ramp(t, .1, .2), 0)
    put(img, "OUR SUN'S PULL", ex + 40, ey + 290, align='l', op=ramp(t, .4, .7), name='bebas', size=58, weight=None, color=(150, 220, 255))
    a2 = ramp(t, t_th - .3, t_th + .1); ov = img.copy()
    if a2 > 0: cv2.arrowedLine(ov, (ex, ey - 190), (ex, ey - 200), (255, 255, 255), 5, cv2.LINE_AA, tipLength=1)
    img = cv2.addWeighted(ov, a2, img, 1 - a2, 0)
    put(img, "BLACK HOLE'S PULL", ex, ey - 330, align='c', op=a2, name='bebas', size=58, weight=None)
    put(img, '1/8,400 AS STRONG', ex, ey - 255, align='c', op=ramp(t, t_th, t_th + .3), name='bebas', size=50, weight=None, color=(255, 214, 150))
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
    put(img, '24 HOURS', cx, cy - R - 80, align='c', op=ramp(t, 0, .3), size=36, weight=500, track=0.25)
    put(img, f'BIG FLARES: {n}', cx, 190, align='c', op=ramp(t, .1, .3), name='bebas', size=120, weight=None, color=(255, 214, 150))
    return img


# ------------------------------------------------------------------ Short "night": Our Nights Would Never Get Dark
STAR4K = 'stargazing-milky-way_pexels-38929837_4k.mp4'


def n_open(t, d):
    """Blazing sky over our rooftop while the clock runs."""
    T = api.NOW; u = T / (at('L1') - .1); return rooftop_v('centre', 1.0 + .06 * u, 640, 1080 - 30 * u)


def n_centre(t, d):
    """Deeper into that sky."""
    T = api.NOW; t1, t3 = at('L1'), at('L2'); u = (T - t1) / (t3 - t1); return vview(LAY['centre'], 1.25 + .5 * ease(u), 1650, 820)


def n_real(t, d):
    """Our real, quiet sky."""
    T = api.NOW; t3, t27 = at('L2'), at('W2:twenty-seven'); u = (T - t3) / (t27 - t3)
    a = rooftop_v('centre', 1.06, 660, 1050); b = rooftop_v('real', 1.06 + .04 * u, 660, 1050)
    return blend(a, b, ease(ramp(T, t3 - .1, t3 + .6)))


def n_far(t, d):
    """...27,000 light-years from all that: the far-off centre in our own sky."""
    T = api.NOW; t27, t42 = at('W2:twenty-seven'), at('L3'); u = ease((T - t27) / (t42 - t27))
    return rooftop_v('real', lerp(1.6, 1.2, u), lerp(1850, 1600, u), lerp(760, 900, u))


def n_vlt(t, d):
    T = api.NOW; t42, tuni = at('L3'), at('W3:universe')
    return kb(still('potw1045a.tif', 4000), T - t42, tuni - t42, 1.0, 1.15, (.5, .55), (.5, .45))


def n_webb(t, d):
    T = api.NOW; tuni, tgot = at('W3:universe'), at('W4:We got')
    return kb(still('weic2209a.tif', 4000), T - tuni, tgot - tuni, 1.0, 1.2, (.5, .5), (.47, .5))


def n_end(t, d):
    T = api.NOW; tgot = at('W4:We got'); return vclip(STAR4K, 3.0 + (T - tgot), 1.0, 1.08, .5, .5, api.TL.total - tgot)


# ------------------------------------------------------------------ Short "suns": 4.3 Million Suns in One Black Hole
def s_mass(t, d):
    """One Sun -> 4.3 million (the counter climbs) -> the crowd collapses into a black hole."""
    T = api.NOW; tfour, tsun, t33 = at('W0:four'), at('W0:Sun.'), at('L1')
    base = dark_v(); tc = tsun + .2
    if T < tc: img, N = crowd_v(T, tfour - .3, tsun, base)
    else:
        full, N = crowd_v(tsun, tfour - .3, tsun, np.zeros_like(base)); u = ramp(T, tc, t33 - .35); k = max(.002, 1 - ease(u) ** 1.7)
        M = cv2.getRotationMatrix2D((VW / 2, VH / 2), 0, k); sh = cv2.warpAffine(full, M, (VW, VH), flags=cv2.INTER_AREA)
        yy, xx = np.ogrid[0:VH, 0:VW]; Rb = lerp(1200, 520, ease(ramp(u, 0, .25))) * k
        rad = np.clip((Rb - np.hypot(xx - VW / 2, yy - VH / 2)) / (.35 * Rb + 1), 0, 1).astype(np.float32) ** 1.5
        img = cv2.add(base, cv2.convertScaleAbs((sh * rad[..., None]).astype(np.uint8), alpha=1 + 1.5 * u))
        v = ease(ramp(u, .6, 1))
        if v > 0:
            r = int(4 + 90 * v); ov = img.copy(); cv2.circle(ov, (VW // 2, VH // 2), r + 10, (70, 160, 255), 8, cv2.LINE_AA); cv2.circle(ov, (VW // 2, VH // 2), r, (0, 0, 0), -1, cv2.LINE_AA)
            img = cv2.addWeighted(ov, min(1, v * 2), img, 1 - min(1, v * 2), 0)
    STATE['N'] = N if T < tc + .3 else -1
    return img


def suns_counter(img, t):
    """Overlay: the climbing count, on a dark band so it stays readable (drawn after the grade)."""
    if t >= at('L1-0.15') or STATE['N'] <= 0: return img
    band = img[150:560].astype(np.float32); g = np.linspace(.25, .5, 410)[:, None, None]; img[150:560] = (band * g + band * 0).astype(np.uint8)
    N = STATE['N']; put(img, f'{N:,} ×', VW / 2, 250, align='c', name='bebas', size=150, weight=None, color=(255, 214, 150))
    put(img, 'THE SUN, IN MASS', VW / 2, 430, align='c', size=36, weight=500, track=0.25)
    return img


def s_swallow(t, d):
    T = api.NOW; return darken(vclip('BH_AccretionDisk_Sim_360_wide_16x9_1080.mp4', 11.0 + T - at('L1'), 1.0, 1.05), .9)


def s_three(t, d):
    """No. Even three light-years away: the black hole (EHT image) above, Earth below, 3 light-years apart."""
    T = api.NOW; img = dark_v().copy(); u = T - at('L2')
    bh = still('eso2208-eht-mwa.tif', 3000); s = 300; bhs = cv2.resize(bh, (s, int(s * bh.shape[0] / bh.shape[1])), interpolation=cv2.INTER_AREA)
    hh, ww = bhs.shape[:2]; yy, xx = np.ogrid[0:hh, 0:ww]; rm = np.clip(1.6 - 2.2 * np.hypot((xx - ww / 2) / (ww / 2), (yy - hh / 2) / (hh / 2)), 0, 1)
    bhs = (bhs * rm[..., None]).astype(np.uint8); bx, by = VW // 2, 420
    img[by - hh // 2:by - hh // 2 + hh, bx - ww // 2:bx - ww // 2 + ww] = np.maximum(img[by - hh // 2:by - hh // 2 + hh, bx - ww // 2:bx - ww // 2 + ww], bhs)
    ey = 1080; g = ease(ramp(u, .2, 1.2)); ye = int(lerp(by + 180, ey - 110, g)); ov = img.copy()
    for yy_ in range(by + 180, ye, 34): cv2.line(ov, (bx, yy_), (bx, min(yy_ + 18, ye)), (230, 230, 230), 4, cv2.LINE_AA)
    img = cv2.addWeighted(ov, ramp(u, .2, .4), img, 1 - ramp(u, .2, .4), 0)
    img = HR.paste(img, HR.earth_lit(180, 0, -.9, 0.0), bx, ey)
    put(img, '3 LIGHT-YEARS', bx + 40, (by + ey) / 2 - 40, align='l', op=ramp(u, .7, 1.0), name='bebas', size=64, weight=None)
    put(img, 'SAGITTARIUS A*', bx, by - 230, align='c', op=ramp(u, .1, .4), size=30, weight=500, track=0.15)
    return img


def s_gravity(t, d):
    T = api.NOW; tpull, t36, tth = at('W2:it would'), at('L3'), at('W2:thousands')
    return gravity_v(T - (tpull - .1), t36 - tpull, tth - tpull)


def s_flare(t, d):
    T = api.NOW; return vclip('JWST_SAG_A_STAR_FINAL_WIDE.mp4', 98.0 + T - at('L3'), 1.05, 1.1)


def s_webb(t, d):
    T = api.NOW; return vclip('JWST_SAG_A_STAR_FINAL_WIDE.mp4', 36.0 + T - at('W3:Webb'), 1.3, 1.35)


def s_clock(t, d):
    T = api.NOW; t0 = at('W3:five') + .3; return flare_clock_v(T - t0, api.TL.total - t0)


def flare_cracks(ctx):
    """Sound: a soft crack as the dial's hand passes each flare (same flare positions as the picture)."""
    t0 = ctx.at('W3:five') + .3; d = ctx.tl.total - t0; uu = np.linspace(0, 1, 2001); ee = uu * uu * (3 - 2 * uu)
    crack = ctx.load(os.path.join(ROOT, 'assets/sfx/thunder-crack.mp3'), 1.2, 0)
    for f in LV1.FLARES:
        tf = t0 + .15 + float(np.interp(f, ee, uu)) * (d - .6); ctx.place(ctx.music, crack, tf, -22)


# ------------------------------------------------------------------ Short "suns" v2: motion from frame 0
def s_mass_v2(t, d):
    """As s_mass, plus motion from the very first frame: a slow push-in and the Sun's corona breathing until the count
    starts (QA found v1 near-still for 0.66 s)."""
    img = s_mass(t, d); T = api.NOW; t_go = at('W0:four') - .3
    if T < t_go + .6:
        a = 1 - ramp(T, t_go, t_go + .6)                               # hand over smoothly to the climbing count
        b = .5 - .5 * math.cos(2 * math.pi * T / 1.1)
        c = (VW // 2, int(VH * .42)); ov = np.zeros_like(img)                # a corona ring: the disc's texture stays visible
        cv2.circle(ov, c, 250, (60, 150, 255), -1, cv2.LINE_AA); cv2.circle(ov, c, 168, (0, 0, 0), -1, cv2.LINE_AA)
        img = cv2.add(img, (cv2.GaussianBlur(ov, (0, 0), 28) * (.35 + .65 * b) * a).astype(np.uint8))
    k = 1 + .07 * ease(min(1.0, T / (at('L1') - .15)))                  # push in across the whole crowd shot
    M = cv2.getRotationMatrix2D((VW / 2, VH * .45), 0, k)
    return cv2.warpAffine(img, M, (VW, VH), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
