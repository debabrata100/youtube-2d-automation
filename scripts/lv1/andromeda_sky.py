"""Long video 1, Home: our real evening sky from Kolkata in December with Andromeda (M31) marked. Writes a 2x image
(3840x2160) to the layer cache plus Andromeda's screen position, for the "to Andromeda and beyond" shot."""
import os, sys, json, numpy as np, cv2
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'realsky'))
import sky as RS
pl = RS.PLACES['kolkata']; jd, lst = RS.when(pl, 2026, 12, 16, 19.5)
probe = RS.Cam(0, 45, 90, 3840, 2160, pl.lat, lst)
alt, az = RS.altaz(probe, 10.6847, 41.2690)
c = RS.Cam(az + 8, max(25, alt - 16), 64, 3840, 2160, pl.lat, lst)       # Andromeda in the upper middle
img, _ = RS.render_sky(c, RS.load_catalog()[0], mw_gain=1.1, glow_city=0.3, sres=2.6)
out = RS.tonemap(img * 1.15)
x, y = c.project(10.6847, 41.2690)
cache = '/tmp/lv1cache'; os.makedirs(cache, exist_ok=True)
cv2.imwrite(f'{cache}/andromeda-sky.png', out)
json.dump(dict(x=float(x), y=float(y), alt=float(alt), az=float(az)), open(f'{cache}/andromeda-sky.json', 'w'))
print('M31 at', x, y, 'alt/az', alt, az)
