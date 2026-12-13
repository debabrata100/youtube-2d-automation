"""Turn the ESO Lagoon photo into a starless, alpha-feathered nebula sprite (linear RGB + alpha), so it can sit in the
3D star field without doubling stars. Credit stays ESO/VPHAS+ team (CC BY 4.0), modified (stars removed, cropped).
python3 nebula_prep.py eso1403a.tif out.npz"""
import sys, cv2, numpy as np
im = cv2.imread(sys.argv[1]); im = cv2.resize(im, (4089, int(im.shape[0] * 4089 / im.shape[1])), interpolation=cv2.INTER_AREA) if im.shape[1] > 4500 else im
im = im.astype(np.float32) / 255
# remove stars: grey opening (small bright points) then a gentle blur to hide residue
k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))
gas = cv2.morphologyEx(im, cv2.MORPH_OPEN, k)
gas = cv2.GaussianBlur(gas, (0, 0), 2.0)
lin = gas ** 2.2
# background: median of the darkest regions -> subtract, so empty sky becomes transparent
bg = np.percentile(lin.reshape(-1, 3), 20, axis=0); lin = np.clip(lin - bg, 0, None)
lum = lin.mean(2); a = np.clip(lum / np.percentile(lum, 99.5), 0, 1) ** 0.7
H, W = a.shape; yy, xx = np.mgrid[0:H, 0:W]
edge = np.clip(np.minimum.reduce([xx, W - 1 - xx, yy, H - 1 - yy]) / (0.12 * min(H, W)), 0, 1)   # feather the borders
a *= edge ** 1.5; lin *= edge[..., None] ** 1.5
small = cv2.resize(lin[..., ::-1], (W // 2, H // 2), interpolation=cv2.INTER_AREA)    # RGB, 2K
np.savez_compressed(sys.argv[2], rgb=small.astype(np.float16), alpha=cv2.resize(a, (W // 2, H // 2)).astype(np.float16), width_ly=72.6, height_ly=72.6 * H / W)
print('sprite', small.shape, 'width 72.6 ly')
