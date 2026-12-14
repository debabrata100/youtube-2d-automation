"""Gaia Sky TEST for Short 29 ("The Saptarishi is falling apart").

Does Gaia Sky move stars by their proper motions when the clock jumps far ahead?
Takes 4 stills of Ursa Major (now, +50,000, +100,000 years, and now again) and prints where Gaia Sky
puts the Big Dipper stars at each time, so we can compare with our own calculation.

Usage (Gaia Sky open, FULL SCREEN):
    ~/gaiasky-venv/bin/python test-saptarishi-time.py OUTPUT_FOLDER
"""
import math, os, sys, json
from py4j.clientserver import ClientServer, JavaParameters

OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.environ.get('GAIA_FRAMES', '/Volumes/Gahanarka-SSD/gaia-frames'), "gaiasky-saptarishi-test"))
os.makedirs(OUT, exist_ok=True)
W, H = 1536, 960
FOV = 40.0
CENTRE = (185.0, 56.0)                       # RA, Dec of the Big Dipper's middle
YEARS = [2026, 52026, 102026, 2026]
NAMES = ["Dubhe", "Merak", "Phecda", "Megrez", "Alioth", "Mizar", "Alcor", "Alkaid"]

gateway = ClientServer(java_parameters=JavaParameters(auto_convert=True))
gs = gateway.entry_point
failed, report = [], {}

def tryc(label, fn, *a):
    try: return fn(*a)
    except Exception as e:  # noqa
        failed.append(f"{label}: {str(e).splitlines()[0][:160]}"); return None

def sub(a, b): return [x - y for x, y in zip(a, b)]
def add(a, b): return [x + y for x, y in zip(a, b)]
def mul(v, s): return [c * s for c in v]
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def norm(v): m = math.sqrt(dot(v, v)); return [c / m for c in v]
def perp(v, ax): return norm(sub(v, mul(ax, dot(v, ax))))

try:
    tryc("stopSimulationTime", gs.stopSimulationTime)
    for key in ("element.labels", "element.orbits", "element.locations", "element.equatorial", "element.ecliptic",
                "element.galactic", "element.constellations", "element.boundaries", "element.ruler", "element.titles",
                "element.others", "element.meshes", "element.planets", "element.moons", "element.asteroids"):
        tryc(f"setVisibility {key}", gs.setVisibility, key, False)
    for fn in ("setCrosshairVisibility", "setFocusCrosshairVisibility", "setClosestCrosshairVisibility", "setHomeCrosshairVisibility"):
        tryc(fn, getattr(gs, fn), False)
    tryc("setFov", gs.setFov, FOV)
    tryc("setLensFlare", gs.setLensFlare, False)
    tryc("setCameraFocusInstant", gs.setCameraFocusInstant, "Earth")
    gs.sleepFrames(10)
    gs.setCameraFree()
    tryc("disableGui", gs.disableGui)

    for i, y in enumerate(YEARS):
        tryc(f"setSimulationTime {y}", gs.setSimulationTime, y, 6, 1, 0, 0, 0, 0)
        gs.sleepFrames(20)
        earth = list(gs.getObjectPosition("Earth", "km"))
        look = norm(list(gs.equatorialToInternalCartesian(CENTRE[0], CENTRE[1], 1.0)))
        north = norm(list(gs.equatorialToInternalCartesian(0.0, 90.0, 1.0)))
        pos = add(earth, mul(look, 3.0e6))              # just beyond Earth, Earth behind the camera
        gs.setCameraPosition(pos); gs.setCameraDirection(look); gs.setCameraUp(perp(north, look))
        gs.sleepFrames(20)
        stars = {}
        for n in NAMES:
            p = tryc(f"getObjectPosition {n} @{y}", gs.getObjectPosition, n, "pc")
            if p is not None:
                p = list(p); d = sub(p, mul(pos, 1 / 3.0857e13))
                stars[n] = [round(c, 4) for c in p]
        report[str(y) + f"#{i}"] = stars
        gs.configureFrameOutput(W, H, 30, OUT, f"sky{i}_{y}")
        gs.setFrameOutput(True); gs.sleepFrames(3); gs.setFrameOutput(False)
        print(f"  still {i}: year {y}")
finally:
    tryc("setSimulationTime back to now", gs.setSimulationTime, 2026, 12, 6, 8, 0, 0, 0)
    tryc("enableGui", gs.enableGui)
    tryc("setCameraFree", gs.setCameraFree)
    gateway.shutdown()

with open(os.path.join(OUT, "positions.json"), "w") as fh: json.dump(report, fh, indent=1)
print("Files:", sorted(os.listdir(OUT)))
print(json.dumps(report, indent=1)[:3000])
if failed:
    print("Calls that failed (tell Claude):"); [print("  -", f) for f in failed]
else:
    print("All calls worked.")
