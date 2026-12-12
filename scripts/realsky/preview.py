"""Real-sky kit, scouting: render the real sky for a place and local time, label the Moon, planets and bright stars,
and print where they are (altitude/azimuth). Use it to judge a topic in minutes ("is Jupiter up at 8 pm in Delhi?").

  python3 scripts/realsky/preview.py --place kolkata --date 2026-12-24 --time 19:30 --az 70 --alt 25 --vfov 75 \
      --out /tmp/sky.jpg [--roof] [--stars 3.0] [--moon-scale 1]
  (--az/--alt default: point at the Moon)
"""
import argparse, os, sys, math, cv2, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sky as RS, overlays as O, roof as RF

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--place', default='kolkata'); ap.add_argument('--date', required=True); ap.add_argument('--time', default='19:30')
    ap.add_argument('--az', type=float); ap.add_argument('--alt', type=float); ap.add_argument('--vfov', type=float, default=75)
    ap.add_argument('--out', default='/tmp/realsky-preview.jpg'); ap.add_argument('--roof', action='store_true')
    ap.add_argument('--stars', type=float, default=1.6, help='label stars brighter than this magnitude')
    ap.add_argument('--moon-scale', type=float, default=1.0)
    a = ap.parse_args()
    y, mo, d = map(int, a.date.split('-')); hh, mm = map(int, a.time.split(':'))
    pl = RS.PLACES[a.place]; jd, lst = RS.when(pl, y, mo, d, hh + mm / 60)
    probe = RS.Cam(0, 45, 90, 1080, 1920, pl.lat, lst)
    B = RS.bodies(probe, jd)
    az = a.az if a.az is not None else B['moon']['az']; alt = a.alt if a.alt is not None else max(20, B['moon']['alt'])
    c = RS.Cam(az, alt, a.vfov, 1080, 1920, pl.lat, lst)
    img, _ = RS.render_sky(c, RS.load_catalog()[0], mw_gain=1.0, glow_city=0.35, sres=1.4)
    out = RS.tonemap(img * 1.12)
    B = RS.draw_bodies(out, c, jd, moon_scale=a.moon_scale)
    if a.roof: out = RF.over(out, RF.rooftop())
    bgra, s, cx = O.surface(out)
    print(f'{pl.name} {a.date} {a.time} (UT {jd:.3f}); camera az {az:.0f} alt {alt:.0f} vfov {a.vfov:.0f}')
    for n, b in B.items():
        extra = f" illum {b['illum']*100:.0f}%  dist {b['dist_km']:,.0f} km  size {b['diam_deg']*60:.1f}'" if n == 'moon' else f" dist {b['dist_au']:.2f} au"
        print(f'  {n:8s} alt {b["alt"]:5.1f}  az {b["az"]:5.1f}{extra}')
        if 0 <= b['x'] < 1080 and 0 <= b['y'] < 1920 and b['alt'] > 0:
            O.label(cx, n.upper(), b['x'] + 26, b['y'] + 10, 30, O.GOLD, 1, 'l')
    cat, hr = RS.load_catalog()
    import json
    names = {r['HR']: r.get('N') for r in json.load(open(RS.CAT)) if r.get('N')}
    for row, h in zip(cat, hr):
        if row[2] < a.stars and h in names:
            x, yv = c.project(row[0], row[1]); v = c.eq_to_enu(row[0], row[1])
            if 0 <= x < 1080 and 0 <= yv < 1920 and v[2] > 0:
                O.label(cx, names[h], x + 16, yv + 8, 24, (.8, .85, 1), .9, 'l')
    s.flush(); cv2.imwrite(a.out, cv2.cvtColor(bgra, cv2.COLOR_BGRA2BGR)); print('wrote', a.out)

if __name__ == '__main__':
    main()
