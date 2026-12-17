"""LV3 launch Short A: "Our Moon Was Born Like This". Wordless, vertical (1080x1920), ~24 s.
The LV3 Theia engine (theia3d.c + the debris simulation) re-shot for a phone screen: Theia rushes in over the young Earth,
hits, both worlds melt, molten rock wraps into a disk, one clump pulls together into the Moon, then the camera pulls back.
Usage (from the repo root, PYTHONPATH=scripts):
  python3 episodes/lv3/shortA.py probe
  python3 episodes/lv3/shortA.py stills OUT_DIR t1,t2,...
  python3 episodes/lv3/shortA.py frames OUT_DIR FROM TO       (JPEG frames, resumable)"""
import os, sys, math, json, numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from longform import api as A
SPEC = json.load(open(os.path.join(HERE, 'spec4.json')))
W, H, FPS = 1080, 1920, 30
A.configure(W, H, FPS, [os.path.join(ROOT, p) for p in SPEC['assets']], None, None)
from longform.film import load_module
P = load_module(os.path.join(HERE, 'plugins.py'), 'lv3_plugins_vertical')
assert P.W == W and P.H == H

D = 22.0            # length of the Short
T_END = 19.9        # the last line: it's been leaving us ever since
T_HIT = 3.4         # Theia touches the Earth
POST = round(D - T_HIT + .21, 2)
eio, lerp, ramp, eo = P.eio, P.lerp, P.ramp, P.eo


_TK = [0, 1.5, 3.5, 8, 10.5, 12.3, 13.8, 30]; _RK = [.27, .28, .40, .36, .32, .28, .10, .10]


def rate(tau):
    """Sim seconds per film second after the hit: slow motion through the impact and the spray, slower still once the
    Moon has formed (so it drifts, not whirls)."""
    return float(np.interp(tau, _TK, _RK))


P._th_rate = rate                       # the debris sim and its frame clock use this rate (cache key carries POST)


def sim():
    return P._th_sim(POST)


def probe():
    Pp, Al, L, T0, G, S = sim()
    for k in range(0, len(S), 15):
        cl = (G == 3) & Al[k]
        if cl.sum() < 50: continue
        pos = Pp[k][cl].astype(np.float32); c = pos.mean(0); rms = float(np.sqrt(((pos - c) ** 2).sum(1).mean()))
        print(f'film {T_HIT + k / 30:5.2f}  sim {S[k]:6.2f}  clump {np.round(c, 2)}  r {np.linalg.norm(c[:2]):.2f}  '
              f'ang {math.degrees(math.atan2(c[1], c[0])):6.1f}  rms {rms:.3f}  alive {Al[k].mean():.2f}')


import cairocffi as cairo
BEBAS = 'Bebas Neue'; GOLD = (1.0, .78, .38); WHITE = (1, 1, 1); EMBER = (1.0, .55, .25)


def theia_c(t):
    dl = T_HIT - t; return np.array([P.TH_XC - .62 * dl - .03 * dl * dl, P.TH_B, 0.0])


def moon_c(t):
    """Centre of the clump that becomes the Moon (None before it exists)."""
    tau = t - T_HIT
    if tau <= 0: return None
    Pp, Al, L, T0, G, S = sim(); k = min(int(tau * 30), len(S) - 1); cl = (G == 3) & Al[k]
    if cl.sum() < 50: return None
    pos = Pp[k][cl].astype(np.float32); c = pos.mean(0); return c, float(np.sqrt(((pos - c) ** 2).sum(1).mean()))


def _mix(a, b, u): return a + (b - a) * u


def camera(t):
    """Vertical framing. 0-3.4 s: over Theia's shoulder, the young Earth ahead (up the screen). The hit: from above the
    contact. Then up and out over the forming disk, then down behind the newborn Moon looking back at the Earth."""
    tau = t - T_HIT
    def ride_at(tt):
        k0 = theia_c(tt); e = -k0 / np.linalg.norm(k0)          # from Theia toward the Earth: keep both on the screen's centre line
        u = eio(tt / (T_HIT - .35))                            # the camera drops back, so Theia visibly closes on the Earth
        return (k0 - e * _mix(1.5, 2.3, u) + np.array([0, 0, _mix(1.75, 1.5, u)]), _mix(k0, np.zeros(3), .58), 52.0)
    ride = ride_at(t)
    hit = (np.array([-1.9, -2.1, 3.7]), np.array([-.55, .5, 0]), 52.0)
    disk = (np.array([.6, -4.2, 6.6]), np.array([.2, .1, 0]), 58.0)
    m = moon_c(14.3)[0]; um = m / np.linalg.norm(m)
    def behind_at(mc, d=3.4, h=1.7):
        u = mc / np.linalg.norm(mc); side = np.array([-u[1], u[0], 0])
        return (mc + u * d - side * 1.5 + np.array([0, 0, h]), mc * .42 + np.array([0, 0, -.25]), 46.0)
    behind = behind_at(m)
    m_end = moon_c(D)[0]
    back = behind_at(m_end, 6.4, 3.3)
    keys = [(-1.0, ride), (T_HIT - .35, None), (T_HIT + 1.2, hit), (T_HIT + 3.4, hit), (9.6, disk), (11.4, disk), (14.6, behind),
            (17.4, None), (D, back)]
    if t < T_HIT - .35: return ride
    # resolve 'None' keys as continuations of the neighbours
    def val(i, tt):
        if keys[i][1] is not None: return keys[i][1]
        if i == 1: return ride_at(T_HIT - .35)
        if i == 7: return behind_at(moon_c(17.4)[0])            # behind the Moon, following it as it drifts round
    for i in range(1, len(keys) - 1):
        if t <= keys[i + 1][0]:
            a, b = val(i, t), val(i + 1, t); u = eio((t - keys[i][0]) / (keys[i + 1][0] - keys[i][0]))
            cam, tgt, fov = _mix(a[0], b[0], u), _mix(a[1], b[1], u), _mix(a[2], b[2], u)
            break
    if 14.6 <= t <= 17.4:                                   # track the drifting Moon
        cam, tgt, fov = behind_at(moon_c(t)[0])
    return cam, tgt, fov


def render_world(t, ss=2):
    """theia3d's world (bodies, particles, flash, bloom) under the vertical camera; returns float RGB and the camera."""
    cam, tgt, fov = camera(t)
    tau = t - T_HIT; sim_s = P._th_s(tau)
    if tau > 0:
        a = .055 * math.exp(-tau / .9); cam = cam + a * np.array([math.sin(tau * 71), math.sin(tau * 53 + 1), math.sin(tau * 37 + 2)])
    C = P._look(cam, tgt, fov)
    al, ck = P._th_tex()
    S = P._THScene(); S.cam[:] = C['cam']; S.fwd[:] = C['f']; S.right[:] = C['r']; S.up[:] = C['u']; S.fov = C['fov']
    sun = np.array([-.5, -.75, .45]); S.sun[:] = sun / np.linalg.norm(sun); S.time = t
    imp = np.array([-.5, .87, 0.0])
    E = S.b[0]; E.c[:] = (0, 0, 0); E.r = 1.0; E.spin = t * .12; E.tint[:] = (1.0, .92, .85); E.uoff = 0; E.on = 1; E.imp[:] = imp
    E.crack_gain = 1.25; E.glow = .45; E.temp = .55; E.heat_all = 0; E.front = -1; E.ring = 0; E.wound = 0
    if tau > 0:
        E.front = .05 + 2.3 * (1 - math.exp(-sim_s / 2.0)); E.ring = math.exp(-sim_s / 1.4); E.wound = math.exp(-sim_s / 3.5)
        E.heat_all = eio((sim_s - 1.6) / 2.4) * .85; E.temp = .6 + .8 * math.exp(-sim_s / 7.0); E.glow = .35 + .6 * math.exp(-sim_s / 5) + .25
    T = S.b[1]; T.tint[:] = (1.05, .78, .62); T.uoff = .37; T.spin = t * .1; T.crack_gain = .85; T.glow = .35; T.temp = .5; T.imp[:] = (1, 0, 0); T.front = -1
    if tau <= 0:
        T.c[:] = theia_c(t); T.r = P.TH_RT; T.on = 1
        T.glow = .6 + .4 * ramp(t, T_HIT - 1.2, T_HIT); T.temp = .75 + .3 * ramp(t, T_HIT - 1.2, T_HIT)
        T.heat_all = .45 + .3 * ramp(t, T_HIT - 1.5, T_HIT)    # Theia glows hotter than the young Earth, so the two never read alike
    else:
        k = eio(sim_s / 1.25); c0 = theia_c(T_HIT); c1 = np.array([-.25, .55, 0])
        T.c[:] = c0 + (c1 - c0) * k; T.r = P.TH_RT * (1 - k) ** .7; T.on = int(T.r > .02)
        T.heat_all = 1.0; T.temp = 1.3; T.crack_gain = 1.2; T.glow = .9
    Mo = S.b[2]; Mo.on = 0; moon = None
    f = np.ascontiguousarray(P._space() * .75, np.float32)
    parts = None
    if tau > 0:
        Pp, Al, L, T0, G, Ss = sim()
        fi = min(int(tau * 30), len(Ss) - 1); pos = Pp[fi].astype(np.float32); al_ = Al[fi]
        cl = (G == 3) & al_
        if cl.sum() > 50:
            cc = pos[cl].mean(0); rms = float(np.sqrt(((pos[cl] - cc) ** 2).sum(1).mean()))
            mr = .27 * eio((.42 - rms) / .26)
            cc = cc * (1 + .22 * eio((t - (T_END - .4)) / 2.4))     # "it's been leaving us ever since": a time-lapse drift outward
            if mr > .02:
                Mo.on = 1; Mo.c[:] = cc; Mo.r = mr; Mo.spin = t * .2; Mo.tint[:] = (1, .9, .8); Mo.uoff = .61; Mo.heat_all = 1.0
                Mo.temp = .65 + .5 * math.exp(-max(0, t - 14.3) / 4); Mo.crack_gain = .8; Mo.glow = .7; Mo.front = -1; Mo.imp[:] = (1, 0, 0)
                moon = (cc, mr)
        age = np.clip(sim_s - L, 0, None)
        temp = (T0 * np.exp(-age / 16.0) + .3).astype(np.float32)
        bright = np.where(al_, 2.6, 0).astype(np.float32) * np.clip(age / .15, 0, 1)
        bright[(G == 3)] *= (1 - eio((Mo.r if Mo.on else 0) / .27))   # the clump's dust is gone once it is the Moon (no ghost when it drifts)
        parts = np.ascontiguousarray(np.column_stack([pos, temp, bright]).astype(np.float32))
    P._thlib.render(f.ctypes.data, W, H, P.ctypes.byref(S), al.ctypes.data, al.shape[1], al.shape[0], ck.ctypes.data, ck.shape[1], ck.shape[0], ss)
    if parts is not None:
        acc = np.zeros((H, W, 3), np.float32)
        P._thlib.splat(acc.ctypes.data, W, H, P.ctypes.byref(S), parts.ctypes.data, len(parts), .011)
        f += acc
    if tau > -.05:                                           # the flash at the contact point
        q = P._proj(C, P.TH_CDIR * 1.02)
        if q:
            fl = 2.4 * math.exp(-max(tau, 0) / .22) + .45 * math.exp(-max(tau, 0) / 1.2)
            x0, x1 = int(max(0, q[0] - 700)), int(min(W, q[0] + 700)); y0, y1 = int(max(0, q[1] - 700)), int(min(H, q[1] + 700))
            if x1 > x0 and y1 > y0:
                yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32); r2 = (xx - q[0]) ** 2 + (yy - q[1]) ** 2
                g = (np.exp(-r2 / (2 * 40 ** 2)) + .3 * np.exp(-r2 / (2 * 180 ** 2))) * fl
                f[y0:y1, x0:x1] += g[..., None] * np.array([1.0, .85, .6], np.float32)
    small = cv2.resize(f, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    br = np.clip(small - .6, 0, None)
    bl = cv2.GaussianBlur(br, (0, 0), 5) * .7 + cv2.GaussianBlur(br, (0, 0), 16) * .6
    st = cv2.blur(np.clip(small - 1.3, 0, None), (41, 1)) * np.array([1.0, .7, .45], np.float32) * .9
    f = f + cv2.resize(bl + st, (W, H), interpolation=cv2.INTER_LINEAR)
    f = np.nan_to_num(f, nan=0.0, posinf=1.0); kn = .75; f = np.where(f > kn, kn + (1 - kn) * (1 - np.exp(-(f - kn) / (1 - kn))), f)
    return f, C, moon, sim_s


CAPS = [(4.3, 6.6, ['BOTH WORLDS MELT'], 'MELT'), (6.8, 9.5, ['ROCK SPRAYS', 'INTO SPACE'], 'SPACE'),
        (9.7, 12.1, ['IT WRAPS AROUND', 'THE EARTH'], 'WRAPS'), (12.3, 14.4, ['ONE CLUMP', 'PULLS TOGETHER'], 'CLUMP'),
        (14.6, 17.4, ['OUR MOON'], 'MOON'), (17.6, 19.7, ['IN A FEW HOURS'], 'HOURS'),
        (19.9, D + .1, ["IT'S BEEN LEAVING US", 'EVER SINCE'], 'LEAVING')]


def outline_text(c, s, x, y, size, col, a=1.0, align='c', key=None, keycol=GOLD, font=BEBAS):
    """Phone-readable text: soft dark halo + tight dark edge + fill; `key` words in the key colour."""
    if a <= 0: return
    c.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
    xb, _, ew, _, _, _ = c.text_extents(s)
    x0 = x - ew / 2 - xb if align == 'c' else (x if align == 'l' else x - ew - xb)
    sw = size * .1
    for k, al in ((3.0, .16), (1.9, .3)):
        c.new_path(); c.move_to(x0, y); c.text_path(s); c.set_source_rgba(0, 0, 0, al * a); c.set_line_width(sw * k)
        c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
    c.new_path(); c.move_to(x0, y); c.text_path(s); c.set_source_rgba(0, 0, 0, .92 * a); c.set_line_width(sw); c.stroke()
    xx = x0
    for wi, word in enumerate(s.split(' ')):
        part = word + (' ' if wi < len(s.split(' ')) - 1 else '')
        c.new_path(); c.move_to(xx, y); c.set_source_rgba(*(keycol if key and key in word else col), a); c.show_text(part)
        xx += c.text_extents(part)[4]


def hours_at(sim_s):
    """The counter: the Moon has pulled together by ~3 hours, as in the NASA Ames / Durham run (Kegerreis et al. 2022)."""
    return 3.0 * sim_s / 3.73


def overlay(u8, t, C, moon, sim_s):
    tau = t - T_HIT

    def fn(c):
        # 0. the promise, readable at frame 0: a fixed top bar until the hit
        a = 1 - ramp(t, T_HIT - .2, T_HIT + .05)
        if a > 0:
            c.new_path(); c.set_source_rgba(.02, .02, .05, .62 * a); x0, y0, w, h, r = 70, 150, W - 140, 150, 34
            c.arc(x0 + r, y0 + r, r, math.pi, 1.5 * math.pi); c.arc(x0 + w - r, y0 + r, r, 1.5 * math.pi, 2 * math.pi)
            c.arc(x0 + w - r, y0 + h - r, r, 0, .5 * math.pi); c.arc(x0 + r, y0 + h - r, r, .5 * math.pi, math.pi); c.close_path(); c.fill()
            outline_text(c, 'HOW OUR MOON WAS BORN', W / 2, 258, 104, WHITE, a, key='MOON')
        # 1. who is who (after ~1 s)
        if tau < 0:
            a = ramp(t, .8, 1.2) * (1 - ramp(t, T_HIT - .5, T_HIT - .2))
            q = P._proj(C, theia_c(t)); qe = P._proj(C, theia_c(t) + C['u'] * P.TH_RT)
            if q and qe and a > 0:
                rr = abs(q[1] - qe[1]); y = min(q[1] + rr * .15, H - 380)
                outline_text(c, 'THEIA', W / 2, y, 104, WHITE, a)
                outline_text(c, 'A PLANET THE SIZE OF MARS', W / 2, y + 62, 46, WHITE, a)
            a = ramp(t, 1.6, 2.0) * (1 - ramp(t, T_HIT - .5, T_HIT - .2))
            q = P._proj(C, np.array([0, 0, 1.08]))
            if q and a > 0: outline_text(c, 'THE YOUNG EARTH', W / 2, max(q[1] - 10, 390), 64, WHITE, a)
        # 2. what it is (after the hit, small, top left)
        a = ramp(t, T_HIT + .6, T_HIT + 1.0)
        outline_text(c, 'ILLUSTRATION  ·  THE LEADING THEORY', 60, 96, 30, (.85, .85, .9), .85 * a, align='l', font='Oswald')
        # 3. the clock: time since the hit (progress device)
        a = ramp(t, T_HIT + .7, T_HIT + 1.1)
        if a > 0:
            hrs = hours_at(sim_s); hh, mm = int(hrs), int((hrs - int(hrs)) * 60)
            c.new_path(); c.set_source_rgba(0, 0, 0, .5 * a); c.rectangle(W / 2 - 230, 140, 460, 150); c.fill()
            c.set_source_rgba(*GOLD, .75 * a); c.set_line_width(2.5); c.rectangle(W / 2 - 230, 140, 460, 150); c.stroke()
            outline_text(c, 'TIME SINCE THE HIT', W / 2, 186, 34, WHITE, a, font='Oswald')
            outline_text(c, f'{hh} H {mm:02d} MIN', W / 2, 268, 86, GOLD, a)
            b = ramp(t, 14.8, 15.2)
            outline_text(c, 'ONE NASA SIMULATION (2022)', W / 2, 330, 30, (.9, .9, .95), .9 * a * b, font='Oswald')
        # 4. the newborn Moon
        if moon is not None:
            a = ramp(t, 14.45, 14.8)
            q = P._proj(C, moon[0]); qe = P._proj(C, moon[0] + C['u'] * (moon[1] + .06))
            if q and qe and a > 0:
                rr = abs(q[1] - qe[1]) + 8; pr = eo((t - 14.45) / .6)
                P.ring(c, q[0], q[1], rr, a, prog=pr, col=GOLD, lw=4)
        # 5. the story, one beat at a time (caption band)
        for a0, b0, lines, key in CAPS:
            if a0 <= t < b0:
                a = ramp(t, a0, a0 + .08) * (1 - ramp(t, b0 - .12, b0)); k = 1 + .18 * (1 - eo((t - a0) / .18))
                size = (150 if len(lines) == 1 and len(lines[0]) <= 8 else 92) * k
                y = 1470 - (len(lines) - 1) * size * .5
                for i, L in enumerate(lines): outline_text(c, L, W / 2, y + i * size * 1.02, size, WHITE, a, key=key)
    return P.draw(u8, fn)


def frame(t, ss=2):
    f, C, moon, sim_s = render_world(t, ss)
    return overlay(P.f2u(np.clip(f, 0, 1)), t, C, moon, sim_s)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'probe': probe()
    elif cmd == 'stills':
        out = sys.argv[2]; os.makedirs(out, exist_ok=True); ss = int(sys.argv[4]) if len(sys.argv) > 4 else 2
        for x in sys.argv[3].split(','):
            cv2.imwrite(f'{out}/a_{float(x):05.2f}.jpg', frame(float(x), ss), [cv2.IMWRITE_JPEG_QUALITY, 92])
    elif cmd == 'frames':                                   # resumable: skips frames already written
        out = sys.argv[2]; os.makedirs(out, exist_ok=True); a, b = int(sys.argv[3]), int(sys.argv[4])
        step = int(sys.argv[5]) if len(sys.argv) > 5 else 1; off = int(sys.argv[6]) if len(sys.argv) > 6 else 0
        for i in range(a + off, b, step):
            p = f'{out}/f_{i:05d}.jpg'
            if os.path.exists(p): continue
            cv2.imwrite(p + '.tmp.jpg', frame(i / FPS, 2), [cv2.IMWRITE_JPEG_QUALITY, 95]); os.replace(p + '.tmp.jpg', p)
        print('frames done', a, b)
