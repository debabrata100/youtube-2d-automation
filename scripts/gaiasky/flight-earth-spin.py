"""Gaia Sky shot for the Short "How We REALLY Move Through Space", beat 5 (15.2-20.0 s):
"Since you started watching, you've travelled thousands of kilometres."

Earth from ~30,000 km, sunlit (India near noon), turning fast (simulation clock at 1 hour per second, so the
continents visibly move) while the camera drifts 30 degrees around it, so the stars slide past too. Everything moves.

Writes frames (spin_*.jpg, screen-shaped 3072x1920; crop the centre 1080 later) and camera.json (Earth's on-screen
position in the 1080x1920 crop per frame).

Usage (Gaia Sky open, FULL SCREEN, Gaia DR4 1M stars enabled):
    ~/gaiasky-venv/bin/python flight-earth-spin.py OUTPUT_FOLDER [--preview]
"""
import json
import math
import os
import sys
import time
from datetime import datetime, timedelta, timezone

from py4j.clientserver import ClientServer, JavaParameters

OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else os.path.join(os.environ.get('GAIA_FRAMES', '/Volumes/Gahanarka-SSD/gaia-frames'), "gaiasky-earth-spin"))
PREVIEW = "--preview" in sys.argv
os.makedirs(OUT, exist_ok=True)
FPS = 30
W, H = (1536, 960) if PREVIEW else (3072, 1920)
CROP_W, CROP_H = 1080, 1920
FOV = 55.0
TOTAL_S = 6.0                     # same length for the preview (half size) so framing matches
DIST_KM = 30_000
SWEEP_DEG = 50.0                  # camera circles westward around Earth: continents slide west-to-east, as Earth turns
SIM_HOURS_PER_S = 0.0             # clock held still: changing it per frame makes Gaia Sky report Earth a step late (camera aims off)
EARTH_Y = 1010                    # Earth's centre in the final crop (a little below the middle)
START = datetime(2026, 12, 6, 4, 0, 0, tzinfo=timezone.utc)   # India mid-morning -> early afternoon during the shot
STAR_BRIGHTNESS = 44.0
DEFAULT_STAR_BRIGHTNESS = 36.18421

gateway = ClientServer(java_parameters=JavaParameters(auto_convert=True))
gs = gateway.entry_point
failed, info = [], []


def tryc(label, fn, *args):
    try:
        return fn(*args)
    except Exception as e:  # noqa: BLE001
        failed.append(f"{label}: {str(e).splitlines()[0][:140]}")
        return None


def add(a, b): return [x + y for x, y in zip(a, b)]
def sub(a, b): return [x - y for x, y in zip(a, b)]
def mul(v, s): return [c * s for c in v]
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def norm(v):
    m = math.sqrt(dot(v, v)); return [c / m for c in v]
def cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
def perp(v, axis): return norm(sub(v, mul(axis, dot(v, axis))))
def smooth(t):
    t = min(max(t, 0.0), 1.0); return t * t * (3 - 2 * t)


def rot(v, axis, ang):
    """Rodrigues rotation of v about unit axis."""
    c, s = math.cos(ang), math.sin(ang)
    return add(add(mul(v, c), mul(cross(axis, v), s)), mul(axis, dot(axis, v) * (1 - c)))


def set_time(dt):
    gs.setSimulationTime(dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second, int(dt.microsecond / 1000))


try:
    tryc("stopSimulationTime", gs.stopSimulationTime)
    for key in ("element.labels", "element.orbits", "element.locations", "element.equatorial", "element.ecliptic",
                "element.galactic", "element.constellations", "element.boundaries", "element.ruler", "element.titles",
                "element.others", "element.galaxies", "element.nebulae", "element.clusters", "element.meshes"):
        tryc(f"setVisibility {key}", gs.setVisibility, key, False)
    tryc("setFov", gs.setFov, FOV)
    for fn in ("setCrosshairVisibility", "setFocusCrosshairVisibility", "setClosestCrosshairVisibility", "setHomeCrosshairVisibility"):
        tryc(fn, getattr(gs, fn), False)
    tryc("setLensFlare", gs.setLensFlare, False)
    tryc("setMotionBlur", gs.setMotionBlur, False)
    tryc("setStarBrightness", gs.setStarBrightness, STAR_BRIGHTNESS)

    # instant focus (goToObject waits for the fly-in animation and can hang)
    if tryc("setCameraFocusInstant", gs.setCameraFocusInstant, "Earth") is None and any("setCameraFocusInstant" in f for f in failed):
        gs.goToObject("Earth")
    gs.sleepFrames(10)
    set_time(START)
    gs.sleepFrames(3)
    cel_n = norm(list(gs.equatorialToInternalCartesian(0.0, 90.0, 1.0)))

    F = (CROP_H / 2) / math.tan(math.radians(FOV / 2))

    def camera_at(t, earth, sun):
        s_dir = norm(sub(sun, earth))
        out0 = perp(add(s_dir, mul(cel_n, 0.45)), cel_n)            # sunward, in the equator plane
        ang = math.radians(SWEEP_DEG / 2 - SWEEP_DEG * (t / max(TOTAL_S, 1e-6)))   # decreasing longitude = westward, steady speed
        out = rot(out0, cel_n, ang)
        out = norm(add(out, mul(cel_n, 0.42)))                      # a little north of the equator: India in view
        pos = add(earth, mul(out, DIST_KM))
        look = norm(sub(earth, pos))
        up = perp(cel_n, look)
        look = norm(add(look, mul(up, (EARTH_Y - CROP_H / 2) / F)))  # aim above Earth so it sits below centre
        up = perp(cel_n, look)
        return pos, look, up

    def project(p, pos, look, up):
        right = norm(cross(look, up))
        v = sub(p, pos); z = dot(v, look)
        if z <= 0: return None
        return [round(CROP_W / 2 + F * dot(v, right) / z, 2), round(CROP_H / 2 - F * dot(v, up) / z, 2)]

    gs.setCameraFree()
    tryc("disableGui", gs.disableGui)
    e0 = list(gs.getObjectPosition("Earth", "km")); s0 = list(gs.getObjectPosition("Sun", "km"))
    p0, l0, u0 = camera_at(0.0, e0, s0)
    gs.setCameraPosition(p0); gs.setCameraDirection(l0); gs.setCameraUp(u0)
    gs.sleep(1.0)

    gs.configureFrameOutput(W, H, FPS, OUT, "spin")
    gs.setFrameOutput(True)
    n_total = int(round(TOTAL_S * FPS)) + 1          # +1: the first saved frame is one step behind (dropped later)
    frames = []
    t_start = time.time()
    for i in range(n_total):
        t = i / FPS
        if SIM_HOURS_PER_S:
            set_time(START + timedelta(hours=SIM_HOURS_PER_S * t))
            earth = list(gs.getObjectPosition("Earth", "km")); sun = list(gs.getObjectPosition("Sun", "km"))
        else:
            earth, sun = e0, s0
        pos, look, up = camera_at(t, earth, sun)
        gs.setCameraPosition(pos); gs.setCameraDirection(look); gs.setCameraUp(up)
        gs.sleepFrames(1)
        frames.append({"f": i, "earth": project(earth, pos, look, up)})
        if i % 60 == 0:
            print(f"  frame {i}/{n_total}")
    gs.setFrameOutput(False)
    info.append(f"render loop took {time.time() - t_start:.0f} s for {n_total} frames")
    with open(os.path.join(OUT, "camera.json"), "w") as fh:
        json.dump({"fps": FPS, "fovDeg": FOV, "crop": [CROP_W, CROP_H], "render": [W, H], "start": START.isoformat(),
                   "distKm": DIST_KM, "earthRadiusKm": 6371, "frames": frames}, fh)
finally:
    tryc("enableGui", gs.enableGui)
    tryc("restore star brightness", gs.setStarBrightness, DEFAULT_STAR_BRIGHTNESS)
    tryc("setCameraFree", gs.setCameraFree)
    gateway.shutdown()

n_files = len([f for f in os.listdir(OUT) if f.startswith("spin")])
print(f"Frames in {OUT}: {n_files}")
for line in info: print(line)
if failed:
    print("Calls that failed (tell Claude):")
    for f in failed: print("  -", f)
else:
    print("All calls worked.")
