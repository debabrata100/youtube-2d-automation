"""Equirectangular sky (galactic longitude/latitude) for the relativity renderers: Gaia's Milky Way glow (ESA/Gaia/DPAC,
CC BY-SA 3.0 IGO) with the bright Yale catalogue stars redrawn as sharp points in their blackbody colours.
usage: python3 make_sky.py OUT.ppm [width] [glow_gain]"""
import sys, numpy as np, cv2
sys.path[:0] = ['scripts/realsky', 'scripts']
import sky as RS
out = sys.argv[1]; W = int(sys.argv[2]) if len(sys.argv) > 2 else 4096; gain = float(sys.argv[3]) if len(sys.argv) > 3 else 0.35
H = W // 2
m = cv2.imread(RS.GAIA).astype(np.float32) / 255
m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)); m = cv2.GaussianBlur(m, (0, 0), 1.2)
sky = cv2.resize(m, (W, H), interpolation=cv2.INTER_CUBIC)
sky = np.clip((sky - 0.08) / 0.92, 0, 1) ** 1.3 * gain
cat = RS.load_catalog()[0]; D = np.pi / 180
ra, dec, mag, T = cat[:, 0] * D, cat[:, 1] * D, cat[:, 2], cat[:, 3]
eq = np.stack([np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)], -1); g = eq @ RS.RG.T
l = np.arctan2(g[:, 1], g[:, 0]); b = np.arcsin(np.clip(g[:, 2], -1, 1))
x = (0.5 - l / (2 * np.pi)) * W; y = (0.5 - b / np.pi) * H
def bbc(t):
    t = t / 100; r = 1.0 if t <= 66 else min(1, 1.29293618606 * (t - 60) ** -0.1332047592)
    gg = (0.390081578769 * np.log(t) - 0.631841443788) if t <= 66 else 1.12989086089 * (t - 60) ** -0.0755148492
    bl = 1.0 if t >= 66 else (0 if t <= 19 else 0.543206789110 * np.log(t - 10) - 1.19625408914)
    return np.clip([bl, gg, r], 0, 1)
for xi, yi, mi, ti in zip(x, y, mag, T):
    f = 10 ** (-0.4 * (mi - 1.0)); c = bbc(max(ti, 2500)) * min(1.0, 0.25 + f)
    rad = 1.0 + 1.2 * max(0, 3 - mi) / 4
    cv2.circle(sky, (int(xi), int(yi)), int(round(rad)), tuple(float(v) for v in c), -1, cv2.LINE_AA)
img = (np.clip(sky, 0, 1) * 255).astype(np.uint8)
cv2.imwrite(out, img); print('sky', out, img.shape)
