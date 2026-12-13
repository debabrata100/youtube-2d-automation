"""Camera paths for the long-video galaxy flights + nebula sprites, rendered through galaxy (C).
A shot = keyframes [(t, position, look_target, fov)], interpolated with a smooth Hermite spline (velocity-continuous).
python3 galaxy_flight.py SHOT OUT.mp4 [W H]"""
import sys, math, subprocess, numpy as np, cv2, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import galaxy_render as G
SUN, LAG = G.SUN, G.LAGOON; GC = np.zeros(3)
def on_line(d_from_centre, z=None): return np.array([-d_from_centre, 0.0, 50.0 * d_from_centre / 26700 if z is None else z])

def hermite(keys, t):
    """keys: list of (t, vec). Catmull-Rom tangents on non-uniform times, clamped at the ends (ease in/out)."""
    ts = [k[0] for k in keys]; vs = [np.asarray(k[1], float) for k in keys]
    if t <= ts[0]: return vs[0]
    if t >= ts[-1]: return vs[-1]
    i = max(j for j in range(len(ts) - 1) if ts[j] <= t)
    t0, t1 = ts[i], ts[i + 1]; h = t1 - t0; s = (t - t0) / h
    def tan(j):
        if j == 0 or j == len(ts) - 1: return np.zeros_like(vs[j])
        return (vs[j + 1] - vs[j - 1]) / (ts[j + 1] - ts[j - 1])
    m0, m1 = tan(i) * h, tan(i + 1) * h
    s2, s3 = s * s, s * s * s
    return (2*s3 - 3*s2 + 1) * vs[i] + (s3 - 2*s2 + s) * m0 + (-2*s3 + 3*s2) * vs[i + 1] + (s3 - s2) * m1

SHOTS = {
  # Step 1: leave home, race inward, sweep past the Lagoon Nebula (real ESO photo at its true place), arrive in the arm
  'step1': dict(dur=12.0, pos=[(0, SUN + [0, 0, 0]), (3.5, LAG + [-1700, 180, 40]), (7.5, LAG + [-160, 95, 18]), (9.6, LAG + [40, 70, 8]), (12.0, LAG + [700, 40, 0])],
                look=[(0, GC), (3.5, GC), (6.5, LAG), (8.8, LAG), (12.0, on_line(0))], fov=[(0, 60), (7.5, 64), (12, 60)]),
  # Step 2: from the arm to halfway in; the bulge glow grows and the dust lanes start to break up
  'step2': dict(dur=8.0, pos=[(0, LAG + [700, 40, 0]), (5.0, on_line(16000) + [0, -120, 260]), (8.0, on_line(13500) + [0, 0, 420])],
                look=[(0, on_line(0)), (8.0, on_line(0))], fov=[(0, 60), (8, 60)]),
  # Step 3: plunge from halfway into the bulge: the dust wall, then a sky packed with old orange stars
  'step3': dict(dur=8.0, pos=[(0, on_line(13500) + [0, 0, 420]), (4.5, on_line(6000) + [0, 80, 260]), (8.0, on_line(3000))],
                look=[(0, on_line(0)), (8.0, on_line(0))], fov=[(0, 60), (6, 64), (8, 62)]),
  # Step 4: the last 3,000 ly into the nuclear star cluster, easing to a stop 50 ly from the black hole
  'step4': dict(dur=8.0, pos=[(0, on_line(3000)), (3.0, on_line(1400) + [0, 30, 160]), (5.5, on_line(300) + [0, 20, 90]), (8.0, on_line(50) + [0, 0, 12])],
                look=[(0, on_line(0)), (8.0, on_line(0) + [0, 0, 0])], fov=[(0, 62), (8, 66)]),
  # Home: race back out to the Sun; the blazing sky fades to our dark one (camera looks back at the centre)
  'home': dict(dur=8.0, pos=[(0, on_line(50)), (2.5, on_line(2500)), (6.0, on_line(20000)), (8.0, SUN)],
               look=[(0, on_line(0) + [0, 0.0, 0]), (8.0, on_line(0))], fov=[(0, 66), (8, 60)]),
  # From home: the dust thins away to show how bright the core would be without it (labelled)
  'dustfade': dict(dur=6.0, pos=[(0, SUN), (6, SUN + [60, 0, 0])], look=[(0, GC), (6, GC)], fov=[(0, 60), (6, 50)],
                   dust_keys=[(0, 1.0), (1.0, 1.0), (4.5, 0.0), (6, 0.0)]),
}
SPRITES = [dict(name='lagoon', file='/tmp/lagoon_sprite.npz', pos=LAG, gain=0.9)]

def load_sprites():
    out = []
    for S in SPRITES:
        d = np.load(S['file']); out.append(dict(S, rgb=d['rgb'].astype(np.float32), a=d['alpha'].astype(np.float32), w=float(d['width_ly']), h=float(d['height_ly'])))
    return out

def add_sprites(lin, P, sprites, W, H):
    f = np.asarray(P['f']); u0 = np.asarray(P['u']); r = np.cross(f, u0); r /= np.linalg.norm(r); u = np.cross(r, f)
    foc = (W / 2) / math.tan(math.radians(P['fov']) / 2)
    for S in sprites:
        v = S['pos'] - np.asarray(P['p']); z = v @ f
        if z <= 1: continue
        sx, sy = W / 2 + foc * (v @ r) / z, H / 2 - foc * (v @ u) / z
        pw = foc * S['w'] / z
        if pw < 3: continue
        sc = pw / S['rgb'].shape[1]
        M = np.float32([[sc, 0, sx - sc * S['rgb'].shape[1] / 2], [0, sc, sy - sc * S['rgb'].shape[0] / 2]])
        interp = cv2.INTER_AREA if sc < 1 else cv2.INTER_LINEAR
        em = cv2.warpAffine(S['rgb'] * S['a'][..., None], M, (W, H), flags=interp, borderValue=0)
        al = cv2.warpAffine(S['a'], M, (W, H), flags=interp, borderValue=0)
        k = S['gain'] / np.percentile(S['rgb'], 99.5) * 0.25
        lin = lin * (1 - 0.6 * al[..., None]) + em * k
    return lin

def poses_for(shot, fps=30):
    """Positions: monotone cubic (PCHIP) per axis, so the camera never overshoots a keyframe. Look: the key look
    targets become directions (from the camera's position at that key), interpolated the same way and renormalised."""
    from scipy.interpolate import PchipInterpolator
    S = SHOTS[shot]; n = int(round(S['dur'] * fps))
    tp = [k[0] for k in S['pos']]; P = PchipInterpolator(tp, np.array([k[1] for k in S['pos']], float), axis=0)
    tl = [k[0] for k in S['look']]
    dirs = []
    for t, tg in S['look']:
        d = np.asarray(tg, float) - P(min(max(t, tp[0]), tp[-1])); dirs.append(d / np.linalg.norm(d))
    Dl = PchipInterpolator(tl, np.array(dirs), axis=0)
    Fv = PchipInterpolator([k[0] for k in S['fov']], [k[1] for k in S['fov']])
    out = []
    for i in range(n):
        t = i / fps; p = P(t); f = Dl(min(max(t, tl[0]), tl[-1])); f /= np.linalg.norm(f)
        dust = float(np.interp(t, *zip(*S['dust_keys']))) if 'dust_keys' in S else S.get('dust', 1.0)
        out.append(dict(p=tuple(p), f=tuple(f), u=(0, 0, 1), fov=float(Fv(t)), dust=dust))
    return out

def main():
    shot, outp = sys.argv[1], sys.argv[2]; W, H = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (1920, 1080)
    poses = poses_for(shot); sprites = load_sprites()
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', '30', '-i', '-',
                           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', outp], stdin=subprocess.PIPE)
    for k, (P, lin) in enumerate(zip(poses, G.render(poses, W, H))):
        lin = add_sprites(lin.copy(), P, sprites, W, H)
        ff.stdin.write(G.tonemap(lin, 6.0).tobytes())
        if k % 30 == 0: print('frame', k, '/', len(poses), flush=True)
    ff.stdin.close(); ff.wait(); print('wrote', outp)
if __name__ == '__main__': main()
