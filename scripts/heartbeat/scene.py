"""Short 44 "One of Your Heartbeats = Their Whole Life": timeline, overlay and frames.

Time t is YOUR time (real time, never sped up). f(t) = how many of their heartbeats (Earth time) pass per one of
yours = 1/sqrt(1 - r_s/r) for a hovering observer at radius r. Their beat count tau(t) = integral f dt.
  python3 scene.py stills OUTDIR t1 t2 ...      preview stills (full 1080x1920)
  python3 scene.py frames OUTDIR a b             frames a..b-1 (30 fps)
"""
import sys, os, math, numpy as np, cv2, cairocffi as cairo
from scipy.interpolate import PchipInterpolator
import hover as HV

S = float(os.environ.get('S44_SCALE', '1'))          # 2 = 4K (2160x3840); layout is in 1080x1920 units
LW, LH = 1080, 1920
W, H, FPS = int(LW * S), int(LH * S), 30
DUR = 30.0
RS_KM = 12.7e6                                   # Sgr A* (4.3 million Suns): Schwarzschild radius
FONT = 'Poppins'

# their beats per your beat, by your time (pchip on log10(f - 1))
KT = [0.0, 3.0, 8.0, 11.0, 14.5, 18.0, 19.5, 20.5, 24.5, 26.0, 40.0]
KF = [1.30, 1.414, 3.0, 10.0, 100.0, 1000.0, 16000.0, 61000.0, 61000.0, 2.5e9, 2.5e9]
_lf = PchipInterpolator(KT, np.log10(np.array(KF) - 1))
def fac(t): return 1 + 10 ** _lf(np.clip(t, 0, 40))
def radius(t): f = fac(t); return 1 / (1 - 1 / (f * f))
def height_km(t): f = fac(t); return RS_KM / (f * f - 1)          # r - r_s = r_s / (f^2 - 1)
_tt = np.arange(0, 40, 1 / 4800.0); _tau = np.concatenate([[0], np.cumsum(fac(_tt[:-1])) / 4800.0])
def tau(t): return np.interp(t, _tt, _tau)

T_SILENT = 17.3          # their heart has left human hearing (sfx.py audible_end: -22 dB at 16.5 s, -39 dB at 17.5 s)
T_P1, T_P2 = 20.5, 25.6
ELEV0 = -20.0


def ease(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)
def win(t, a, b, fi=.35, fo=.35): return ease((t - a) / fi) * (1 - ease((t - (b - fo)) / fo))


def fmt_height(km):
    m = km * 1000
    if km >= 1e6: return f'{km / 1e6:.1f} MILLION KM'
    if km >= 1000: return f'{km:,.0f} KM'
    if km >= 1: return f'{km:.1f} KM'
    if m >= 1: return f'{m:.1f} METRES'
    if m >= 1e-3: return f'{m * 1000:.1f} MM'
    return f'{m * 1e9:.0f} NANOMETRES'


def fmt_f(f):
    if f < 10: return f'×{f:.2f}'
    if f < 1e6: return f'×{f:,.0f}'
    return f'×{f / 1e9:.1f} BILLION'


def heart_path(cr, cx, cy, s):
    """A heart shape of half-width s centred at (cx, cy)."""
    cr.move_to(cx, cy + s * 0.95)
    cr.curve_to(cx - s * 1.25, cy + s * 0.05, cx - s * 0.95, cy - s * 0.95, cx, cy - s * 0.45)
    cr.curve_to(cx + s * 0.95, cy - s * 0.95, cx + s * 1.25, cy + s * 0.05, cx, cy + s * 0.95)
    cr.close_path()


def pulse(ph):
    """Heart scale for beat phase ph in [0,1): lub at 0, dub at 0.28."""
    return 1 + 0.16 * math.exp(-((ph - .03) / .05) ** 2) + 0.10 * math.exp(-((ph - .30) / .05) ** 2)


def text(cr, s, x, y, size, rgb=(1, 1, 1), a=1.0, weight=cairo.FONT_WEIGHT_BOLD, anchor='c'):
    cr.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, weight); cr.set_font_size(size)
    ext = cr.text_extents(s); xx = x - ext[2] / 2 - ext[0] if anchor == 'c' else x
    cr.move_to(xx, y); cr.text_path(s)
    cr.set_source_rgba(0, 0, 0, .75 * a); cr.set_line_width(size * .14); cr.stroke_preserve()
    cr.set_source_rgba(*rgb, a); cr.fill()
    return ext[2]


def rich(cr, parts, y, size, a=1.0):
    """One centred line made of (text, rgb) parts."""
    cr.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); cr.set_font_size(size)
    ws = [cr.text_extents(p)[4] for p, _ in parts]; x = LW / 2 - sum(ws) / 2
    for (p, rgb), w in zip(parts, ws):
        cr.move_to(x, y); cr.text_path(p); cr.set_source_rgba(0, 0, 0, .75 * a); cr.set_line_width(size * .14); cr.stroke_preserve()
        cr.set_source_rgba(*rgb, a); cr.fill(); x += w


GOLD = (1.0, 0.78, 0.35); RED = (1.0, 0.33, 0.36); BLUE = (0.45, 0.78, 1.0); GREY = (0.75, 0.78, 0.82)


def fmt_count(n):
    if n < 1e6: return f'{n:,.0f}'
    if n < 1e9: return f'{n / 1e6:.1f} MILLION'
    return f'{n / 1e9:.1f} BILLION'


# Layout keeps clear of YouTube's Shorts overlay: the top ~130 px (search, menu), the right edge below ~900 px
# (like / comment / share), and the bottom ~400 px (channel, title, description).
YH, XY, XT = 1170, 230, 790           # hearts: y, x of YOU, x of THEM


def overlay(t, zen, rsky=None):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); cr = cairo.Context(surf); cr.scale(S, S)
    f = float(fac(t)); tb = float(tau(t))
    # --- the promise, on frame 0
    a0 = 1 - ease((t - 5.0) / .5)
    if a0 > 0:
        text(cr, 'Near a black hole, can', LW / 2, 215, 58, (1, 1, 1), a0)
        text(cr, '1 of your heartbeats last', LW / 2, 290, 58, (1, 1, 1), a0)
        text(cr, 'THEIR WHOLE LIFE?', LW / 2, 378, 72, BLUE, a0)
        text(cr, 'HEADPHONES ON', LW / 2, 440, 32, GOLD, a0)
    # --- the black hole, labelled on the dark dome between the hearts
    ab = win(t, -1.0, 6.0, 0.01, 0.8)
    if ab > 0:
        text(cr, 'BLACK HOLE', LW / 2, YH - 10, 48, (1, 1, 1), ab)
        text(cr, 'right below you', LW / 2, YH + 38, 30, GREY, ab, cairo.FONT_WEIGHT_NORMAL)
    # --- Earth: straight up
    ae = win(t, 4.8, 7.8, 0.5, 0.8)
    if ae > 0 and 0 < zen[1] < LH:
        x, y = zen; cr.set_source_rgba(*BLUE, .9 * ae); cr.set_line_width(3); cr.arc(x, y, 24, 0, 2 * math.pi); cr.stroke()
        text(cr, 'EARTH', x, y + 62, 30, BLUE, ae)
    al2 = ease((t - 10.0) / .6)
    if al2 > 0 and rsky: text(cr, 'EARTH IS IN HERE', zen[0], zen[1] - rsky - 26, 28, BLUE, al2 * .9)
    ask = win(t, 8.0, T_SILENT - .3)
    if ask > 0:
        text(cr, 'The whole sky, squeezed into this circle', LW / 2, 250, 40, (1, 1, 1), ask)
        text(cr, 'The black hole fills the rest', LW / 2, 305, 36, GREY, ask, cairo.FONT_WEIGHT_NORMAL)
    # --- the two hearts, with beat counters
    for cx, lab, ph, rgb, fast, n in ((XY, 'YOU', t % 1.0, RED, False, math.floor(t) + 1),
                                      (XT, 'THEM, ON EARTH', tb % 1.0, BLUE, f > 12, math.floor(tb) + 1)):
        if fast:                                           # too fast to see each beat: a steady, buzzing glow
            jit = math.sin(t * 97) * 3; sc = 1.12 + 0.04 * math.sin(t * 61)
            heart_path(cr, cx + jit, YH, 70 * sc); cr.set_source_rgba(*rgb, .85); cr.fill()
            for k in range(3):
                heart_path(cr, cx, YH, 70 * (1.22 + .1 * k)); cr.set_source_rgba(*rgb, .30 - .08 * k); cr.set_line_width(5); cr.stroke()
        else:
            sc = pulse(ph); heart_path(cr, cx, YH, 70 * sc); cr.set_source_rgba(*rgb, .92); cr.fill()
        text(cr, lab, cx, YH + 125, 40 if lab == 'YOU' else 34, (1, 1, 1))
        rich_at(cr, cx, YH + 175, [('BEATS ', GREY), (fmt_count(n), rgb)], 34)
    # --- readout
    ar = 1 - ease((t - (T_SILENT - .4)) / .4)
    if ar > 0:
        rich(cr, [('THEIR BEATS PER YOURS  ', GREY), (fmt_f(f), BLUE)], 1425, 42, ar)
        rich(cr, [(fmt_height(float(height_km(t))), GOLD), ('  ABOVE THE EDGE', GREY)], 1478, 38, ar)
    am = win(t, 1.8, 5.0)
    if am > 0: text(cr, 'NEUTRON-STAR GRAVITY', LW / 2, 1372, 32, GOLD, am)
    # --- the dive: a depth bar on the left (log of the height, 38 million km at the top, 2 nm at the bottom)
    ad = win(t, 0.0, DUR - 0.3, 0.01, 0.4)
    y0, y1 = 520, 1040
    lh = math.log10(float(height_km(t)) * 1000); top, bot = math.log10(18.4e9), math.log10(2e-9)
    yy = y0 + (top - lh) / (top - bot) * (y1 - y0)
    cr.set_source_rgba(*GREY, .35 * ad); cr.set_line_width(4); cr.move_to(70, y0); cr.line_to(70, y1); cr.stroke()
    cr.set_source_rgba(1, 1, 1, .8 * ad); cr.set_line_width(6); cr.move_to(52, y1); cr.line_to(88, y1); cr.stroke()
    text(cr, 'EDGE', 70, y1 + 36, 24, GREY, ad, cairo.FONT_WEIGHT_NORMAL)
    cr.set_source_rgba(*RED, .95 * ad); cr.arc(70, yy, 11, 0, 2 * math.pi); cr.fill()
    text(cr, 'YOU', 70, yy - 22, 24, (1, 1, 1), ad)
    # --- silence: their heart has left your hearing; their count races in the middle
    asl = win(t, T_SILENT, T_P1 - .2)
    if asl > 0:
        text(cr, 'Their heart is now beating', LW / 2, 250, 50, (1, 1, 1), asl)
        text(cr, 'too fast to hear', LW / 2, 318, 50, GOLD, asl)
        rich(cr, [('THEIR BEATS  ', GREY), (fmt_count(math.floor(tb) + 1), BLUE)], 1440, 54, asl)
    # --- payoffs, above the tiny sky
    a1 = win(t, T_P1, T_P2 - .4)
    if a1 > 0:
        text(cr, '1 heartbeat here =', LW / 2, 270, 56, (1, 1, 1), a1)
        text(cr, '17 HOURS on Earth', LW / 2, 360, 80, GOLD, a1)
        text(cr, 'You hover 3.4 metres above the edge', LW / 2, 425, 34, GREY, a1, cairo.FONT_WEIGHT_NORMAL)
    a2 = win(t, T_P2, DUR - .25, .4, .5)
    if a2 > 0:
        text(cr, 'Closer still: 1 heartbeat =', LW / 2, 270, 52, (1, 1, 1), a2)
        text(cr, 'THEIR WHOLE LIFE', LW / 2, 362, 86, BLUE, a2)
        text(cr, 'about 2 nanometres above the edge', LW / 2, 427, 34, GREY, a2, cairo.FONT_WEIGHT_NORMAL)
    # --- honesty line (small; also in the description)
    text(cr, '4.3 million Suns · hovering, if you could · your time never sped up · colours illustrative',
         LW / 2, 1530, 21, GREY, .75, cairo.FONT_WEIGHT_NORMAL)
    a = np.frombuffer(surf.get_data(), np.uint8).reshape(H, W, 4)
    return a


def rich_at(cr, cx, y, parts, size, a=1.0):
    cr.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); cr.set_font_size(size)
    ws = [cr.text_extents(p)[4] for p, _ in parts]; x = cx - sum(ws) / 2
    for (p, rgb), w in zip(parts, ws):
        cr.move_to(x, y); cr.text_path(p); cr.set_source_rgba(0, 0, 0, .75 * a); cr.set_line_width(size * .14); cr.stroke_preserve()
        cr.set_source_rgba(*rgb, a); cr.fill(); x += w


def cone_deg(f):
    k = 1 / f
    if f > math.sqrt(3): return math.degrees(math.asin(min(1, HV.BC * k * (1 - k * k))))
    return 180.0


def cam(t):
    """Camera: wide view tilted 45 degrees up, then it turns to look straight up (toward Earth) and zooms so the
    shrinking sky stays visible: its circle shrinks slowly on screen (radius ~ cone^0.12) instead of to nothing."""
    k = ease((t - 5.5) / 4.5); elev = ELEV0 + (90 - ELEV0) * k; cy = 960 - 270 * k
    f = float(fac(t)); c = cone_deg(f); C0 = 330 * 115 / 960
    rdes = 960 * c / 115 if c >= C0 else 330 * (c / C0) ** 0.12          # on-screen radius of the sky: always shrinking
    half = min(115.0, c * 960 / rdes)
    if k >= 1: elev = 90.0
    tint = ease((math.log10(f) - 3) / 1.3)
    return elev, half, cy, tint


def frame(t):
    elev, half, cy, tint = cam(t)
    img, zen, f, pm = HV.render(float(fac(t)), W, H, elev, half, tint, cy * S)
    # the shrinking sky gets a soft halo so the point never vanishes completely
    if False:
        halo = np.zeros((H, W), np.float32); cv2.circle(halo, (int(zen[0]), int(zen[1])), 3, 1.0, -1)
        halo = cv2.GaussianBlur(halo, (0, 0), 18) * 40 + cv2.GaussianBlur(halo, (0, 0), 4) * 6
        img += halo[..., None] * np.array([1.0, 0.85, 0.7], np.float32) * min(1, math.log10(f) / 3)
    if elev < 89.99:                                           # the lower corners show the sky behind you: fade them out
        ramp = np.clip((np.arange(H, dtype=np.float32) - 1440 * S) / (160 * S), 0, 1)[:, None, None]
        img = img * (1 - ramp)
    img = img * (1 + 1.3 * (1 - ease((t - 6.0) / 3.0)))          # brighter opening sky, back to normal by 9 s
    base = HV.tone(img)
    rsky = math.radians(cone_deg(f)) / (math.radians(half) / 960) if elev >= 89.99 else None
    ov = overlay(t, (zen[0] / S, zen[1] / S), rsky).astype(np.float32) / 255; al = ov[..., 3:4]
    out = base.astype(np.float32) * (1 - al) + ov[..., :3] * 255     # cairo is premultiplied BGRA
    return np.clip(out, 0, 255).astype(np.uint8)


if __name__ == '__main__':
    mode, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
    if mode == 'stills':
        for t in map(float, sys.argv[3:]):
            cv2.imwrite(f'{out}/s44_{t:05.1f}.jpg', frame(t), [cv2.IMWRITE_JPEG_QUALITY, 90])
            print(t, 'f=%.4g' % fac(t), 'h=%s' % fmt_height(float(height_km(t))))
    else:
        a, b = int(sys.argv[3]), int(sys.argv[4])
        for i in range(a, b):
            fn = f'{out}/f{i:05d}.png'
            if os.path.exists(fn): continue
            t = i / FPS
            # loop: the last 0.7 s crossfade into frame 0
            fr = frame(t)
            if t > DUR - 0.7:
                k = ease((t - (DUR - 0.7)) / 0.7); fr = (fr * (1 - k) + frame(0.0) * k).astype(np.uint8)
            cv2.imwrite(fn, fr)
