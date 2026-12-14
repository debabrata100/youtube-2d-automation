#!/usr/bin/env python3
"""Gaia Sky flight for the Short "This Is How Small We Are" (zoom out from Earth to the Milky Way).

Timed to the script's beat slots (stories/small-world-script.md):
  B1 0.0  Earth fills the frame, India in sunlight, north up        "This is everyone you've ever known."
  B2 2.5  Earth shrinks; the camera rolls so the Moon will sit above "Every city. Every ocean..."
  B3 5.6  Earth at the bottom, the Moon at the top, 30 Earths apart   "That's the Moon. Thirty Earths away."
  B4 9.6  rise above the planets: Earth a dot, the Sun in frame       "Keep going, and our whole world becomes a dot."
  B5 13.6 the Sun shrinks to a star                                   "Then the Sun becomes just another star."
  B6 17.6 rise up out of the galaxy's disk, the star field falling away              "Gaia just mapped nearly two billion of them."
  B7 21.8 the whole Milky Way, tilted, filling the frame              "All in one galaxy, with hundreds of billions more."
  B8 26.6 hold on the galaxy ("You are here" marker drawn later)      "And somewhere in there... is everyone you've ever known."

Writes frames (flight_*.jpg) and camera.json: per frame the camera, the distance from Earth and the on-screen
positions of Earth, the Moon and the Sun in the final 1080x1920 crop, for the engine's tracked markers.

Usage (Gaia Sky open, FULL SCREEN, star catalogue Gaia DR4 1M enabled):
    ~/gaiasky-venv/bin/python flight-small-world.py OUTPUT_FOLDER [--preview]
--preview renders at half size (1536x960) to check framing quickly.
"""
import json
import math
import os
import sys
import time

from py4j.clientserver import ClientServer, JavaParameters

OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else os.path.join(os.environ.get('GAIA_FRAMES', '/Volumes/Gahanarka-SSD/gaia-frames'), "gaiasky-small-world"))
PREVIEW = "--preview" in sys.argv
os.makedirs(OUT, exist_ok=True)
FPS = 30
W, H = (1536, 960) if PREVIEW else (3072, 1920)  # screen-shaped; cropped to the centre 9:16 later
CROP_W, CROP_H = 1080, 1920                       # final frame (crop of the full-size render)
FOV = 55.0                                        # vertical field of view, degrees
TOTAL_S = 22.8   # from 22.0 s the Short crossfades to NASA/JPL-Caltech's Milky Way illustration (Gaia Sky's galaxy model is too foggy)
STAR_BRIGHTNESS = 48.0
DEFAULT_STAR_BRIGHTNESS = 36.18421

KM_PER_LY = 9.4607e12
LOG_KEYS = [  # (seconds, log10 distance from the target in km)
    (0.0, math.log10(21_000)),
    (2.5, math.log10(40_000)),
    (5.6, math.log10(150_000)),
    (7.0, math.log10(600_000)),
    (9.6, math.log10(820_000)),
    (13.6, math.log10(4.5e8)),
    (17.6, math.log10(0.4 * KM_PER_LY)),
    (21.8, math.log10(3_000 * KM_PER_LY)),
    (26.6, math.log10(115_000 * KM_PER_LY)),
    (31.2, math.log10(123_000 * KM_PER_LY)),
]

gateway = ClientServer(java_parameters=JavaParameters(auto_convert=True))
gs = gateway.entry_point
failed, info = [], []


def tryc(label, fn, *args):
    try:
        return fn(*args)
    except Exception as e:  # noqa: BLE001
        failed.append(f"{label}: {str(e).splitlines()[0][:140]}")
        return None


# ---------------------------------------------------------------- vector helpers
def add(a, b): return [x + y for x, y in zip(a, b)]
def sub(a, b): return [x - y for x, y in zip(a, b)]
def mul(v, s): return [c * s for c in v]
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def norm(v):
    m = math.sqrt(dot(v, v))
    return [c / m for c in v]
def cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
def lerp(a, b, t): return [x + (y - x) * t for x, y in zip(a, b)]
def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)
def perp(v, axis):
    """v with its component along `axis` removed, normalised."""
    return norm(sub(v, mul(axis, dot(v, axis))))


def slerp(a, b, t):
    a, b = norm(a), norm(b)
    d = max(-1.0, min(1.0, dot(a, b)))
    if d > 0.9999: return norm(lerp(a, b, t))
    th = math.acos(d)
    return norm(add(mul(a, math.sin((1 - t) * th) / math.sin(th)), mul(b, math.sin(t * th) / math.sin(th))))


def monotone(keys):
    xs, ys = [k[0] for k in keys], [k[1] for k in keys]
    n = len(keys)
    d = [(ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]) for i in range(n - 1)]
    m = [d[0] * 0.7] + [(d[i - 1] + d[i]) / 2 for i in range(1, n - 1)] + [d[-1]]
    for i in range(n - 1):
        a, b = m[i] / d[i], m[i + 1] / d[i]
        s = a * a + b * b
        if s > 9:
            t = 3 / math.sqrt(s)
            m[i], m[i + 1] = t * a * d[i], t * b * d[i]

    def f(x):
        if x <= xs[0]: return ys[0]
        if x >= xs[-1]: return ys[-1]
        i = max(j for j in range(n - 1) if xs[j] <= x)
        h = xs[i + 1] - xs[i]; t = (x - xs[i]) / h
        return ((2 * t**3 - 3 * t**2 + 1) * ys[i] + (t**3 - 2 * t**2 + t) * h * m[i]
                + (-2 * t**3 + 3 * t**2) * ys[i + 1] + (t**3 - t**2) * h * m[i + 1])
    return f


def eq_dir(ra, dec):
    v = tryc(f"equatorialToInternalCartesian {ra},{dec}", gs.equatorialToInternalCartesian, float(ra), float(dec), 1.0)
    return norm(list(v))


def seg(t, t0, t1): return smooth((t - t0) / (t1 - t0))


distance_log = monotone(LOG_KEYS)

try:
    # ------------------------------------------------------------ clean scene
    tryc("stopSimulationTime", gs.stopSimulationTime)
    for key in ("element.labels", "element.orbits", "element.locations", "element.equatorial", "element.ecliptic",
                "element.galactic", "element.constellations", "element.boundaries", "element.ruler", "element.titles",
                "element.others", "element.galaxies", "element.nebulae", "element.clusters", "element.meshes"):   # galaxies: the Magellanic Clouds render as blurry blobs
        tryc(f"setVisibility {key}", gs.setVisibility, key, False)
    tryc("setFov", gs.setFov, FOV)
    for fn in ("setCrosshairVisibility", "setFocusCrosshairVisibility", "setClosestCrosshairVisibility", "setHomeCrosshairVisibility"):
        tryc(fn, getattr(gs, fn), False)
    tryc("setLensFlare", gs.setLensFlare, False)
    tryc("setMotionBlur", gs.setMotionBlur, False)
    info.append(f"star brightness was {tryc('getStarBrightness', gs.getStarBrightness)}")
    tryc("setStarBrightness", gs.setStarBrightness, STAR_BRIGHTNESS)

    gs.goToObject("Earth")
    gs.sleep(1.0)

    # ------------------------------------------------------------ pick the date: Moon near a quarter (side-on to the Sun),
    # so from the sunlit side both Earth and the Moon are lit and the Moon sits beside Earth, not behind it.
    best = None
    for day in range(1, 32):
        gs.setSimulationTime(2026, 12, day, 6, 30, 0, 0)  # 06:30 UTC = noon in India
        gs.sleepFrames(2)
        e = list(gs.getObjectPosition("Earth", "km")); mo = list(gs.getObjectPosition("Moon", "km")); su = list(gs.getObjectPosition("Sun", "km"))
        score = abs(dot(norm(sub(mo, e)), norm(sub(su, e))))
        if best is None or score < best[0]: best = (score, day)
    gs.setSimulationTime(2026, 12, best[1], 6, 30, 0, 0)
    gs.sleepFrames(3)
    info.append(f"date: 2026-12-{best[1]:02d} 06:30 UTC (Moon-Sun alignment {best[0]:.3f}, 0 = quarter)")

    earth = list(gs.getObjectPosition("Earth", "km"))
    moon = list(gs.getObjectPosition("Moon", "km"))
    sun = list(gs.getObjectPosition("Sun", "km"))
    m_dir = norm(sub(moon, earth))
    s_dir = norm(sub(sun, earth))
    ecl_n = tryc("eclipticToInternalCartesian", gs.eclipticToInternalCartesian, 0.0, 90.0, 1.0)
    ecl_n = norm(list(ecl_n)) if ecl_n else [0.0, 1.0, 0.0]
    cel_n = eq_dir(0.0, 90.0)

    # Galactic frame (standard J2000 values): centre and north pole directions; centre ~26,700 ly away.
    gc_dir = eq_dir(266.40500, -28.93617)
    ngp = perp(eq_dir(192.85948, 27.12825), gc_dir)
    y_gal = norm(cross(ngp, gc_dir))
    gc = add(sun, mul(gc_dir, 26_700 * KM_PER_LY))
    mw = tryc("getObjectPosition Milky Way", gs.getObjectPosition, "Milky Way", "km")
    if mw:
        info.append(f"Milky Way object is {math.dist(list(mw), sun) / KM_PER_LY:,.0f} ly from the Sun")

    # ------------------------------------------------------------ keyframe orientations
    # Sunlit side, square-on to the Earth-Moon line, tilted north so India/Asia (not the Indian Ocean) is in the centre
    # in December, when the Sun is over the southern hemisphere.
    out0 = perp(norm(add(s_dir, mul(cel_n, 0.55))), m_dir)
    look0 = mul(out0, -1)
    up0 = perp(cel_n, look0)                        # north up at the start
    upM = perp(m_dir, look0)                        # the Moon above Earth by B3
    mid_em = add(earth, mul(sub(moon, earth), 0.42))   # pair sits a little high: clear of YouTube's bottom bar
    # B4: high above the planets' plane on the sunlit side: Earth (top) and the Sun (bottom) both in frame.
    out3 = norm(add(mul(s_dir, 0.35), mul(ecl_n, 0.94)))
    look3 = mul(out3, -1)
    up3 = perp(sub(earth, sun), look3)
    t3 = add(earth, mul(sub(sun, earth), 0.45))
    # B6: rise straight up out of the galaxy's disk (never through its dust), looking down at the Sun.
    lookUp = mul(ngp, -1)
    upUp = perp(gc_dir, lookUp)
    # B7: the galaxy tilted 55 degrees (35 from face-on), its long axis vertical; seen from the Sun's side.
    outG = norm(add(mul(gc_dir, -math.cos(math.radians(55))), mul(ngp, math.sin(math.radians(55)))))
    lookG = mul(outG, -1)
    upG = perp(y_gal, lookG)

    def camera_at(t):
        """Camera (position, look, up, target, distance) at time t (seconds)."""
        ld = distance_log(t); dist = 10 ** ld
        # look direction
        if t < 9.6: look = look0
        elif t < 13.6: look = slerp(look0, look3, seg(t, 9.6, 13.6))
        elif t < 17.6: look = look3
        elif t < 21.8: look = slerp(look3, lookUp, seg(t, 17.6, 21.8))
        else: look = slerp(lookUp, lookG, seg(t, 21.8, 26.6))
        # up (the roll)
        if t < 9.6: up_raw = slerp(up0, upM, seg(t, 0.8, 5.0))   # the roll ends before the aim shifts
        elif t < 13.6: up_raw = slerp(upM, up3, seg(t, 9.6, 13.6))
        elif t < 17.6: up_raw = up3
        elif t < 21.8: up_raw = slerp(up3, upUp, seg(t, 17.6, 21.8))
        else: up_raw = slerp(upUp, upG, seg(t, 21.8, 26.6))
        up = perp(up_raw, look)
        # target
        if t < 5.6: target = earth
        elif t < 9.6:
            # Aim shifts in step with distance, so Earth stays inside the narrow 9:16 frame.
            target = lerp(earth, mid_em, smooth((dist - 150_000) / (600_000 - 150_000)))
        elif t < 13.6:
            # Move the aim in proportion to distance (linear), so Earth never swings out of frame early.
            target = lerp(mid_em, t3, smooth((dist - 820_000) / (4.5e8 - 820_000)))
        elif t < 17.6: target = lerp(t3, sun, seg(t, 13.6, 17.6))
        else:
            ly = dist / KM_PER_LY
            w = smooth((math.log10(max(ly, 1e-9)) - math.log10(3_000)) / (math.log10(115_000) - math.log10(3_000)))
            target = lerp(sun, gc, w)
        pos = add(target, mul(look, -dist))
        return pos, look, up, dist

    F = (CROP_H / 2) / math.tan(math.radians(FOV / 2))   # focal length in final-frame pixels

    def project(p, pos, look, up):
        right = norm(cross(look, up))
        v = sub(p, pos); z = dot(v, look)
        if z <= 0: return None
        return [round(CROP_W / 2 + F * dot(v, right) / z, 2), round(CROP_H / 2 - F * dot(v, up) / z, 2)]

    gs.setCameraFree()
    tryc("disableGui", gs.disableGui)
    p0, l0, u0, _ = camera_at(0.0)
    gs.setCameraPosition(p0); gs.setCameraDirection(l0); gs.setCameraUp(u0)
    gs.sleep(1.0)

    gs.configureFrameOutput(W, H, FPS, OUT, "flight")
    gs.setFrameOutput(True)
    n_total = int(round(TOTAL_S * FPS))
    frames = []
    t_start = time.time()
    for i in range(n_total):
        t = i / FPS
        pos, look, up, dist = camera_at(t)
        gs.setCameraPosition(pos); gs.setCameraDirection(look); gs.setCameraUp(up)
        gs.sleepFrames(1)
        frames.append({"f": i, "distEarthKm": round(math.dist(pos, earth), 1),
                       "earth": project(earth, pos, look, up), "moon": project(moon, pos, look, up), "sun": project(sun, pos, look, up)})
        if i % 90 == 0:
            print(f"  frame {i}/{n_total}  {math.dist(pos, earth):,.0f} km from Earth")
    gs.setFrameOutput(False)
    info.append(f"render loop took {time.time() - t_start:.0f} s for {n_total} frames")
    with open(os.path.join(OUT, "camera.json"), "w") as fh:
        json.dump({"fps": FPS, "fovDeg": FOV, "crop": [CROP_W, CROP_H], "render": [W, H], "date": f"2026-12-{best[1]:02d}T06:30Z",
                   "earthRadiusKm": 6371, "moonRadiusKm": 1737.4, "frames": frames}, fh)
finally:
    tryc("enableGui", gs.enableGui)
    tryc("restore star brightness", gs.setStarBrightness, DEFAULT_STAR_BRIGHTNESS)
    tryc("setCameraFree", gs.setCameraFree)
    gateway.shutdown()

n_files = len([f for f in os.listdir(OUT) if f.startswith("flight")])
print(f"Frames in {OUT}: {n_files}")
for line in info: print(line)
if failed:
    print("Calls that failed (tell Claude):")
    for f in failed: print("  -", f)
else:
    print("All calls worked.")
