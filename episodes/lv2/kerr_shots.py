"""Video 34 v3.4, trip 5: camera path for the spinning black hole, as kerr.c job lines.
Times are absolute seconds in the video (narration is fixed). Frames replaced:
  A 8534-10102 (4:44.47-5:36.73), B 10271-10334 (5:42.37-5:44.47), C 10413-10597 (5:47.10-5:53.23)
python3 kshots.py SKY OUTDIR W H [--every N] [--frames a,b,c] > jobs.txt"""
import sys, math

A_SPIN = 0.999
SEGS = [(8534, 10102), (10271, 10334), (10413, 10597)]


def ease(x):
    x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)


def lerp(a, b, u): return a + (b - a) * u


def seg(t, t0, t1): return ease((t - t0) / (t1 - t0))


def zamo_beta(r, a=A_SPIN):
    D = r * r - 2 * r + a * a; Bg = (r * r + a * a) ** 2 - a * a * D
    Om = 1 / (r ** 1.5 + a); om = 2 * a * r / Bg; vp = math.sqrt(Bg) / r; al = r * math.sqrt(D / Bg)
    return (Om - om) * vp / al


R_ORBIT = 1.25          # "the tightest orbit" (ISCO = 1.18 for a = 0.999)
POV_R, POV_TH = 4.5, 83.0


def tsim(t):
    """Simulated time (units of M) driving the gas and the capsule. Slower during the sleeping POV."""
    rate_fast, rate_pov = 5.0, 1.6
    t_pov0, t_pov1 = 328.67, 344.6
    if t <= t_pov0: return (t - 284.0) * rate_fast
    base = (t_pov0 - 284.0) * rate_fast
    if t <= t_pov1: return base + (t - t_pov0) * rate_pov
    return base + (t_pov1 - t_pov0) * rate_pov + (t - t_pov1) * rate_fast


def cam(t):
    """-> dict of camera and scene parameters for absolute time t."""
    p = dict(fov=40.0, r=30.0, th=84.0, ph=0.0, yaw=0.0, pitch=0.0, roll=0.0, beta=0.0,
             spot=0.0, ring=0.0, disk=1.0, sky=3.0, rot=0.0, tilt=60.0, expo=1.0, bloom=0.08)
    if t < 298.4:                                   # A1-A2: the approach, galaxy core lensed behind it
        u = seg(t, 284.2, 298.4)
        p['r'] = math.exp(lerp(math.log(170), math.log(30), u)); p['sky'] = lerp(2.2, 3.0, u)
        p['th'] = lerp(78.5, 84.0, u); p['ph'] = lerp(0, 6, u); p['roll'] = lerp(-4, 0, u)
        p['fov'] = lerp(36, 40, u)
    elif t < 303.3:                                 # A3: orbit sweep, the flattened (spinning) shadow
        u = seg(t, 298.4, 303.3)
        p['r'] = lerp(30, 24, u); p['ph'] = lerp(6, 40, u); p['th'] = 84.0
    elif t < 307.4:                                 # A4: push in, "your orbit" ring
        u = seg(t, 303.3, 307.4)
        p['r'] = lerp(24, 15, u); p['ph'] = lerp(40, 52, u); p['th'] = lerp(84, 85, u)
    elif t < 320.0:                                 # A5-A6: Kip Thorne, "1 hour = 7 years"
        u = seg(t, 307.4, 320.0)
        p['r'] = lerp(15, 12.5, u); p['ph'] = lerp(52, 78, u); p['th'] = lerp(85, 86.5, u); p['roll'] = lerp(0, 3, u)
    elif t < 328.67:                                # A7: pull back, "the limit physics allows"
        u = seg(t, 320.0, 328.67)
        p['r'] = lerp(12.5, 38, u); p['ph'] = lerp(78, 88, u); p['th'] = lerp(86.5, 80, u); p['roll'] = lerp(3, 0, u)
    elif t < 344.6:                                 # A8 + B: inside the capsule, orbiting (aberration + blueshift)
        p['r'] = POV_R; p['th'] = POV_TH; p['beta'] = zamo_beta(POV_R)
        p['ph'] = math.degrees(tsim(t) / (POV_R ** 1.5 + A_SPIN))
        p['yaw'] = 62 + 4 * math.sin((t - 328.67) * 0.25); p['pitch'] = 5.0; p['fov'] = 78; p['sky'] = 2.0
        p['expo'] = 0.75
    else:                                           # C: farewell, the hole recedes
        u = seg(t, 347.1, 353.3)
        p['r'] = lerp(40, 95, u); p['ph'] = lerp(100, 112, u); p['th'] = lerp(80, 76, u); p['fov'] = 40
    # the capsule ("you") on the tightest orbit, and the orbit ring while it is talked about
    p['spot'] = 1.0 if 303.6 <= t < 328.67 else 0.0
    p['ring'] = 0.45 * (seg(t, 303.6, 304.4) - seg(t, 308.5, 309.5)) + 0.7 * (seg(t, 316.0, 316.6) - seg(t, 319.6, 320.4))
    return p


def job_line(f, W, H, sky, outdir):
    t = f / 30.0; p = cam(t)
    out = f'{outdir}/f_{f:05d}.ppm'
    return (f"{W} {H} {p['fov']:.4f} {p['r']:.5f} {p['th']:.4f} {p['ph']:.4f} {p['yaw']:.4f} {p['pitch']:.4f} {p['roll']:.4f} "
            f"{p['beta']:.5f} {A_SPIN} {sky} {out} {tsim(t):.4f} {R_ORBIT} 0 {p['spot']:.3f} {R_ORBIT} {max(0, p['ring']):.3f} "
            f"{p['disk']:.3f} {p['sky']:.3f} 1 6500 22 3 {p['rot']:.3f} {p['tilt']:.3f} {p['expo']:.3f} {p['bloom']:.3f} {f}")


if __name__ == '__main__':
    sky, outdir, W, H = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    every = 1; frames = None
    if '--every' in sys.argv: every = int(sys.argv[sys.argv.index('--every') + 1])
    if '--frames' in sys.argv: frames = [int(x) for x in sys.argv[sys.argv.index('--frames') + 1].split(',')]
    if frames is None:
        frames = [f for a, b in SEGS for f in range(a, b + 1)][::every]
    for f in frames: print(job_line(f, W, H, sky, outdir))
