#!/usr/bin/env python3
"""Look test for Short 30 (Part 2): how does Gaia Sky render the Milky Way from outside, and Andromeda (M31)?
Renders 6 still views (a few frames each) instead of a flight, so we can decide before building one.

Views:
  1  Part 1's last pose: the Milky Way from ~115,000 ly, tilted (where Part 1 ended)
  2  further out, ~600,000 ly: the Milky Way small, looking toward Andromeda
  3  halfway (~1.2 million ly from us), looking at Andromeda
  4  ~400,000 ly from Andromeda, looking at it
  5  ~150,000 ly from Andromeda (close-up)
  6  from near Andromeda, looking back at the Milky Way
Usage (Gaia Sky open, FULL SCREEN, star catalogue Gaia DR4 1M enabled):
    ~/gaiasky-venv/bin/python test-andromeda-look.py OUTPUT_FOLDER
"""
import math, os, sys, json
from py4j.clientserver import ClientServer, JavaParameters
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.environ.get('GAIA_FRAMES', '/Volumes/Gahanarka-SSD/gaia-frames'), "gaiasky-andromeda-test")); os.makedirs(OUT, exist_ok=True)
W, H, FPS, FOV = 1536, 960, 30, 55.0
KM_PER_LY = 9.4607e12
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
    tryc("show galaxies", gs.setVisibility, "element.galaxies", True)
    tryc("show milky way", gs.setVisibility, "element.milkyway", True)
    tryc("setFov", gs.setFov, FOV)
    for fn in ("setCrosshairVisibility", "setFocusCrosshairVisibility", "setClosestCrosshairVisibility", "setHomeCrosshairVisibility"):
        tryc(fn, getattr(gs, fn), False)
    tryc("setLensFlare", gs.setLensFlare, False)
    tryc("setCameraFocusInstant", gs.setCameraFocusInstant, "Earth"); gs.sleepFrames(5)   # instant: no slow flight
    sun = list(gs.getObjectPosition("Sun", "km"))
    m31 = None
    for name in ("Andromeda", "M31", "Andromeda galaxy", "Andromeda Galaxy", "NGC 224"):
        p = tryc(f"getObjectPosition {name}", gs.getObjectPosition, name, "km")
        if p: m31 = list(p); info.append(f"Andromeda found as '{name}', {math.dist(m31, sun)/KM_PER_LY:,.0f} ly from the Sun"); break
    if m31 is None:   # fall back to its sky position at 2.5 million ly
        m31 = add(sun, mul(eq_dir(10.6847, 41.2690), 2.5e6 * KM_PER_LY)); info.append("Andromeda object NOT found: using its sky position at 2.5 Mly")
    to31 = norm(sub(m31, sun))
    gc_dir = eq_dir(266.40500, -28.93617); ngp = perp(eq_dir(192.85948, 27.12825), gc_dir)
    gc = add(sun, mul(gc_dir, 26_700 * KM_PER_LY)); y_gal = norm(cross(ngp, gc_dir))
    outG = norm(add(mul(gc_dir, -math.cos(math.radians(55))), mul(ngp, math.sin(math.radians(55))))); lookG = mul(outG, -1)
    views = []
    views.append(("1-part1-end", add(gc, mul(lookG, -115_000 * KM_PER_LY)), lookG, perp(y_gal, lookG)))
    # 2: behind and above the Milky Way, Andromeda ahead in the same view
    side = perp(ngp, to31)
    p2 = add(gc, add(mul(to31, -500_000 * KM_PER_LY), mul(side, 250_000 * KM_PER_LY)))
    l2 = norm(sub(add(gc, mul(sub(m31, gc), .5)), p2)); views.append(("2-mw-and-m31", p2, l2, perp(side, l2)))
    for name, d in (("3-halfway", 1.25e6), ("4-m31-400k", 4.0e5), ("5-m31-150k", 1.5e5)):
        p = add(m31, add(mul(to31, -d * KM_PER_LY), mul(side, d * .25 * KM_PER_LY)))
        l = norm(sub(m31, p)); views.append((name, p, l, perp(side, l)))
    p6 = add(m31, add(mul(to31, 2.0e5 * KM_PER_LY), mul(side, 1.0e5 * KM_PER_LY)))
    l6 = norm(sub(gc, p6)); views.append(("6-look-back-at-mw", p6, l6, perp(side, l6)))
    gs.setCameraFree(); tryc("disableGui", gs.disableGui)
    for name, p, l, u in views:
        gs.setCameraPosition(p); gs.setCameraDirection(l); gs.setCameraUp(u); gs.sleepFrames(20)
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
