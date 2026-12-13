"""Long video 1 hero shot: Earth at the centre of the galaxy (ILLUSTRATION).

NASA's Earth photo, lit by the blazing galactic core on one side and by a warm all-round starlight glow on the other
(at the centre there is no dark side of the sky), with a thin atmosphere rim, composited over our own galaxy renderer's
view of the nuclear star cluster (the last frame of the Step 4 flight).

Used: behind the title card (coldopen.py), arriving at Step 4 (cut.py), and the thumbnail.
"""
import os, functools, numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
W, H = 1920, 1080
FLIGHTS = os.environ.get('LV1_FLIGHTS', '/tmp/lv1flightsHD')


@functools.lru_cache(maxsize=1)
def core_still():
    """The nuclear star cluster seen from inside our galaxy model (last frame of the Step 4 flight)."""
    cap = cv2.VideoCapture(f'{FLIGHTS}/step4.mp4'); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, n - 3)); ok, fr = cap.read()
    if not ok: fr = np.zeros((H, W, 3), np.uint8)
    return cv2.resize(fr, (W, H), interpolation=cv2.INTER_AREA) if fr.shape[1] != W else fr


@functools.lru_cache(maxsize=1)
def earth_src():
    im = cv2.imread(os.path.join(ROOT, 'assets/nasa/moon-photos/earth.png'), cv2.IMREAD_UNCHANGED)
    a = im[..., 3]; ys, xs = np.where(a > 128); return im[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


@functools.lru_cache(maxsize=16)
def earth_lit(d, lx=.75, ly=-.25, rot=0.0):
    """Earth of diameter d px (BGRA), lit by the core from direction (lx, ly) in the image plane, plus warm
    all-round starlight and a blue atmosphere rim. rot: degrees of spin (cached in 0.5-degree steps)."""
    e = earth_src()
    if rot: M = cv2.getRotationMatrix2D((e.shape[1] / 2, e.shape[0] / 2), rot, 1.0); e = cv2.warpAffine(e, M, (e.shape[1], e.shape[0]), flags=cv2.INTER_LINEAR)
    pad = int(d * .12); D = d + 2 * pad
    e = cv2.resize(e, (d, d), interpolation=cv2.INTER_AREA).astype(np.float32)
    yy, xx = np.mgrid[0:d, 0:d].astype(np.float32); nx = (xx - d / 2) / (d / 2); ny = (yy - d / 2) / (d / 2)
    r2 = nx * nx + ny * ny; nz = np.sqrt(np.clip(1 - r2, 0, 1))
    L = np.array([lx, ly, .55], np.float32); L /= np.linalg.norm(L)
    lam = np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0, 1)
    warm = np.array([150, 205, 255], np.float32) / 255                   # BGR tint of the core's light
    shade = (.30 + .95 * lam)[..., None] * (warm * .35 + .65)
    rgb = np.clip(e[..., :3] * shade, 0, 255)
    out = np.zeros((D, D, 4), np.float32); out[pad:pad + d, pad:pad + d, :3] = rgb; out[pad:pad + d, pad:pad + d, 3] = e[..., 3]
    # atmosphere: a thin rim inside the limb and a soft glow outside it, brightest toward the light
    Y, X = np.mgrid[0:D, 0:D].astype(np.float32); R = np.hypot(X - D / 2, Y - D / 2) / (d / 2)
    side = np.clip(.45 + .55 * (((X - D / 2) * L[0] + (Y - D / 2) * L[1]) / (d / 2)), .25, 1)
    glow = (np.exp(-((R - 1.0) / .035) ** 2) * .9 + np.exp(-np.clip(R - 1, 0, None) / .06) * (R > 1) * .55) * side
    gcol = np.array([255, 215, 170], np.float32)
    out[..., :3] = out[..., :3] + glow[..., None] * gcol * (1 - out[..., 3:4] / 255 * .6)
    out[..., 3] = np.clip(np.maximum(out[..., 3], glow * 255), 0, 255)
    return np.clip(out, 0, 255).astype(np.uint8)


def paste(img, bgra, cx, cy):
    h, w = bgra.shape[:2]; x0, y0 = int(cx - w / 2), int(cy - h / 2)
    a0, b0 = max(0, y0), max(0, x0); a1, b1 = min(img.shape[0], y0 + h), min(img.shape[1], x0 + w)
    if a1 <= a0 or b1 <= b0: return img
    s = bgra[a0 - y0:a1 - y0, b0 - x0:b1 - x0].astype(np.float32); al = s[..., 3:4] / 255
    roi = img[a0:a1, b0:b1].astype(np.float32); img[a0:a1, b0:b1] = np.clip(roi * (1 - al) + s[..., :3] * al, 0, 255).astype(np.uint8)
    return img


def hero(t, d_total, base=None, x0=.33, x1=.31, y0=.56, y1=.54, s0=560, s1=620, push=(1.0, 1.06)):
    """Earth drifting in front of the core. t in seconds into the shot; positions as fractions of the frame."""
    u = min(1.0, max(0.0, t / d_total)) if d_total > 0 else 1.0; e_ = u * u * (3 - 2 * u)
    bg = core_still() if base is None else base
    z = push[0] + (push[1] - push[0]) * e_
    if z != 1.0:
        M = cv2.getRotationMatrix2D((W * .62, H * .5), 0, z); bg = cv2.warpAffine(bg, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    img = bg.copy()
    d = int(s0 + (s1 - s0) * e_); cx = W * (x0 + (x1 - x0) * e_); cy = H * (y0 + (y1 - y0) * e_)
    # light comes from the core (right of Earth); a soft warm wash ties Earth into the scene
    e = earth_lit(d - d % 4, .8, -.2, round(-4 * e_ * 2) / 2)
    return paste(img, e, cx, cy)


if __name__ == '__main__':
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/hero.png'
    cv2.imwrite(out, hero(3, 6)); print('wrote', out)
