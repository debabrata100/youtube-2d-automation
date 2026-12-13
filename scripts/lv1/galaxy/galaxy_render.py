"""Driver for the galaxy renderer: camera poses -> galaxy (C) -> tone map + bloom -> BGR uint8 frames.
Used by the stills test and by the step flights."""
import os, subprocess, numpy as np, cv2, pathlib, math
HERE = pathlib.Path(__file__).resolve().parent
R0 = 26700.0
SUN = np.array([-R0, 0.0, 50.0])
def gal_dir(l_deg, b_deg):
    l, b = math.radians(l_deg), math.radians(b_deg); return np.array([math.cos(b) * math.cos(l), math.cos(b) * math.sin(l), math.sin(b)])
LAGOON = SUN + 4300 * gal_dir(6.0, -1.2)

def render(poses, W=1920, H=1080, far='/tmp/far.bin', nsc='/tmp/nsc.bin'):
    """poses: list of dict(p, f, u, fov, dust). Yields linear float32 HxWx3 (RGB) per pose."""
    lines = []
    for P in poses:
        p, f, u = P['p'], P['f'], P.get('u', (0, 0, 1))
        lines.append(' '.join(f'{v:.4f}' for v in (*p, *f, *u, P.get('fov', 60), P.get('dust', 1.0))) + f' {W} {H} 0')
    txt = pathlib.Path(f'/tmp/galaxy_frames_{os.getpid()}.txt'); txt.write_text('\n'.join(lines) + '\n')
    proc = subprocess.Popen([str(HERE / 'galaxy'), far, str(txt), nsc], stdout=subprocess.PIPE)
    n = W * H * 3 * 4
    for _ in poses:
        buf = proc.stdout.read(n)
        yield np.frombuffer(buf, np.float32).reshape(H, W, 3)
    proc.wait()

def tonemap(lin, exposure=1.0, bloom=0.35, adapt=0.42, ref=0.04):
    """filmic: 1-exp(-E x) on light + a two-scale bloom computed at quarter size; returns BGR uint8.
    adapt: partial eye adaptation (0 = fixed exposure). Bright skies still look much brighter, but stay readable as stars."""
    med = float(np.median(lin.mean(2)))
    x = lin * exposure / (1 + max(0.0, med - ref) / ref) ** adapt
    small = cv2.resize(x, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA)
    b1 = cv2.GaussianBlur(small, (0, 0), 1.5); b2 = cv2.GaussianBlur(small, (0, 0), 8)
    bl = cv2.resize(b1 * 0.6 + b2 * 0.4, (x.shape[1], x.shape[0]), interpolation=cv2.INTER_LINEAR)
    y = 1 - np.exp(-(x + bloom * bl))
    y = np.clip((y - 0.025) / 0.975, 0, 1) ** (1 / 1.25)   # small black point: a deep black sky between stars
    return (y[..., ::-1] * 255).astype(np.uint8)

def look(p, target, up=(0, 0, 1)):
    f = np.asarray(target, float) - np.asarray(p, float); return dict(p=tuple(p), f=tuple(f / np.linalg.norm(f)), u=tuple(up))
