"""Render single frames by shot name and shot-local second: python3 stills_m3.py OUTDIR name:sec [name:sec ...]"""
import os, sys, time, cv2
import film7 as F
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
film = F.Film()
starts = {}
for i, x in enumerate(F.FR):
    starts.setdefault(F.SHOTS[x[1]]['name'], i)
for a in sys.argv[2:]:
    nm, s = a.split(':'); f = starts[nm] + int(round(float(s) * F.FPS))
    if os.path.exists(f'{out}/{nm}_{s}.jpg'): continue      # already made
    t0 = time.time(); im = film.frame(f)
    cv2.imwrite(f'{out}/{nm}_{s}.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, 92]); print(nm, s, f'{time.time()-t0:.1f}s', flush=True)
