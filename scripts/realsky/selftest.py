"""Real-sky kit self-test (free, ~2 s): checks the ephemeris against published values and the renderer's geometry.
  python3 scripts/realsky/selftest.py
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ephem as E, sky as RS

def check(name, got, want, tol):
    ok = abs(got - want) <= tol
    print(f'{"PASS" if ok else "FAIL"}  {name}: {got:.3f} (want {want} ± {tol})'); return ok

ok = True
# Jupiter closest approach 10 Feb 2027 15:31 UTC: RA 09h37m40s, Dec +15°15', 652 million km (in-the-sky.org, EarthSky)
ra, de, r = E.planet('jupiter', E.jd_utc(2027, 2, 10, 15.52))
ok &= check('Jupiter RA (deg)', ra, 144.417, 0.1); ok &= check('Jupiter Dec', de, 15.25, 0.1); ok &= check('Jupiter dist (M km)', r * 149.598, 652, 2)
# Full Moon 24 Dec 2026 01:28 UTC (moongiant): fully lit; supermoon distance < 360,000 km
jd = E.jd_utc(2026, 12, 24, 1.47); _, _, dist, _ = E.moon(jd)
ok &= check('Moon illum at full', E.moon_illumination(jd), 1.0, 0.005); ok &= check('Moon dist (k km)', dist / 1000, 356.7, 3)
ok &= check('Moon illum at new (9 Dec 00:51)', E.moon_illumination(E.jd_utc(2026, 12, 9, 0.85)), 0.0, 0.01)
ok &= check('Moon illum at first quarter (17 Dec 05:42)', E.moon_illumination(E.jd_utc(2026, 12, 17, 5.7)), 0.5, 0.02)
# Mars at opposition 19 Feb 2027 ~10.5 deg east of Jupiter (Cambridge calendar)
jd = E.jd_utc(2027, 2, 19, 17); rm, dm, _ = E.planet('mars', jd); rj, dj, _ = E.planet('jupiter', jd)
sep = math.degrees(math.acos(math.sin(math.radians(dm)) * math.sin(math.radians(dj)) + math.cos(math.radians(dm)) * math.cos(math.radians(dj)) * math.cos(math.radians(rm - rj))))
ok &= check('Mars-Jupiter separation (deg)', sep, 10.5, 0.8)
# Geometry: Andromeda from Kolkata, 19:30 IST 16 Dec 2026 is ~68 deg up toward the NNW (Short 31)
pl = RS.PLACES['kolkata']; jd, lst = RS.when(pl, 2026, 12, 16, 19.5)
c = RS.Cam(343, 52, 62, 1080, 1920, pl.lat, lst); alt, az = RS.altaz(c, 10.6847, 41.269)
ok &= check('M31 altitude', alt, 68.0, 1.0); ok &= check('M31 azimuth', az, 333.0, 2.0)
print('ALL PASS' if ok else 'SOME CHECKS FAILED'); sys.exit(0 if ok else 1)
