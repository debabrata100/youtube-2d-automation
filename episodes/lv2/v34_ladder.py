"""Video 34 v3.4: the six-trip ladder (trip_tiles) re-made sharp: full-resolution card images, bigger cards, and cards
resized straight from their sources (no whole-frame resampling). Renders only the ladder windows.
usage (on the Mac/VM, repo root):  python3 episodes/lv2/v34_ladder.py thumbs      -> builds the 6 card images
                                   python3 episodes/lv2/v34_ladder.py render K     -> window K (0..3) to jobs/v34-bh/ladder_K.mp4"""
import os, sys, math, subprocess, numpy as np, cv2
sys.path.insert(0, 'scripts'); sys.path.insert(0, 'scripts/relativity')
HOME = os.path.expanduser('~'); J = f'{HOME}/mnt/Gahanarka-SSD/jobs/v34-bh'
V33 = f'{HOME}/mnt/Gahanarka-SSD/gahanarka-upload/34-time-dilation-long/one-second-here-10000-years-on-earth-v3.3.mp4'
CARDS = f'{J}/cards'
WINDOWS = [(17.37, 26.92), (102.73, 105.35), (278.19, 284.46), (372.07, 377.23)]
XF = 0.3


def grab(t):
    cap = cv2.VideoCapture(V33); cap.set(cv2.CAP_PROP_POS_FRAMES, int(round(t * 30))); ok, fr = cap.read(); return fr


def square(img, cx, cy, r):
    h, w = img.shape[:2]; x0, y0 = int(cx - r), int(cy - r)
    pad = cv2.copyMakeBorder(img, 2 * int(r), 2 * int(r), 2 * int(r), 2 * int(r), cv2.BORDER_CONSTANT, value=0)
    return pad[y0 + 2 * int(r):y0 + 4 * int(r), x0 + 2 * int(r):x0 + 4 * int(r)]


def build_thumbs():
    os.makedirs(CARDS, exist_ok=True)
    from longform import api as A
    from longform.film import Film
    Film('episodes/lv2/spec.json')                       # configures asset folders
    import truescale as TS
    out = []
    iss = A.still('nasa-iss068e068975.jpg', 2400); h, w = iss.shape[:2]; c = min(h, w); out.append(iss[(h - c) // 2:(h + c) // 2, (w - c) // 2:(w + c) // 2])
    sun = A.still('sdo-sun-aia304-4096.jpg', 4096); h, w = sun.shape[:2]; sun = sun[int(.08 * h):int(.92 * h), int(.08 * w):int(.92 * w)]; out.append(sun)
    wd = TS.white_dwarf(150 * 4)                         # same drawing, 4x the pixels
    rgb = wd[..., :3].astype(np.float32); a = wd[..., 3:4].astype(np.float32) / 255
    out.append((rgb * a).astype(np.uint8))
    ns = grab(259.0)                                     # the neutron star, big and sharp in v3.3 (full frame)
    b_, g_, r_ = [ns[..., k].astype(int) for k in range(3)]; blue = ((b_ > 150) & (b_ > r_ + 25)).astype(np.uint8)
    nlab, lab, stt, _ = cv2.connectedComponentsWithStats(blue); big = 1 + int(np.argmax(stt[1:, cv2.CC_STAT_AREA]))
    ys, xs = np.nonzero(lab == big); m = np.ones(len(xs), bool); cx, cy = (xs[m].max() + xs[m].min()) / 2, (ys[m].max() + ys[m].min()) / 2; rs = (xs[m].max() - xs[m].min()) / 2
    sq = square(ns, cx, cy, rs * 1.15); n = sq.shape[0]; yy, xx = np.mgrid[:n, :n]
    mk = np.clip((rs * 1.035 - np.hypot(xx - n / 2, yy - n / 2)) / 2.0, 0, 1)[..., None]
    out.append((sq * mk).astype(np.uint8))
    bh = cv2.imread(f'{J}/card_bh.ppm'); out.append(bh)
    st = grab(3.0); out.append(square(st, 960, 780, 300))
    for i, im in enumerate(out):
        cv2.imwrite(f'{CARDS}/card_{i}.png', im)
    print('cards', [o.shape for o in out])


def patch(plugins):
    from longform.api import W, H, put, ramp
    P = plugins
    cards = [cv2.imread(f'{CARDS}/card_{i}.png') for i in range(6)]

    def trip_tiles(t, d, every=0.95, hi=None):
        img = P.stars(7, .5).copy(); z = P._zoom(t, d); img = P._zimg(img, z)
        names = [('1 YEAR', 'SPACE STATION'), ('1 MONTH', 'THE SUN'), ('1 WEEK', 'SIRIUS B'), ('1 DAY', 'NEUTRON STAR'), ('1 NIGHT', 'BLACK HOLE'), ('1 STEP', 'FASTEST PARTICLE')]
        sizes = [360, 322, 286, 254, 228, 204]; gap = 22; tot = sum(sizes) + gap * 5; x = (W - tot) / 2
        labels = []; yc = 500
        for i, s in enumerate(sizes):
            u = P.eo(ramp(t, i * every, i * every + .45)) if every > 0 else P.eo(ramp(t, 0, .35))
            if hi is not None and i != hi: u *= .55
            if u <= 0: x += s + gap; continue
            yt = yc - s / 2 + (1 - u) * 60
            (xa, ya), (xb, yb) = P._zp(x, yt, z), P._zp(x + s, yt + s, z)
            xa, ya, xb, yb = int(round(xa)), int(round(ya)), int(round(xb)), int(round(yb))
            sq = cv2.resize(cards[i], (xb - xa, yb - ya), interpolation=cv2.INTER_AREA)
            a0, a1 = max(0, ya), min(H, yb)
            if a1 > a0:
                img[a0:a1, xa:xb] = cv2.addWeighted(img[a0:a1, xa:xb], 1 - u, sq[a0 - ya:a1 - ya], u, 0)
            on = i == (hi if hi is not None else min(5, int(t / every))) if every > 0 or hi is not None else False
            cv2.rectangle(img, (xa, ya), (xb, yb), (150, 196, 255) if on else (90, 90, 96), 4 if i == hi else 2, cv2.LINE_AA)
            labels.append((names[i], x + s / 2, u)); x += s + gap
        for (n0, n1), cx, u in labels:
            px, py = P._zp(cx, yc + 360 / 2 + 26, z); put(img, n0, px, py, align='c', op=u, name='bebas', size=50, weight=None, color=P.PEACH)
            px, py = P._zp(cx, yc + 360 / 2 + 78, z); put(img, n1, px, py, align='c', op=u * .85, size=21, weight=500, track=0.12, color=P.GREY)
        return img
    P.trip_tiles = trip_tiles


def render(k):
    from longform.film import Film
    f = Film('episodes/lv2/spec.json')
    patch(f.plugins)
    prev = None; f.shots = []
    for x in f.S['shots']:
        s = f._shot(x, prev); f.shots.append(s); prev = s
    a, b = WINDOWS[k]
    f.render(f'{J}/ladder_{k}.mp4', a, b - XF, crf=14)


if __name__ == '__main__':
    if sys.argv[1] == 'thumbs': build_thumbs()
    else: render(int(sys.argv[2]))
