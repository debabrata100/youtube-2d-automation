"""Long video 1, cold open (~44 s, 1920x1080 @30): frames timed by a timing JSON (word starts).

  python3 scripts/lv1/coldopen.py TIMING.json OUT_DIR [--frames a-b] [--stills t1,t2,...]

Shots (claude/long-video-1-shot-list.md 1-17): centre-sky ILLUSTRATION push -> deeper zoom (×1,000,000) -> NASA black hole
and Webb flares -> drain to our real sky -> rise into the galaxy map (YOU ARE HERE, 27,000 LY) -> Earth lifts, path to the
centre with 4 steps -> checklist -> three questions over sky / Earth / black hole -> open loop -> title over ESO VISTA.
NASA/ESO clips are read from ASSETS when present, otherwise a labelled placeholder is drawn.
"""
import os, sys, math, json, numpy as np, cv2, cairocffi as cairo
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ROOT, 'scripts', 'realsky'))
import layers as LY
import kinetic as K
NEW_TYPE = os.environ.get('LV1_NEWTYPE', '1') == '1'   # kinetic titles (approved style); checklist drawn by the cut overlay
import overlays as O
from overlays import ramp, ease, lerp

W, H, FPS = 1920, 1080, 30
ASSETS = os.environ.get('LV1_ASSETS', '/tmp/lv1assets')
GOLD, WHITE, SKYBLUE = O.GOLD, O.WHITE, O.SKYBLUE
TITLE_T = None  # set from timing

# ---------------------------------------------------------------- helpers
def crop2x(img2x, scale, cx, cy):
    """View of a 2x image: `scale`=1 shows the whole frame; centre (cx, cy) in output coordinates of the 1x frame."""
    k = 2 * scale
    M = np.float32([[k, 0, 0], [0, k, 0]])
    M = np.float32([[1 / k * 2 * scale / scale, 0, 0], [0, 1, 0]])  # placeholder, replaced below
    s = scale
    M = np.float32([[s / 2 * 1, 0, 0], [0, s / 2, 0]])
    # map 2x source -> output: out = s/2 * (src - 2*c) + (W/2, H/2)
    M[0, 2] = W / 2 - s / 2 * 2 * cx; M[1, 2] = H / 2 - s / 2 * 2 * cy
    return M

def warp(img2x, scale, cx, cy, interp=cv2.INTER_AREA):
    M = crop2x(img2x, scale, cx, cy)
    return cv2.warpAffine(img2x, M, (W, H), flags=interp if scale < 1.9 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

def fadeblend(a, b, u): return cv2.addWeighted(a, 1 - u, b, u, 0) if 0 < u < 1 else (b if u >= 1 else a)

_clips = {}
def unlabel(fr):
    """NASA's Sgr A* video burns in grey serif labels top-left ("Animation", "NIRCam Data"). Remove them by inpainting
    the grey text pixels (the background there is space or nebula), so only our own labels and credits show."""
    box = fr[10:130, 20:620]; b = box.astype(np.int16)
    bg = cv2.medianBlur(box, 31).astype(np.int16)
    m = ((b - bg).min(2) > 22).astype(np.uint8) * 255                   # the labels add white on top: every channel rises
    if m.any():
        m = cv2.dilate(m, np.ones((5, 5), np.uint8))
        fr[10:130, 20:620] = cv2.inpaint(box, m, 4, cv2.INPAINT_TELEA)
    return fr

def clip_frame(name, t, label, start=0.0, speed=1.0):
    """Frame from a downloaded clip at time t (seconds into the clip), scaled to fill 16:9; placeholder if missing."""
    p = f'{ASSETS}/{name}'
    if os.path.exists(p):
        if name not in _clips: _clips[name] = cv2.VideoCapture(p)
        cap = _clips[name]; fps = cap.get(cv2.CAP_PROP_FPS) or 30
        cap.set(cv2.CAP_PROP_POS_FRAMES, int((start + t * speed) * fps)); ok, fr = cap.read()
        if ok:
            if name.startswith('JWST_SAG_A_STAR'): fr = unlabel(fr)
            h, w = fr.shape[:2]; k = max(W / w, H / h); fr = cv2.resize(fr, (int(w * k + .5), int(h * k + .5)), interpolation=cv2.INTER_AREA)
            y0 = (fr.shape[0] - H) // 2; x0 = (fr.shape[1] - W) // 2; return fr[y0:y0 + H, x0:x0 + W].copy()
    img = np.zeros((H, W, 3), np.uint8); img[:] = (24, 16, 12)
    cv2.putText(img, f'PLACEHOLDER: {label}', (120, H // 2), cv2.FONT_HERSHEY_DUPLEX, 1.4, (120, 160, 200), 2, cv2.LINE_AA)
    return img

_still = {}
def still(name, label):
    p = f'{ASSETS}/{name}'
    if name not in _still:
        im = cv2.imread(p, cv2.IMREAD_COLOR) if os.path.exists(p) else None
        if im is not None and name.startswith('eso1242a'):
            f = im.astype(np.float32) / 255
            f = np.clip((f - 0.16) / 0.84, 0, 1) ** 1.15                      # black point + contrast
            g = f.mean(-1, keepdims=True); f = np.clip(g + (f - g) * 1.6, 0, 1)  # saturation
            im = (f * 255).astype(np.uint8)
        _still[name] = im
    return _still[name]

def kenburns(im, t, dur, z0, z1, c0, c1):
    """Push-in on a big still: zoom z (1 = fit height) and centre (fractions) eased over dur."""
    u = ease(min(1, max(0, t / dur))); z = z0 * (z1 / z0) ** u
    cx = lerp(c0[0], c1[0], u) * im.shape[1]; cy = lerp(c0[1], c1[1], u) * im.shape[0]
    k = z * H / im.shape[0]
    M = np.float32([[k, 0, W / 2 - k * cx], [0, k, H / 2 - k * cy]])
    return cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

GAL = None
def galaxy():
    global GAL
    if GAL is None:
        g = cv2.imread(os.path.join(ROOT, 'assets/nasa/small-world/milky-way-pia10748-r180.webp'))
        GAL = cv2.rotate(g, cv2.ROTATE_180)          # back to the original: the Sun below the centre
    return GAL
SUN_G = (2800, 4190); GC_G = (2800, 2800)

def map_view(t_in, rot_deg=0.0, k=0.205, cy_off=0, centre=None):
    g = galaxy(); ang = rot_deg; cg = centre if centre is not None else GC_G
    M = cv2.getRotationMatrix2D(GC_G, ang, k)
    p = M @ np.array([cg[0], cg[1], 1.0]); M[0, 2] += W / 2 - p[0]; M[1, 2] += H / 2 + cy_off - p[1]
    img = cv2.warpAffine(g, M, (W, H), flags=cv2.INTER_AREA, borderValue=(0, 0, 0))
    sun = M @ np.array([SUN_G[0], SUN_G[1], 1.0]); gc = M @ np.array([GC_G[0], GC_G[1], 1.0])
    return img, (float(sun[0]), float(sun[1])), (float(gc[0]), float(gc[1]))

EARTH = None
def earth_sprite(d):
    global EARTH
    if EARTH is None:
        im = cv2.imread(os.path.join(ROOT, 'assets/nasa/moon-photos/earth.png'), cv2.IMREAD_UNCHANGED)
        a = im[..., 3]; ys, xs = np.where(a > 128); EARTH = im[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    d = max(4, int(d)); return cv2.resize(EARTH, (d, d), interpolation=cv2.INTER_AREA)

def big_text(c, s, y, size, a, col=WHITE, spacing=0.06):
    """Wide-tracked uppercase title text, centred."""
    if a <= 0: return
    c.new_path(); c.select_font_face('Poppins', 0, 1); c.set_font_size(size)
    widths = [c.text_extents(ch)[4] for ch in s]; tw = sum(widths) + spacing * size * (len(s) - 1)
    x = W / 2 - tw / 2
    for ch, w in zip(s, widths):
        c.move_to(x + 3, y + 3); c.set_source_rgba(0, 0, 0, .55 * a); c.show_text(ch)
        c.move_to(x, y); c.set_source_rgba(*col, a); c.show_text(ch); x += w + spacing * size
    c.new_path()

def credit(c, s, a):
    O.label(c, s, 40, H - 34, 20, (.8, .8, .82), .85 * a, 'l')

def light_leak(img, u, strength=0.8):
    """Warm light leak sweeping across (u 0..1)."""
    if u <= 0 or u >= 1: return img
    yy, xx = np.mgrid[0:H:4, 0:W:4].astype(np.float32)
    cx = lerp(-0.3, 1.3, u) * W
    g = np.exp(-((xx - cx) ** 2) / (2 * (W * 0.18) ** 2)) * math.sin(math.pi * u) * strength
    g = cv2.resize(g, (W, H))
    leak = np.dstack([g * 90, g * 160, g * 255]).astype(np.float32)
    return np.clip(img.astype(np.float32) + leak, 0, 255).astype(np.uint8)

# ---------------------------------------------------------------- checklist
QS = ['NIGHT STILL DARK?', 'WE SURVIVE?', 'SWALLOWED?']
def checklist(c, t, T, highlight=None, flicker=False, a=1.0):
    if a <= 0: return
    x0, y0 = 70, 300
    for i, q in enumerate(QS):
        ti = T['three'] + .15 * i
        ai = ramp(t, ti, ti + .25) * a
        if ai <= 0: continue
        dx = (1 - ease(ramp(t, ti, ti + .35))) * -260
        y = y0 + i * 92; hl = (highlight == i)
        c.new_path(); c.set_source_rgba(0, 0, 0, .45 * ai); c.rectangle(x0 - 20 + dx, y - 44, 470, 72); c.fill()
        c.set_source_rgba(*(GOLD if hl else WHITE), ai); c.set_line_width(4); c.rectangle(x0 + dx, y - 30, 44, 44); c.stroke()
        if flicker and (int(t * 8 + i * 3) % 3):
            O.text(c, '?', x0 + 22 + dx, y + 4, 34, GOLD, ai, shadow=False)
        O.label(c, q, x0 + 70 + dx, y + 2, 34, GOLD if hl else WHITE, ai, 'l')

# ---------------------------------------------------------------- frame
def frame(f, T, L):
    t = f / FPS
    l2, l3, l4, l5, q1, q2, q3, l7 = T['l2'], T['l3'], T['l4'], T['l5'], T['q1'], T['q2'], T['q3'], T['l7']
    tt = T['title']
    roof = L['roof']
    lab = None; cr = None
    if t < l3:                                                   # shots 1-4: the centre sky (ILLUSTRATION)
        if t < l2:
            u = t / l2; s = 1.0 + 0.07 * ease(u); cx, cy = lerp(960, 930, u), lerp(540, 500, u)
        else:
            u = ease(ramp(t, l2, l3)); s = 1.07 * (2.1 / 1.07) ** u; cx, cy = lerp(930, 905, u), lerp(500, 330, u)
        img = warp(L['centre'], s, cx, cy)
        r = O and cv2.warpAffine(roof, crop2x(roof, s, cx, cy), (W, H), flags=cv2.INTER_LINEAR)
        img = LY.over(img, r)
        lab = 'ILLUSTRATION · if Earth sat near the galactic centre'
    elif t < l4:                                                 # shots 5-6: black hole, Webb flares
        mid = l3 + (l4 - l3) * 0.48
        if t < mid:
            img = clip_frame('JWST_SAG_A_STAR_FINAL_WIDE.mp4', t - l3, 'NASA black hole visualisation', start=7.5, speed=1.4)
            cr = "Visualisation: NASA's Goddard Space Flight Center"
        else:
            img = clip_frame('JWST_SAG_A_STAR_FINAL_WIDE.mp4', t - mid, 'NASA Webb flares of Sagittarius A*', start=98.0)
            cr = "Visualisation of Sgr A* flares: NASA's Goddard Space Flight Center"
    elif t < l4 + 3.4:                                            # shot 7: drain to our real sky
        u = ramp(t, l4, l4 + 1.4)
        s = 1.06 - 0.05 * ease(ramp(t, l4, l4 + 3.4)); cx, cy = 960, 520
        img = fadeblend(warp(L['centre'], s, cx, cy), warp(L['real'], s, cx, cy), ease(u))
        img = LY.over(img, cv2.warpAffine(roof, crop2x(roof, s, cx, cy), (W, H), flags=cv2.INTER_LINEAR))
        lab = 'OUR REAL SKY' if u > .5 else 'ILLUSTRATION · if Earth sat near the galactic centre'
    elif t < q1:                                                  # shots 8-10: rise into the galaxy map
        ts = l4 + 3.4
        rot = 3 * (t - ts) / 10
        u1 = ease(ramp(t, ts, ts + 2.4))                                   # rise out of our sky: zoomed on the Sun -> whole galaxy
        u2 = ease(ramp(t, T['move'] + .3, q1))                              # then drift in toward the centre with the path
        k = 0.85 * (0.205 / 0.85) ** u1 * (1 + 0.35 * u2)
        cg = (lerp(SUN_G[0], GC_G[0], u1 * .55 + u2 * .45), lerp(SUN_G[1] - 250, GC_G[1] + 520, u1) - 520 * u2 * 0.6)
        m, sun, gc = map_view(t - ts, rot_deg=rot, k=k, centre=cg)
        u = ease(ramp(t, ts, ts + 1.0))
        if u < 1:
            sky = warp(L['real'], 1.01, 960, 520 - 400 * u)
            sky = LY.over(sky, cv2.warpAffine(roof, crop2x(roof, 1.01, 960, 520 - 400 * u), (W, H), flags=cv2.INTER_LINEAR))
            img = fadeblend(sky, m, u)
        else: img = m
        cr = 'Milky Way illustration: NASA/JPL-Caltech/R. Hurt'
        L['_map'] = (sun, gc)
    elif t < q2:                                                  # shot 11: Q1 over our dark sky
        s = 1.0 + 0.04 * ramp(t, q1, q2); img = warp(L['real'], s, 960, 470)
        img = LY.over(img, cv2.warpAffine(roof, crop2x(roof, s, 960, 470), (W, H), flags=cv2.INTER_LINEAR))
    elif t < q3:                                                  # shot 12: Q2 over Earth
        img = np.zeros((H, W, 3), np.uint8); img[:] = (6, 3, 2)
        d = 620 + 40 * ramp(t, q2, q3)
        e = earth_sprite(d); O.paste_bgra(cv2.cvtColor(img, cv2.COLOR_BGR2BGRA), e, 0, 0, 0)
        tmp = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA); O.paste_bgra(tmp, e, W * .64, H * .43, 1.0); img = tmp[..., :3].copy()
        cr = 'Earth: NASA'
    elif t < tt - 2.0:                                            # shot 13-15: Q3 over the black hole, then the open loop
        img = clip_frame('BH_AccretionDisk_Sim_360_wide_16x9_1080.mp4', t - q3 + 8.0, 'NASA black hole visualisation', start=2.0)
        if t >= l7: img = (img.astype(np.float32) * (1 - .6 * ramp(t, l7, l7 + .6))).astype(np.uint8)
        cr = "Visualisation: NASA's Goddard Space Flight Center / Jeremy Schnittman"
    else:                                                         # shots 16-17: title over ESO VISTA
        v = still('eso1242a.tif', 'ESO VISTA')
        if v is not None:
            img = kenburns(v, t - (tt - 2.0), 8.5, 1.35, 5.2, (.50, .40), (.507, .344))
        else:
            img = np.zeros((H, W, 3), np.uint8); img[:] = (14, 10, 22)
            cv2.putText(img, 'PLACEHOLDER: ESO VISTA infrared galactic centre', (120, H - 160), cv2.FONT_HERSHEY_DUPLEX, 1.1, (120, 160, 200), 2, cv2.LINE_AA)
        img = (img.astype(np.float32) * ramp(t, tt - 2.0, tt - 1.2)).astype(np.float32)
        yy = (np.arange(H, dtype=np.float32)[:, None] - H * .5) / (H * .32)
        img = (img * (1 - .45 * np.exp(-yy ** 2) * ramp(t, tt, tt + .5))[..., None]).clip(0, 255).astype(np.uint8)
        cr = 'ESO/VVV Survey/D. Minniti (CC BY 4.0, zoomed)'
        if t >= tt - .25:                                         # the title's promise, shown: Earth at the centre of the galaxy
            import hero as HR
            bg = (HR.core_still().astype(np.float32) * (1 - .5 * np.exp(-yy ** 2))[..., None] * .8).clip(0, 255).astype(np.uint8)
            img = HR.hero(t - (tt - .25), 6.4, base=bg, x0=.17, x1=.16, y0=.84, y1=.81, s0=600, s1=660)
            cr = 'ILLUSTRATION · Earth: NASA · stars: our galaxy model'
    # light leaks on the big transitions
    img = light_leak(img, ramp(t, l4 - .3, l4 + .5), .35)
    img = light_leak(img, ramp(t, l7 + .2, l7 + 1.6), .45)
    img = light_leak(img, ramp(t, tt - .5, tt + .7), .6)

    bgra, surf, c = O.surface(img)
    kjobs = []
    # -------- overlays
    if l2 + .4 <= t < l3:
        a = ramp(t, l2 + .4, l2 + .7) * (1 - ramp(t, l3 - .4, l3 - .1))
        k = 1 + .12 * (1 - ease(ramp(t, l2 + .4, l2 + .9)))
        if NEW_TYPE:
            kjobs.append(lambda im, a=a: K.draw_line(im, 'UP TO 1,000,000×', t - (l2 + .4), size=170, y=H * .5 - 150, accent=('1,000,000×',), opacity=a))
            kjobs.append(lambda im, a=a: K.draw_line(im, 'MORE STARS', t - (l2 + .7), name='oswald', size=60, y=H * .5 + 40, weight=500, track=0.18, opacity=a))
        else:
            big_text(c, 'UP TO 1,000,000×', H * .5, 110 * k, a, GOLD)
            big_text(c, 'MORE STARS', H * .5 + 90, 54, a, WHITE, .12)
    if NEW_TYPE and 'four' in T and T['four'] - .1 <= t < T['never'] + .3:     # 'four million times heavier than the Sun': say it on screen too
        t0 = T['four'] - .1; a = ramp(t, t0, t0 + .25) * (1 - ramp(t, T['never'], T['never'] + .3))
        kjobs.append(lambda im, a=a, t0=t0: K.draw_line(im, '4,000,000 × THE SUN', t - t0, size=120, y=770, accent=('4,000,000',), opacity=a))
        kjobs.append(lambda im, a=a, t0=t0: K.draw_line(im, 'IN MASS', t - (t0 + .35), name='oswald', size=46, y=905, weight=500, track=0.22, opacity=a))
    if NEW_TYPE and 'four' in T and T['never'] + .3 <= t < T['l4'] - .2:          # the flare animation: say what it is
        t0 = T['never'] + .3; a = ramp(t, t0, t0 + .25) * (1 - ramp(t, T['l4'] - .5, T['l4'] - .2))
        kjobs.append(lambda im, a=a, t0=t0: K.draw_line(im, 'A FLARE', t - t0, size=110, y=770, accent=('FLARE',), opacity=a))
        kjobs.append(lambda im, a=a, t0=t0: K.draw_line(im, 'HOT GAS AROUND IT ERUPTS', t - (t0 + .3), name='oswald', size=44, y=905, weight=500, track=0.18, opacity=a))
    if l4 + 3.4 <= t < q1:                                        # map overlays
        sun, gc = L['_map']
        ts = l4 + 3.4
        a = ramp(t, ts + .6, ts + 1.0)
        O.ring(c, sun[0], sun[1], 22 + 4 * math.sin(t * 4), a)
        O.label(c, 'YOU ARE HERE', sun[0] + 40, sun[1] + 10, 34, GOLD, a * (1 - ramp(t, T['move'], T['move'] + .4)), 'l')
        if not NEW_TYPE: O.label(c, '27,000', 70, 120, 64, WHITE, a, 'l'); O.label(c, 'LIGHT-YEARS TO THE CENTRE', 72, 160, 24, (.85, .85, .9), a, 'l')
        # Earth lifts and the path to the centre
        if t >= T['move'] - .1:
            ue = ease(ramp(t, T['move'], T['move'] + .6))
            s.flush() if False else None
        if t >= T['move'] - .1:
            surf.flush(); arr = np.ndarray((H, W, 4), np.uint8, buffer=surf.get_data())
            O.paste_bgra(arr, earth_sprite(34 + 14 * ease(ramp(t, T['move'], T['move'] + .5))), sun[0], sun[1] - 18 * ease(ramp(t, T['move'], T['move'] + .5)), 1.0)
            surf.mark_dirty()
            pp = ramp(t, T['move'] + .5, T['move'] + 2.3)
            c.new_path(); c.set_source_rgba(*GOLD, .9); c.set_line_width(4); c.set_dash([12, 10])
            c.move_to(sun[0], sun[1] - 30); c.line_to(lerp(sun[0], gc[0], pp), lerp(sun[1] - 30, gc[1], pp)); c.stroke(); c.set_dash([])
            for k in range(4):
                fk = (k + 1) / 4; tk = T['move'] + .5 + 1.8 * fk
                ak = ramp(t, tk, tk + .2)
                if ak <= 0: continue
                px, py = lerp(sun[0], gc[0], fk), lerp(sun[1] - 30, gc[1], fk)
                c.new_path(); c.set_source_rgba(0, 0, 0, .6 * ak); c.arc(px, py, 20, 0, 7); c.fill()
                c.set_source_rgba(*GOLD, ak); c.set_line_width(3); c.arc(px, py, 20, 0, 7); c.stroke()
                O.text(c, str(k + 1), px, py + 9, 26, GOLD, ak, shadow=False)
    # questions
    if q1 <= t < l7:
        qi = 0 if t < q2 else (1 if t < q3 else 2)
        qs = ['WOULD NIGHT STILL BE DARK?', 'WOULD WE SURVIVE?', 'WOULD THE BLACK HOLE SWALLOW US?']
        t0 = [q1, q2, q3][qi]
        a = ramp(t, t0, t0 + .2) * (1 - ramp(t, [q2, q3, l7][qi] - .2, [q2, q3, l7][qi]))
        k = 1 + .08 * (1 - ease(ramp(t, t0, t0 + .4)))
        if NEW_TYPE:
            acc = [('DARK',), ('SURVIVE',), ('SWALLOW',)][qi]
            kjobs.append(lambda im, a=a, qi=qi, t0=t0, acc=acc: K.composite(im, K.text_layer(qs[qi], 'bebas', 104, t - t0, track=0.035, stagger=0.028, dur=0.35, drop=True, colors=K.colorize(qs[qi], acc), canvas=(W, H), y=880)[0], glow=0.5, opacity=a))
        else:
            big_text(c, qs[qi], H * .86, 72 * k if qi < 2 else 62 * k, a, WHITE, .04)
    if T['three'] <= t < tt - 1.2 and not NEW_TYPE:
        hl = None if t < q1 else (0 if t < q2 else (1 if t < q3 else (2 if t < l7 else None)))
        checklist(c, t, T, hl, flicker=t >= l7, a=1 - ramp(t, tt - 1.8, tt - 1.2))
    if t >= l7 and t < tt - 0.2:
        a = ramp(t, l7 + .1, l7 + .4) * (1 - ramp(t, tt - 0.7, tt - 0.25))
        if NEW_TYPE: kjobs.append(lambda im, a=a: K.draw_line(im, "THE ANSWERS AREN'T WHAT YOU'D EXPECT", t - (l7 + .1), name='oswald', size=52, y=860, weight=500, track=0.1, stagger=0.015, accent=("AREN'T",), opacity=a))
        else: big_text(c, "THE ANSWERS AREN'T WHAT YOU'D EXPECT", H * .82, 34, a, (.9, .9, .95), .08)
    if t >= tt:                                                    # title
        a = ramp(t, tt, tt + .35)
        k = 1 + .05 * (1 - ease(ramp(t, tt, tt + 1.2)))
        if NEW_TYPE: kjobs.append(lambda im: K.title_card(im, 'WHAT IF EARTH MOVED', 'TO THE CENTRE?', t - tt))
        else:
            big_text(c, 'WHAT IF EARTH MOVED', H * .45, 104 * k, a, WHITE, .05)
            big_text(c, 'TO THE CENTRE?', H * .45 + 120, 104 * k, a, GOLD, .05)
    if lab: O.label(c, lab, W - 40, H - 34, 20, (.85, .85, .9), .8 * ramp(t, .6, 1.0), 'r')
    if cr: credit(c, cr, 1.0)
    surf.flush()
    out = cv2.cvtColor(bgra, cv2.COLOR_BGRA2BGR)
    for job in kjobs: out = job(out)
    return out

def load_layers():
    return dict(real=LY.real_sky(), centre=LY.centre_sky(), roof=LY.rooftop_wide())

def main():
    T = json.load(open(sys.argv[1])); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
    T.setdefault('title', T['end_voice'] + 0.15)
    T['total'] = T['title'] + 6.0
    L = load_layers(); N = int(round(T['total'] * FPS))
    frames = range(N)
    for i, x in enumerate(sys.argv):
        if x == '--frames': a, b = map(int, sys.argv[i + 1].split('-')); frames = range(a, min(b, N - 1) + 1)
        if x == '--stills': frames = [int(float(v) * FPS) for v in sys.argv[i + 1].split(',')]
    for f in frames:
        cv2.imwrite(f'{out}/f_{f:05d}.jpg', frame(f, T, L), [cv2.IMWRITE_JPEG_QUALITY, 93])
    print('done', len(list(frames)), 'of', N, 'frames; total', T['total'])

if __name__ == '__main__':
    main()
