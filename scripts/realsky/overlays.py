"""Real-sky kit, overlays (cairo on a BGRA frame): question bar, chips, labels, rings, glows, constellation lines that
draw themselves, dashed arrows with a final hop, guess pills, counters. Keep labels out of the caption band
(y ~ 1400-1550) and the Shorts UI zone (y > ~1600).

  bgra, surf, c = surface(img_bgr)      # draw with the functions below, then
  surf.flush(); out = cv2.cvtColor(bgra, cv2.COLOR_BGRA2BGR)
"""
import math, numpy as np, cv2, cairocffi as cairo

W, H = 1080, 1920
GOLD = (1, .78, .25); WHITE = (1, 1, 1); SKYBLUE = (.55, .85, 1)

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ramp(t, a, b): return clamp((t - a) / (b - a)) if b > a else float(t >= a)
def ease(u): return u * u * (3 - 2 * u)
def lerp(a, b, u): return a + (b - a) * u
def lerp2(a, b, u): return (lerp(a[0], b[0], u), lerp(a[1], b[1], u))
def logl(a, b, u): return math.exp(lerp(math.log(a), math.log(b), u))

def surface(img_bgr):
    h, w = img_bgr.shape[:2]
    bgra = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2BGRA)
    s = cairo.ImageSurface.create_for_data(memoryview(bgra.reshape(-1)), cairo.FORMAT_RGB24, w, h, w * 4)
    return bgra, s, cairo.Context(s)

def text(c, s, x, y, size, col, alpha=1, font='Poppins', bold=True, shadow=True):
    if alpha <= 0: return
    if '→' in s: font = 'Inter'
    c.new_path(); c.select_font_face(font, 0, 1 if bold else 0); c.set_font_size(size)
    xb, yb, ew, eh, _, _ = c.text_extents(s); x0 = x - ew / 2 - xb
    if shadow: c.move_to(x0 + 3, y + 3); c.set_source_rgba(0, 0, 0, .65 * alpha); c.show_text(s)
    c.move_to(x0, y); c.set_source_rgba(*col, alpha); c.show_text(s); c.new_path()

def label(c, s, x, y, size, col, a, align='c'):
    """Text anchored centre ('c'), left ('l') or right ('r')."""
    if a <= 0: return
    c.select_font_face('Poppins', 0, 1); c.set_font_size(size); xb, yb, ew, eh, _, _ = c.text_extents(s)
    if align == 'l': x += ew / 2
    if align == 'r': x -= ew / 2
    text(c, s, x, y, size, col, a)

def pill(c, s, x, y, size, col, alpha):
    if alpha <= 0: return
    c.select_font_face('Poppins', 0, 1); c.set_font_size(size); xb, yb, ew, eh, _, _ = c.text_extents(s)
    pw, ph = ew + size * 1.1, size * 1.55; c.set_source_rgba(0, 0, 0, .55 * alpha)
    r = ph / 2; c.new_path(); c.arc(x - pw / 2 + r, y, r, math.pi / 2, 3 * math.pi / 2); c.arc(x + pw / 2 - r, y, r, -math.pi / 2, math.pi / 2)
    c.close_path(); c.fill_preserve(); c.set_source_rgba(*col, alpha); c.set_line_width(3); c.stroke()
    text(c, s, x, y + eh / 2 - 2, size, col, alpha, shadow=False)

def bar(c, s, a, y=250, size=84, col=WHITE):
    """The pinned question at the top (one line)."""
    text(c, s, W / 2, y, size, col, a)

def chip(c, s, a, y=372, size=46, col=WHITE):
    """Step chip under the bar ('1 · DARK SPOT')."""
    pill(c, s, W / 2, y, size, col, a)

def ring(c, x, y, r, a, col=GOLD, lw=4):
    if a <= 0: return
    c.new_path(); c.set_source_rgba(*col, .18 * a); c.set_line_width(lw * 3.5); c.arc(x, y, r, 0, 2 * math.pi); c.stroke()
    c.set_source_rgba(*col, a); c.set_line_width(lw); c.arc(x, y, r, 0, 2 * math.pi); c.stroke()

def glow(c, x, y, r, a, col=GOLD):
    if a <= 0: return
    c.new_path(); g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, *col, .55 * a); g.add_color_stop_rgba(1, *col, 0)
    c.set_source(g); c.arc(x, y, r, 0, 2 * math.pi); c.fill()

def lines(c, pts, prog, a, col=GOLD, dots=True):
    """Constellation figure through `pts`, drawn up to `prog` (0..len-1 segments)."""
    if a <= 0 or len(pts) < 2: return
    c.new_path(); c.set_line_cap(1); c.set_line_join(1)
    for lw, la in ((14, .16), (5, .95)):
        c.set_source_rgba(*col, la * a); c.set_line_width(lw); c.move_to(*pts[0])
        for i in range(1, len(pts)):
            fr = clamp(prog - (i - 1))
            if fr <= 0: break
            c.line_to(lerp(pts[i - 1][0], pts[i][0], fr), lerp(pts[i - 1][1], pts[i][1], fr))
        c.stroke()
    if dots:
        for i, p in enumerate(pts):
            if prog >= i - .05:
                glow(c, p[0], p[1], 26, a, col); c.new_path(); c.set_source_rgba(1, 1, 1, a); c.arc(p[0], p[1], 5, 0, 7); c.fill()

def arrow(c, p0, p1, prog, a, col=GOLD, lw=6, dash=(18, 12), head=24):
    """Dashed arrow from p0 toward p1, drawn to fraction `prog`, with a head."""
    if a <= 0 or prog <= 0: return
    e = (lerp(p0[0], p1[0], prog), lerp(p0[1], p1[1], prog))
    c.new_path(); c.set_source_rgba(*col, a); c.set_line_width(lw); c.set_dash(list(dash))
    c.move_to(*p0); c.line_to(*e); c.stroke(); c.set_dash([])
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0]); hx, hy = e
    c.move_to(hx + head * math.cos(ang), hy + head * math.sin(ang))
    c.line_to(hx + .66 * head * math.cos(ang + 2.4), hy + .66 * head * math.sin(ang + 2.4))
    c.line_to(hx + .66 * head * math.cos(ang - 2.4), hy + .66 * head * math.sin(ang - 2.4)); c.close_path(); c.fill()

def hop(c, p0, p1, prog, a, col=GOLD, bend=(40, -30)):
    """Curved dashed hop (the last step from an arrow tip to the target)."""
    if a <= 0 or prog <= 0: return
    cx, cy = (p0[0] + p1[0]) / 2 + bend[0], (p0[1] + p1[1]) / 2 + bend[1]
    c.new_path(); c.set_source_rgba(*col, a); c.set_line_width(5); c.set_dash([10, 10]); c.move_to(*p0)
    n = 16
    for k in range(1, int(n * prog) + 1):
        q = k / n
        c.line_to((1 - q) ** 2 * p0[0] + 2 * (1 - q) * q * cx + q * q * p1[0], (1 - q) ** 2 * p0[1] + 2 * (1 - q) * q * cy + q * q * p1[1])
    c.stroke(); c.set_dash([])

def bisector(A, B, C):
    """Unit vector at B pointing away from the opening of the angle A-B-C (the 'arrow' of a V)."""
    u1 = np.array(A) - np.array(B); u2 = np.array(C) - np.array(B)
    v = -(u1 / np.linalg.norm(u1) + u2 / np.linalg.norm(u2)); return v / np.linalg.norm(v)

def guess(c, t, left, right, t_left, t_right, t_end, y=1180):
    """Two pulsing choice pills ('SMALLER?' / 'BIGGER?') shown as each word is spoken."""
    g1 = .5 + .5 * math.sin(t * 7); g2 = .5 + .5 * math.sin(t * 7 + math.pi)
    out = 1 - ramp(t, t_end - .1, t_end + .15)
    pill(c, left, 300, y, 52, SKYBLUE, ramp(t, t_left - .1, t_left + .15) * out * (.75 + .25 * g1))
    pill(c, right, 780, y, 52, GOLD, ramp(t, t_right - .1, t_right + .15) * out * (.75 + .25 * g2))

def counter(c, t, t0, dur, value, fmt, x, y, size, col=GOLD):
    """A number rolling from 0 to `value` (fmt e.g. '{:,} KM')."""
    if t < t0 - .05: return
    v = value * ease(ramp(t, t0, t0 + dur))
    label(c, fmt.format(int(v)), x, y, size, col, ramp(t, t0 - .05, t0 + .15))

def paste_bgra(arr, spr, x, y, a=1.0):
    """Paste a BGRA sprite onto a cairo BGRA buffer (call surf.flush() before, surf.mark_dirty() after)."""
    h, w = spr.shape[:2]; x0, y0 = int(round(x - w / 2)), int(round(y - h / 2))
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(arr.shape[1], x0 + w), min(arr.shape[0], y0 + h)
    if xa >= xb or ya >= yb or a <= 0: return
    sp = spr[ya - y0:yb - y0, xa - x0:xb - x0]; al = (sp[..., 3:4].astype(np.float32) / 255) * a
    arr[ya:yb, xa:xb, :3] = (arr[ya:yb, xa:xb, :3].astype(np.float32) * (1 - al) + sp[..., :3] * al).astype(np.uint8)
