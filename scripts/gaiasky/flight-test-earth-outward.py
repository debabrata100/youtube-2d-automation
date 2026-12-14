#!/usr/bin/env python3
"""Gaia Sky test flight (prototype D), v5: pull back from Earth until the Sun
is one star among many. 1080x1920 frames, 30 fps, ~14 s.

v3 vs v2:
- interface, crosshairs and lens flare off; brighter stars
- camera aim slides from Earth to the Sun, so the middle is never empty
- orbit lines appear once we're past the Moon (structure for the journey)
- pacing by keyframes (time -> distance), smooth through every keyframe
- no hold at the start: movement from frame 0

v4 vs v3: frames are rendered at the window's landscape shape (3072x1920 for a
full-screen MacBook Air) and cropped to 1080x1920 afterwards, because glows were
stretched when Gaia Sky rendered straight to a portrait frame. Thicker orbit lines.

v5 vs v4: needs a star catalogue enabled (Gaia DR4 1M). Star brightness is set
to fixed values and restored afterwards (v3/v4 multiplied it and it stuck).
Orbit lines switched on through every route the API offers.

Usage (Gaia Sky open and FULL SCREEN, recommended datasets downloaded):
    ~/gaiasky-venv/bin/python flight-test-earth-outward.py /path/to/output-folder
"""
import math
import os
import sys
import time

from py4j.clientserver import ClientServer, JavaParameters

OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.environ.get('GAIA_FRAMES', '/Volumes/Gahanarka-SSD/gaia-frames'), "gaiasky-frames"))
os.makedirs(OUT, exist_ok=True)
FPS = 30
W, H = 3072, 1920  # landscape like the screen; cropped to 1080x1920 later

# (seconds, log10 distance in km). Time is spent where there is something to see.
KEYS = [
    (0.0, 4.35),   # 22,000 km: Earth fills the frame
    (2.5, 5.0),    # 100,000 km: Earth shrinking
    (4.5, 6.0),    # 1M km: Earth and the Moon's orbit
    (7.0, 8.6),    # 400M km: the inner planets around the Sun
    (9.5, 10.0),   # 10 billion km: the whole planetary system
    (12.0, 12.9),  # 0.8 light years: the Sun becomes a star
    (14.0, 13.35), # 2.3 light years: one star among many
]
ORBITS_ON_ABOVE = 6.0   # log10 km: show orbit lines beyond 1M km
AIM_FROM, AIM_TO = 6.0, 8.6
STAR_BRIGHTNESS = 48.0      # Gaia Sky default is ~36
DEFAULT_STAR_BRIGHTNESS = 36.18421  # log10 km: aim slides from Earth to the Sun

gateway = ClientServer(java_parameters=JavaParameters(auto_convert=True))
gs = gateway.entry_point
failed = []
info = []


def tryc(label, fn, *args):
    try:
        return fn(*args)
    except Exception as e:  # noqa: BLE001
        failed.append(f"{label}: {str(e).splitlines()[0][:120]}")
        return None


def norm(v):
    m = math.sqrt(sum(c * c for c in v))
    return [c / m for c in v]


def sub(a, b):
    return [x - y for x, y in zip(a, b)]


def add(a, b):
    return [x + y for x, y in zip(a, b)]


def mul(v, s):
    return [c * s for c in v]


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def monotone_curve(keys):
    """Fritsch-Carlson monotone cubic through (t, y) keys: smooth, no overshoot."""
    xs = [k[0] for k in keys]
    ys = [k[1] for k in keys]
    n = len(keys)
    d = [(ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]) for i in range(n - 1)]
    m = [d[0]] + [(d[i - 1] + d[i]) / 2 for i in range(1, n - 1)] + [d[-1]]
    m[0] = 0.0  # ease out of the first frame gently but already moving
    m[0] = d[0] * 0.6
    for i in range(n - 1):
        if d[i] == 0:
            m[i] = m[i + 1] = 0
        else:
            a, b = m[i] / d[i], m[i + 1] / d[i]
            s = a * a + b * b
            if s > 9:
                t = 3 / math.sqrt(s)
                m[i], m[i + 1] = t * a * d[i], t * b * d[i]

    def f(x):
        if x <= xs[0]:
            return ys[0]
        if x >= xs[-1]:
            return ys[-1]
        i = max(j for j in range(n - 1) if xs[j] <= x)
        h = xs[i + 1] - xs[i]
        t = (x - xs[i]) / h
        h00 = 2 * t**3 - 3 * t**2 + 1
        h10 = t**3 - 2 * t**2 + t
        h01 = -2 * t**3 + 3 * t**2
        h11 = t**3 - t**2
        return h00 * ys[i] + h10 * h * m[i] + h01 * ys[i + 1] + h11 * h * m[i + 1]

    return f


curve = monotone_curve(KEYS)
gui_disabled = False

try:
    tryc("stopSimulationTime", gs.stopSimulationTime)
    tryc("setSimulationTime", gs.setSimulationTime, 2026, 12, 21, 12, 0, 0, 0)
    for key in ("element.labels", "element.orbits", "element.locations",
                "element.equatorial", "element.ecliptic", "element.galactic",
                "element.constellations", "element.boundaries", "element.ruler",
                "element.titles", "element.others"):
        tryc(f"setVisibility {key}", gs.setVisibility, key, False)
    tryc("setFov", gs.setFov, 55.0)
    for fn in ("setCrosshairVisibility", "setFocusCrosshairVisibility",
               "setClosestCrosshairVisibility", "setHomeCrosshairVisibility"):
        tryc(fn, getattr(gs, fn), False)
    tryc("setLensFlare", gs.setLensFlare, False)
    tryc("setMotionBlur", gs.setMotionBlur, False)
    tryc("setLineWidthFactor", gs.setLineWidthFactor, 2.5)
    tryc("setOrbitSolidAngleThreshold", gs.setOrbitSolidAngleThreshold, 0.0)

    sb = tryc("getStarBrightness", gs.getStarBrightness)
    info.append(f"star brightness was {sb}")
    tryc("setStarBrightness", gs.setStarBrightness, STAR_BRIGHTNESS)
    tryc("setStarBaseOpacity", gs.setStarBaseOpacity, 0.35)

    gs.goToObject("Earth")
    gs.sleep(1.0)
    earth = list(gs.getObjectPosition("Earth", "km"))
    sun = list(gs.getObjectPosition("Sun", "km"))
    to_sun = norm(sub(sun, earth))
    north = tryc("eclipticToInternalCartesian", gs.eclipticToInternalCartesian, 0.0, 90.0, 1.0)
    north = norm(list(north)) if north else [0.0, 1.0, 0.0]

    # Camera rises above the planets' plane on Earth's sunlit side.
    out_dir = norm(add(mul(to_sun, 0.55), mul(north, 0.85)))
    look = mul(out_dir, -1.0)
    side = norm(cross(look, north))
    up = norm(cross(side, look))

    def place(log_d):
        k = smooth((log_d - AIM_FROM) / (AIM_TO - AIM_FROM))
        target = add(earth, mul(sub(sun, earth), k))
        gs.setCameraPosition(add(target, mul(out_dir, 10 ** log_d)))
        gs.setCameraDirection(look)
        gs.setCameraUp(up)

    gs.setCameraFree()
    place(KEYS[0][1])
    tryc("disableGui", gs.disableGui)
    gui_disabled = True
    gs.sleep(0.5)

    gs.configureFrameOutput(W, H, FPS, OUT, "flight")
    gs.setFrameOutput(True)

    n_total = int(round(KEYS[-1][0] * FPS)) + 15  # + half-second hold at the end
    orbits_on = False
    t0 = time.time()
    for i in range(n_total):
        log_d = curve(i / FPS)
        if not orbits_on and log_d > ORBITS_ON_ABOVE:
            tryc("orbits on", gs.setVisibility, "element.orbits", True)
            tryc("orbits on (type)", gs.setComponentTypeVisibility, "element.orbits", True)
            orbits_on = True
        place(log_d)
        gs.sleepFrames(1)
        if i % 60 == 0:
            print(f"  frame {i}/{n_total}  distance {10 ** log_d:,.0f} km")
    gs.setFrameOutput(False)
    info.append(f"render loop took {time.time() - t0:.0f} s for {n_total} frames")
finally:
    if gui_disabled:
        tryc("enableGui", gs.enableGui)
    tryc("orbits off", gs.setVisibility, "element.orbits", False)
    tryc("restore star brightness", gs.setStarBrightness, DEFAULT_STAR_BRIGHTNESS)
    tryc("restore line width", gs.setLineWidthFactor, 1.0)
    tryc("setCameraFree", gs.setCameraFree)
    gateway.shutdown()

n_files = len([f for f in os.listdir(OUT) if f.startswith("flight")])
print(f"Frames in {OUT}: {n_files}")
for line in info:
    print(line)
if failed:
    print("Calls that failed (tell Claude):")
    for f in failed:
        print("  -", f)
else:
    print("All calls worked.")
