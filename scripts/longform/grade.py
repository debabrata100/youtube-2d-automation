"""One colour grade for the whole film (the channel look): gentle contrast, deep-blue shadows, warm highlights,
soft highlight glow, vignette, fine grain. Tables are built once per canvas size."""
import functools, numpy as np, cv2


@functools.lru_cache(maxsize=2)
def tables(W, H):
    x = np.arange(256, dtype=np.float32) / 255
    s = np.clip(.5 + (x - .5) * 1.07, 0, 1)                                                  # gentle contrast
    s = np.clip(s ** 1.03, 0, 1)
    b = np.clip(s + .028 * (1 - x) ** 3, 0, 1)                                              # deep-blue shadows
    g = np.clip(s + .008 * (1 - x) ** 3, 0, 1)
    r = np.clip(s + .02 * x ** 2 * (1 - x) * 4 * .5, 0, 1)                                  # warm highlights
    lut = np.stack([b, g, r], 1)[None] * 255
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    v = 1 - .2 * np.clip((np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2)) - .55) / .9, 0, 1) ** 1.6
    vig = np.repeat(v[..., None], 3, 2)
    rng = np.random.default_rng(5); grains = [rng.normal(0, 3.2, (H // 2, W // 2)).astype(np.float32) for _ in range(6)]
    grains = [np.repeat(cv2.resize(g_, (W, H), interpolation=cv2.INTER_LINEAR)[..., None], 3, 2) for g_ in grains]
    return lut.astype(np.uint8), vig, grains


def grade(img, t, fps=30):
    H, W = img.shape[:2]
    lut, vig, grains = tables(W, H)
    out = cv2.LUT(img, lut)
    sm = cv2.resize(out, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    hi = cv2.subtract(sm, np.full_like(sm, 170)); hi = cv2.GaussianBlur(hi, (0, 0), 5)
    out = cv2.addWeighted(out, 1.0, cv2.resize(hi, (W, H), interpolation=cv2.INTER_LINEAR), .45, 0)
    f = out.astype(np.float32) * vig + grains[int(t * fps) % len(grains)]
    return np.clip(f, 0, 255).astype(np.uint8)
