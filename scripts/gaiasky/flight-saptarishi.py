"""Gaia Sky shots for Short 29 "Our Saptarishi Is Falling Apart".

Segments (30 fps), all looking at the Big Dipper from the Solar System unless noted:
  A hook      0.0-3.6 s   clock racing 2026 -> 32,026 (stars already sliding at frame 0)
  B now       3.6-6.0 s   snap back to 2026, hold
  C side      6.0-16.0 s  camera swings ~80 deg round the Ursa Major group (3D: Dubhe/Alkaid sit far behind), holds, swings back
  D lapse    16.0-24.0 s  clock 2026 -> -98,000 -> +102,026
  E zoom     5 s   narrow onto Mizar + Alcor while the clock rewinds +100,000 -> today
  F pair     8 s   zoomed, clock today -> +100,000 (the pair stays together), widen, last 0.6 s rewinds to today (loop)
Writes <seg>_*.jpg (3072x1920, crop the centre 1080x1920) and camera.json (year, fov and each star's
position in the 1080x1920 crop, per frame).

Usage (Gaia Sky open, FULL SCREEN):
    ~/gaiasky-venv/bin/python flight-saptarishi.py OUTPUT_FOLDER [--preview] [--only A,B,...]
"""
import json, math, os, sys, time
from py4j.clientserver import ClientServer, JavaParameters

args = [a for a in sys.argv[1:] if not a.startswith('--')]
OUT = os.path.abspath(args[0] if args else os.path.join(os.environ.get('GAIA_FRAMES', '/Volumes/Gahanarka-SSD/gaia-frames'), "gaiasky-saptarishi"))
PREVIEW = "--preview" in sys.argv
ONLY = None
for a in sys.argv:
    if a.startswith("--only="): ONLY = set(a.split("=", 1)[1].split(","))
os.makedirs(OUT, exist_ok=True)
FPS = 30
W, H = (1536, 960) if PREVIEW else (3072, 1920)
CROP_W, CROP_H = 1080, 1920
FOV_WIDE = 50.0
FOV_ZOOM = 7.0
CENTRE = (187.5, 55.6)                  # RA, Dec the camera looks at
STAR_BRIGHTNESS = 62.0
ZOOM_STAR_BRIGHTNESS = 40.0           # fainter when zoomed in, or the background stars bloat
ROLL_DEG = 45.0                       # tilt the sky so the Dipper (bowl on top, handle down) fits the vertical frame
DEFAULT_STAR_BRIGHTNESS = 36.18421
NOW = 2026
NAMES = {"Dubhe": ["Dubhe"], "Merak": ["Merak"], "Phecda": ["Phecda", "Phad", "Phekda", "Gamma Ursae Majoris", "HIP 58001"],
         "Megrez": ["Megrez"], "Alioth": ["Alioth"], "Mizar": ["Mizar"], "Alcor": ["Alcor"], "Alkaid": ["Alkaid", "Benetnasch"]}
KM_PER_PC = 3.0856776e13

gateway = ClientServer(java_parameters=JavaParameters(auto_convert=True))
gs = gateway.entry_point
failed, info = [], []

def tryc(label, fn, *a):
    try: return fn(*a)
    except Exception as e:  # noqa
        failed.append(f"{label}: {str(e).splitlines()[0][:160]}"); return None

def add(a, b): return [x + y for x, y in zip(a, b)]
def sub(a, b): return [x - y for x, y in zip(a, b)]
def mul(v, s): return [c * s for c in v]
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def norm(v): m = math.sqrt(dot(v, v)); return [c / m for c in v]
def cross(a, b): return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
def perp(v, ax): return norm(sub(v, mul(ax, dot(v, ax))))
def rot(v, ax, ang):
    c, s = math.cos(ang), math.sin(ang)
    return add(add(mul(v, c), mul(cross(ax, v), s)), mul(ax, dot(ax, v) * (1 - c)))
def ease(t): t = min(max(t, 0.0), 1.0); return t * t * (3 - 2 * t)
def lerp(a, b, t): return a + (b - a) * t

def set_year(y):
    y = int(round(y))
    if y == 0: y = 1                     # avoid year 0 edge case
    tryc(f"setSimulationTime {y}", gs.setSimulationTime, y, 6, 1, 0, 0, 0, 0)

found = {}
def star_pos(name):
    for alias in ([found[name]] if name in found else NAMES[name]):
        try:
            p = gs.getObjectPosition(alias, "km")
            if p is not None:
                found[name] = alias; return list(p)
        except Exception:  # noqa
            pass
    return None

# segment timelines: list of (seg, local_t, total) -> state dict
def state(seg, t):
    """Returns year, fov, swing angle (deg), look offset weight for Mizar zoom."""
    if seg == "A": return dict(year=lerp(NOW, NOW + 30000, t / 3.6), fov=FOV_WIDE, swing=0, zoom=0)
    if seg == "B": return dict(year=NOW, fov=FOV_WIDE, swing=0, zoom=0)
    if seg == "C":
        if t < 3.5: sw = 80 * ease(t / 3.5)
        elif t < 8.8: sw = 80
        else: sw = 80 * (1 - ease((t - 8.8) / 1.2))
        return dict(year=NOW, fov=FOV_WIDE, swing=sw, zoom=0)
    if seg == "D":
        if t < 3.0: y = lerp(NOW, -98000, ease(t / 3.0))
        elif t < 3.5: y = -98000
        else: y = lerp(-98000, NOW + 100000, ease((t - 3.5) / 4.5))
        return dict(year=y, fov=FOV_WIDE, swing=0, zoom=0)
    if seg == "E":   # zoom in on Vashishtha + Arundhati while the clock rewinds to today (the wedding star, now)
        z = ease(t / 3.0)
        return dict(year=lerp(NOW + 100000, NOW, ease(t / 3.0)), fov=math.exp(lerp(math.log(FOV_WIDE), math.log(FOV_ZOOM), z)), swing=0, zoom=z)
    if seg == "F":   # zoomed: run 100,000 years forward (the pair stays together), widen, then rewind to today (loop)
        if t < 4.8: y, z = lerp(NOW, NOW + 100000, ease(t / 4.8)), 1.0
        elif t < 5.6: y, z = NOW + 100000, 1.0
        elif t < 7.0: y, z = NOW + 100000, 1 - ease((t - 5.6) / 1.4)
        elif t < 7.4: y, z = NOW + 100000, 0.0
        else: y, z = lerp(NOW + 100000, NOW, ease((t - 7.4) / 0.6)), 0.0
        return dict(year=y, fov=math.exp(lerp(math.log(FOV_WIDE), math.log(FOV_ZOOM), z)), swing=0, zoom=z)

SEGS = [("A", 3.6), ("B", 2.4), ("C", 10.0), ("D", 8.0), ("E", 5.0), ("F", 8.0)]

try:
    tryc("stopSimulationTime", gs.stopSimulationTime)
    for key in ("element.labels", "element.orbits", "element.locations", "element.equatorial", "element.ecliptic",
                "element.galactic", "element.constellations", "element.boundaries", "element.ruler", "element.titles",
                "element.others", "element.meshes", "element.planets", "element.moons", "element.asteroids"):
        tryc(f"setVisibility {key}", gs.setVisibility, key, False)
    for fn in ("setCrosshairVisibility", "setFocusCrosshairVisibility", "setClosestCrosshairVisibility", "setHomeCrosshairVisibility"):
        tryc(fn, getattr(gs, fn), False)
    tryc("setLensFlare", gs.setLensFlare, False)
    tryc("setMotionBlur", gs.setMotionBlur, False)
    tryc("setStarBrightness", gs.setStarBrightness, STAR_BRIGHTNESS)
    tryc("setCameraFocusInstant", gs.setCameraFocusInstant, "Sun")
    gs.sleepFrames(10)
    gs.setCameraFree()
    tryc("disableGui", gs.disableGui)
    set_year(NOW); gs.sleepFrames(10)

    look0 = norm(list(gs.equatorialToInternalCartesian(CENTRE[0], CENTRE[1], 1.0)))
    north = norm(list(gs.equatorialToInternalCartesian(0.0, 90.0, 1.0)))
    up0 = rot(perp(north, look0), look0, math.radians(ROLL_DEG))
    sun = list(gs.getObjectPosition("Sun", "km"))
    home = add(sun, mul(look0, 7.5e7))          # half an AU towards Ursa Major: Sun behind the camera
    # centre of the moving group (Merak..Mizar) at 2026, for the 3D swing
    grp = [star_pos(n) for n in ("Merak", "Megrez", "Alioth", "Mizar")]
    grp = [g for g in grp if g]
    gc = mul([sum(c) for c in zip(*grp)], 1 / len(grp))
    info.append("star names used: " + json.dumps(found))

    frames = {}
    for seg, dur in SEGS:
        if ONLY and seg not in ONLY: continue
        n = int(round(dur * FPS))
        gs.configureFrameOutput(W, H, FPS, OUT, seg)
        seg_frames = []
        t0 = time.time()
        for i in range(n + 1):               # +1: the first saved frame is one step behind (drop it later)
            st = state(seg, max(i - 1, 0) / (n - 1) * dur)   # file 0 is dropped; files 1..n cover the whole segment
            set_year(st["year"])
            # camera
            if st["swing"]:
                ang = -math.radians(st["swing"])          # swing this way: Dubhe and Alkaid end up on the left, behind the five
                k = 1.0 + 1.6 * ease(st["swing"] / 80.0)   # back off so Dubhe/Alkaid stay in the narrow vertical frame
                pos = add(gc, mul(rot(sub(home, gc), up0, ang), k))
                w = ease(st["swing"] / 20.0)       # turn the view from the Dipper centre to the group centre
                look = norm(add(mul(look0, 1 - w), mul(norm(sub(gc, pos)), w)))
                up = perp(up0, look)
            else:
                pos, look, up = home, look0, up0
                if st["zoom"]:
                    mz = star_pos("Mizar"); al = star_pos("Alcor")
                    if mz and al:
                        tgt = norm(sub(mul(add(mz, al), 0.5), pos))
                        look = norm(add(mul(look0, 1 - st["zoom"]), mul(tgt, st["zoom"])))
                        up = perp(up0, look)
            tryc("setStarBrightness", gs.setStarBrightness, lerp(STAR_BRIGHTNESS, ZOOM_STAR_BRIGHTNESS, st["zoom"]))
            gs.setFov(st["fov"])
            gs.setCameraPosition(pos); gs.setCameraDirection(look); gs.setCameraUp(up)
            if i == 0:
                gs.sleepFrames(4); gs.setFrameOutput(True)
            gs.sleepFrames(1)
            F = (CROP_H / 2) / math.tan(math.radians(st["fov"] / 2))
            right = norm(cross(look, up))
            sp = {}
            for nm in NAMES:
                p = star_pos(nm)
                if p is None: continue
                v = sub(p, pos); z = dot(v, look)
                if z <= 0: continue
                sp[nm] = [round(CROP_W / 2 + F * dot(v, right) / z, 1), round(CROP_H / 2 - F * dot(v, up) / z, 1),
                          round(math.sqrt(dot(v, v)) / KM_PER_PC * 3.26156, 1)]
            seg_frames.append({"f": i, "year": int(round(st["year"])), "fov": round(st["fov"], 3), "stars": sp})
        gs.setFrameOutput(False)
        frames[seg] = seg_frames
        print(f"  segment {seg}: {n + 1} frames in {time.time() - t0:.0f} s")
    with open(os.path.join(OUT, "camera.json"), "w") as fh:
        json.dump({"fps": FPS, "crop": [CROP_W, CROP_H], "render": [W, H], "segments": frames,
                   "note": "drop each segment's first image file (one step behind); stars: [x, y, light-years from camera]"}, fh)
finally:
    tryc("setSimulationTime back to now", gs.setSimulationTime, 2026, 12, 6, 8, 0, 0, 0)
    tryc("restore star brightness", gs.setStarBrightness, DEFAULT_STAR_BRIGHTNESS)
    tryc("setFov", gs.setFov, 45.0)
    tryc("enableGui", gs.enableGui)
    tryc("setCameraFree", gs.setCameraFree)
    gateway.shutdown()

for line in info: print(line)
print("Files:", len([f for f in os.listdir(OUT) if f.endswith('.jpg')]), "jpgs")
if failed:
    print("Calls that failed (tell Claude):"); [print("  -", f) for f in failed[:30]]
else:
    print("All calls worked.")
