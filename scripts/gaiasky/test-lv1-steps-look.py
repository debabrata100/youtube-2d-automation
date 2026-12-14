#!/usr/bin/env python3
"""Look test for long video 1 ("What if Earth moved to the centre?"): how does Gaia Sky render the sky at each
step of the journey toward the galactic centre? Renders 8 still views (a few frames each) instead of flights,
so we can decide per step whether to use Gaia Sky, a real telescope image, or our modelled sky.

Views (distances are from the galactic centre; the Sun is at ~26,700 ly):
  1-home          at the Sun, looking at the galactic centre (our real direction to it)
  2-step1-22k     5,000 ly in (the next spiral arm), looking at the centre
  3-lagoon        ~150 ly from the Lagoon Nebula, looking at it ("fly past the Lagoon Nebula")
  4-step2-13k     halfway in (13,500 ly from the centre), looking at the centre
  5-step2-side    halfway in, looking sideways along the disc
  6-step3-bulge   3,000 ly from the centre (inside the bulge), looking at the centre
  7-step4-centre  50 ly from the centre, looking at it
  8-pullout       60,000 ly above the disc, looking down at the whole galaxy (the ending pull-out)
Usage (Gaia Sky open, FULL SCREEN, star catalogue Gaia DR4 1M enabled):
    ~/gaiasky-venv/bin/python test-lv1-steps-look.py OUTPUT_FOLDER
"""
import math, os, sys, json
from py4j.clientserver import ClientServer, JavaParameters
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.environ.get('GAIA_FRAMES', '/Volumes/Gahanarka-SSD/gaia-frames'), "gaiasky-lv1-test")); os.makedirs(OUT, exist_ok=True)
W, H, FPS, FOV = 1920, 1080, 30, 60.0
KM_PER_LY = 9.4607e12
R0_LY = 26_700
gateway = ClientServer(java_parameters=JavaParameters(auto_convert=True)); gs = gateway.entry_point
failed, info = [], []
def tryc(label, fn, *a):
    try: return fn(*a)
    except Exception as e: failed.append(f"{label}: {str(e).splitlines()[0][:140]}"); return None
def add(a, b): return [x + y for x, y in zip(a, b)]
def sub(a, b): return [x - y for x, y in zip(a, b)]
def mul(v, s): return [c * s for c in v]
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def norm(v): m = math.sqrt(dot(v, v)); return [c / m for c in v]
def cross(a, b): return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
def perp(v, ax): return norm(sub(v, mul(ax, dot(v, ax))))
def eq_dir(ra, dec): return norm(list(gs.equatorialToInternalCartesian(float(ra), float(dec), 1.0)))
try:
    tryc("stopSimulationTime", gs.stopSimulationTime)
    for key in ("element.labels", "element.orbits", "element.locations", "element.equatorial", "element.ecliptic", "element.galactic",
                "element.constellations", "element.boundaries", "element.ruler", "element.titles", "element.others"):
        tryc(f"hide {key}", gs.setVisibility, key, False)
    for key in ("element.galaxies", "element.milkyway", "element.nebulae", "element.stars"):
        tryc(f"show {key}", gs.setVisibility, key, True)
    tryc("setFov", gs.setFov, FOV)
    for fn in ("setCrosshairVisibility", "setFocusCrosshairVisibility", "setClosestCrosshairVisibility", "setHomeCrosshairVisibility"):
        tryc(fn, getattr(gs, fn), False)
    tryc("setLensFlare", gs.setLensFlare, False)
    tryc("setCameraFocusInstant", gs.setCameraFocusInstant, "Earth"); gs.sleepFrames(5)
    sun = list(gs.getObjectPosition("Sun", "km"))
    gc_dir = eq_dir(266.40500, -28.93617)                       # Sagittarius A*
    ngp = perp(eq_dir(192.85948, 27.12825), gc_dir)              # north galactic pole, made exactly perpendicular
    side = norm(cross(ngp, gc_dir))                              # along the disc, 90 deg from the centre
    gc = add(sun, mul(gc_dir, R0_LY * KM_PER_LY))
    def at_from_centre(d_ly): return add(gc, mul(gc_dir, -d_ly * KM_PER_LY))
    lag_dir = eq_dir(270.9042, -24.3867); lagoon = add(sun, mul(lag_dir, 4_300 * KM_PER_LY))
    for name in ("Lagoon Nebula", "M8", "Lagoon", "NGC 6523"):
        p = tryc(f"getObjectPosition {name}", gs.getObjectPosition, name, "km")
        if p: lagoon = list(p); info.append(f"Lagoon found as '{name}', {math.dist(lagoon, sun)/KM_PER_LY:,.0f} ly from the Sun"); break
    else: info.append("Lagoon object not found: using its sky position at 4,300 ly")
    views = [
        ("1-home", sun, gc_dir, ngp),
        ("2-step1-22k", at_from_centre(22_000), gc_dir, ngp),
    ]
    lp = add(lagoon, add(mul(lag_dir, -150 * KM_PER_LY), mul(side, 40 * KM_PER_LY))); ll = norm(sub(lagoon, lp))
    views.append(("3-lagoon", lp, ll, perp(ngp, ll)))
    views.append(("4-step2-13k", at_from_centre(13_500), gc_dir, ngp))
    views.append(("5-step2-side", at_from_centre(13_500), side, ngp))
    views.append(("6-step3-bulge", at_from_centre(3_000), gc_dir, ngp))
    views.append(("7-step4-centre", at_from_centre(50), gc_dir, ngp))
    pp = add(gc, add(mul(ngp, 60_000 * KM_PER_LY), mul(gc_dir, -20_000 * KM_PER_LY))); pl = norm(sub(gc, pp))
    views.append(("8-pullout", pp, pl, perp(gc_dir, pl)))
    gs.setCameraFree(); tryc("disableGui", gs.disableGui)
    for name, p, l, u in views:
        gs.setCameraPosition(p); gs.setCameraDirection(l); gs.setCameraUp(u); gs.sleepFrames(30)
        sub_out = os.path.join(OUT, name); os.makedirs(sub_out, exist_ok=True)
        gs.configureFrameOutput(W, H, FPS, sub_out, "view"); gs.setFrameOutput(True); gs.sleepFrames(4); gs.setFrameOutput(False)
        gs.sleepFrames(4)
    json.dump({"info": info, "failed": failed}, open(os.path.join(OUT, "report.json"), "w"), indent=1)
finally:
    tryc("enableGui", gs.enableGui); tryc("setCameraFree", gs.setCameraFree); gateway.shutdown()
print("Views in", OUT, ":", sorted(d for d in os.listdir(OUT) if os.path.isdir(os.path.join(OUT, d))))
for line in info: print(line)
print("Calls that failed (tell Claude):" if failed else "All calls worked.")
for f in failed: print("  -", f)
