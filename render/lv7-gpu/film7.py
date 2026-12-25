"""LV7 film renderer: the simulation steps forward frame by frame, the GPU draws each frame.
  python3 film7.py ckpt             # checkpoints (positions + velocities) at each shot's start, in parallel
  python3 film7.py render A B       # frames A..B-1 (whole shots are best: exposure is fixed per shot)
  python3 film7.py plan             # print the shot list
Env: TAG (sim name), SCALE (stars / 74,000), W (width), OUT (frames dir), NPROC (checkpoint workers)."""
import os, sys, math, time, json, ctypes, subprocess
import numpy as np, cv2

JOB = os.path.dirname(os.path.abspath(__file__))
TAG = os.environ.get('TAG', 'f1'); SIMD = os.path.join(JOB, 'sim')
os.environ['FILM'] = '1'; os.environ['FILM_IC'] = f'{SIMD}/ic_{TAG}.npz'
FPS = int(os.environ.get('FPS', 30)); W = int(os.environ.get('W', 3840)); H = W * 9 // 16
G_, TU = 43009.0, 0.9778
M1, M2 = 100., 150.; MT = M1 + M2

# ------------------------------------------------------------------ shot list
def ease(u): u = min(max(u, 0.0), 1.0); return u * u * (3 - 2 * u)
def lerp(a, b, u): return a + (b - a) * u

SHOTS = [
    dict(name='cold', dur=3.0, kind='sky', t=(4.03, 4.06)),
    # v4: "YOU ARE HERE" while our galaxy is still whole (sharp photo), just before Andromeda hits ...
    dict(name='sun', dur=3.0, kind='push', t=(3.86, 3.90)),
    # ... then pull back out as the two galaxies pass through each other
    dict(name='crash', dur=4.0, kind='out', t=(3.90, 4.08)),
]
# ---- the rest of the film (LV7-M2). Captions: (text, start s, end s[, style]); times are shot-local seconds.
# cam 'orbit': around 'com' / 'mw' / 'and' at elevation, azimuth (deg) and distance (kpc), each a (start, end) pair.
# cam 'both': keeps both galaxies in frame, side-on to their line, distance follows their separation.
# cam 'sky': looking out from our Sun; look 'and' / 'com'.  'card': black with centred text.
_O = dict(el=(24, 24), az=(140, 142), D=(80, 80))          # where the crash shot ends
# LV7-M3 (25 Dec): re-cut for phones: ~9:40 -> ~7:50; repeated skies merged, small-galaxy shots shortened or brought closer,
# per-shot exposure ('xs'), a time map for the replay ('tmap'), the answer rebuilt, the Sun at +6.8 Gyr drawn to scale.
SHOTS += [
    dict(name='choices', dur=5.0, kind='orbit', t=(4.08, 4.09), cam=dict(el=(65, 62), az=(200, 205), D=(55, 52), tgt=('sunmid', 'sunmid'), frame='mw', lift=3), over=['ring', 'paths'],
         caps=[('WHERE DOES IT GO?', .3, 5.0, 'big')]),
    dict(name='today', dur=1.0, kind='card', t=(0.0, 0.0), caps=[('TODAY', .1, 1.0, 'big')]),
    dict(name='tonight', dur=6.0, kind='sky', t=(0.0, 0.0005), look='and', fov=(100, 96), title='TONIGHT', over=['mark_and'],
         caps=[('ANDROMEDA', 1.0, 6.0)]),
    dict(name='moons', dur=8.0, kind='sky', t=(0.0005, 0.001), look='and', fov=(96, 22), expo='tonight', title='TONIGHT', over=['moon'],
         caps=[('ALREADY 6 FULL MOONS WIDE', 2.5, 8.0), ('TOO FAINT TO SEE', 4.5, 8.0, 'gold')]),
    dict(name='scale', dur=10.0, kind='orbit', t=(0.001, 0.002), cam=dict(el=(35, 25), az=(200, 270), D=(70, 1100), tgt=('mw', 'com')),
         over=['distance'], caps=[('2.5 MILLION LIGHT-YEARS', 7.5, 10.0)]),
    dict(name='falling', dur=4.0, kind='orbit', t=(0.002, 0.003), cam=dict(el=(25, 25), az=(270, 272), D=(1100, 1050), tgt=('com', 'com')),
         over=['arrow'], caps=[('FALLING TOWARD US', .3, 4.0), ('110 KM/S', 1.0, 4.0, 'gold')]),
    dict(name='clock', dur=3.0, kind='orbit', t=(0.003, 0.05), cam=dict(el=(25, 25), az=(272, 273), D=(1050, 1030), tgt=('com', 'com')),
         clock=True, caps=[('OUR SIMULATION', .2, 3.0), ('TIME SPED UP', .7, 3.0, 'gold')]),
    dict(name='approach', dur=10.0, kind='shoulder', t=(0.05, 1.0), cam=dict(back=(42, 36), up=(38, 32), side=(10, 8)), clock=True,
         title='1 · THE APPROACH', caps=[('THEY FALL TOGETHER', 3.0, 9.5)]),
    dict(name='dry', dur=14.0, kind='sky', t=(1.0, 1.03), look='and', fov=(100, 95), clock=True, title='YOUR SKY', over=['dry'],
         caps=[('NO ONE WILL BE HERE TO SEE IT', .8, 4.6), ('THE SUN GROWS TOO HOT', 4.9, 9.0), ('SO WE SIMULATED IT', 9.3, 14.0, 'gold')]),
    dict(name='halos', dur=14.0, kind='both', t=(1.03, 2.0), cam=dict(el=(30, 26), az=(10, 25), zoom=1.05, pad=640), clock=True, over=['halos'], names=True,
         caps=[('THE PART YOU CAN\'T SEE', 2.0, 13.5), ('MEETS FIRST', 3.5, 13.5, 'gold'), ('DARK MATTER · DRAWN', 2.0, 14.0, 'tag')]),
    dict(name='sky2', dur=7.0, kind='sky', t=(2.0, 2.01), look='and', fov=(100, 96), clock=True, title='YOUR SKY'),
    dict(name='warp', dur=18.0, kind='shoulder', t=(3.0, 3.80), cam=dict(back=(40, 55), up=(36, 40), side=(8, 20)), clock=True,
         caps=[('THEY START TO PULL', 3.5, 17.0)]),
    dict(name='sky375', dur=18.0, kind='sky', t=(3.75, 3.80), look='and', fov=(108, 100), clock=True, title='YOUR SKY',
         caps=[('HERE IT COMES', 10.0, 17.5)]),
    dict(name='pass1', dur=18.0, kind='orbit', t=(3.86, 4.02), cam=dict(el=(30, 26), az=(110, 135), D=(110, 85)), clock=True,
         title='2 · FIRST PASS'),
    dict(name='inside', dur=18.0, kind='fly', t=(3.95, 4.00), clock=True, photo=.12, glow=.45, sg=1.6, pf=.004, pn=.3,
         caps=[('STARS ALMOST NEVER CRASH', 1.0, 8.5), ('IF OUR SUN WERE A GRAIN OF SAND', 9.0, 17.5), ('THE NEXT STAR WOULD BE 29 KM AWAY', 10.5, 17.5, 'gold')]),
    dict(name='gas', dur=15.0, kind='both', t=(4.08, 4.30), cam=dict(el=(35, 32), az=(20, 30), zoom=1.15), clock=True,
         caps=[('BUT GAS DOES CRASH', 1.0, 14.0), ('NEW STARS IGNITE', 3.5, 14.0, 'gold'), ('NEW STARS · DRAWN', 3.5, 15.0, 'tag')]),
    dict(name='skyx', dur=16.0, kind='sky', t=(4.30, 4.33), look='and', fov=(110, 104), clock=True, title='YOUR SKY',
         caps=[('TWO GALAXIES, ONE SKY', 2.5, 15.5)]),
    dict(name='flung', dur=12.0, kind='orbit', t=(4.33, 4.45), cam=dict(el=(45, 42), az=(180, 195), D=(75, 85), tgt=('sun', 'sun')), clock=True,
         over=['ring', 'trail'], caps=[('OUR SUN', 1.0, 11.5), ('FLUNG OUT?', 2.5, 11.5, 'gold')]),
    dict(name='apart', dur=9.0, kind='both', t=(4.45, 4.52), cam=dict(el=(30, 30), az=(40, 45), zoom=.95), clock=True,
         caps=[('IS IT OVER?', 3.5, 8.6)]),
    dict(name='stop', dur=9.0, kind='both', t=(4.52, 4.58), cam=dict(el=(30, 32), az=(45, 50), zoom=.95), clock=True,
         title='3 · THE TURN', caps=[('THEY STOP', 2.0, 8.6)]),
    dict(name='pullback', dur=16.0, kind='both', t=(4.58, 4.97), cam=dict(el=(32, 40), az=(50, 60), zoom=1.05, pad=640), clock=True, over=['halos', 'paths_c'], hfill=.8,
         caps=[('GRAVITY PULLS THEM BACK', 1.5, 15.5), ('DARK MATTER AND PATHS · DRAWN', 1.5, 16.0, 'tag')]),
    dict(name='pass2', dur=28.0, kind='orbit', t=(5.00, 5.30), cam=dict(el=(35, 25), az=(60, 100), D=(120, 90)), clock=True,
         title='SECOND PASS'),
    dict(name='sky5', dur=20.0, kind='sky', t=(5.40, 5.43), look='com', fov=(110, 104), clock=True, title='YOUR SKY',
         caps=[('NO MILKY WAY ANYMORE', 4.0, 19.5)]),
    dict(name='moving', dur=12.0, kind='orbit', t=(5.43, 5.55), cam=dict(el=(55, 50), az=(100, 115), D=(150, 140)), clock=True,
         over=['ring', 'trail'], caps=[('OUR SUN', 1.0, 11.5), ('STILL MOVING', 2.5, 11.5, 'gold')]),
    dict(name='cores', dur=22.0, kind='orbit', t=(5.55, 5.95), cam=dict(el=(50, 40), az=(115, 160), D=(60, 45)), clock=True, over=['bh'], xs=.55,
         title='4 · THE HEARTS', caps=[('TWO BLACK HOLES', 1.5, 21.5), ('BLACK HOLES · DRAWN', 1.5, 22.0, 'tag')]),
    dict(name='merge', dur=16.0, kind='orbit', t=(5.95, 6.05), cam=dict(el=(40, 38), az=(160, 170), D=(45, 55)), clock=True, over=['bh', 'flash'], xs=.6,
         caps=[('THEY BECOME ONE', 8.5, 15.6), ('BLACK HOLES · DRAWN', 0, 16.0, 'tag')]),
    dict(name='one', dur=18.0, kind='orbit', t=(6.05, 6.80), cam=dict(el=(38, 30), az=(170, 215), D=(70, 85)), clock=True, xs=.6,
         caps=[('ONE GALAXY', 2.0, 17.5), ('MILKDROMEDA', 3.5, 17.5, 'gold')]),
    dict(name='ask', dur=10.0, kind='orbit', t=(6.80, 6.80), cam=dict(el=(30, 30), az=(215, 218), D=(85, 85), tgt=('sunmidc', 'sunmidc'), lift=9), clock=True, over=['ring', 'paths'], xs=.6,
         caps=[('SO WHERE DID OUR SUN GO?', 1.0, 10.0, 'big')]),
    dict(name='replay', dur=28.0, kind='orbit', t=(0.0, 6.80), tmap=((0, 0), (.18, 3.3), (.86, 6.2), (1, 6.8)),
         cam=dict(el=(55, 45), az=(200, 255), D=(85, 120), tgt=('follow', 'follow')), clock=True, over=['gold', 'count'],
         caps=[('EVERY STAR THAT STARTED WHERE OUR SUN DID', .5, 7.5)]),
    dict(name='answer', dur=18.0, kind='orbit', t=(6.80, 6.80), cam=dict(el=(70, 72), az=(255, 262), D=(100, 90), tgt=('sunmidc', 'sunmidc'), align='sun', lift=-4), clock=True,
         over=['gold', 'count', 'answer']),
    dict(name='final', dur=15.0, kind='sky', t=(6.80, 6.82), look='com', fov=(110, 104), clock=True, title='YOUR SKY'),
    dict(name='hubble', dur=9.0, kind='sky', t=(6.82, 6.83), look='com', fov=(104, 102), expo='final', clock=True, title='YOUR SKY',
         caps=[('MOST SIMULATIONS AGREE', .5, 8.5), ('HUBBLE, 2012', 1.5, 8.5, 'gold')]),
    dict(name='redsun', dur=13.0, kind='sky', t=(6.83, 6.84), look='com', fov=(102, 100), expo='final', clock=True, title='YOUR SKY', over=['redsun'],
         caps=[('BY THEN, OUR SUN IS SWELLING', 3.5, 12.5), ('THE SUN · DRAWN TO SCALE', 3.5, 13.0, 'tag')]),
    dict(name='end', dur=20.0, kind='sky', t=(0.0, 0.0005), look='and', fov=(100, 98), expo='tonight', title='TONIGHT', over=['mark_and'],
         caps=[('WHAT DID YOU GUESS?', 1.0, 20.0, 'big')]),
]
T_FINAL = 6.8
MESH_T0 = 3.70   # photo discs start here (before the first pass the discs are still undisturbed)


def frames():
    out = []; f0 = 0
    for si, s in enumerate(SHOTS):
        n = int(round(s['dur'] * FPS))
        for k in range(n):
            u = k / max(1, n - 1)
            if 'tmap' in s: t = float(np.interp(u, [q[0] for q in s['tmap']], [q[1] for q in s['tmap']]))
            else: t = lerp(s['t'][0], s['t'][1], u)
            out.append((f0 + k, si, u, round(t, 9)))
        f0 += n
    return out


FR = frames()
TARGETS = sorted(set([x[3] for x in FR] + [T_FINAL, MESH_T0] + [s['t'][0] for s in SHOTS]))

# ------------------------------------------------------------------ simulation
lib = ctypes.CDLL(os.path.join(JOB, 'libsim7.so'))
dp = np.ctypeslib.ndpointer(np.float64, flags='C_CONTIGUOUS'); ip = np.ctypeslib.ndpointer(np.int32, flags='C_CONTIGUOUS')
lib.centres.argtypes = [ctypes.c_double, ctypes.c_int, dp, ctypes.c_int, dp, dp, dp, ip, dp, dp, dp, dp]; lib.centres.restype = ctypes.c_int
lib.stars_ckpt.argtypes = [ctypes.c_int, dp, dp, ctypes.c_int, dp, dp, dp, ctypes.c_int, ip, ip, dp, dp]
lib.advance.argtypes = [ctypes.c_int, dp, dp, ctypes.c_int, ctypes.c_int, dp, dp, dp]


def centres():
    D0, VR, VT = 770., -110., 19.
    x1 = np.array([-M2 / MT * D0, 0, 0.]); x2 = np.array([M1 / MT * D0, 0, 0.])
    v1 = -M2 / MT * np.array([VR, VT, 0.]); v2 = M1 / MT * np.array([VR, VT, 0.])
    targ = np.ascontiguousarray(np.array(TARGETS) / TU)
    maxs = 60000; hs = np.zeros(maxs); X1 = np.zeros((maxs + 1) * 3); X2 = np.zeros((maxs + 1) * 3); ss = np.zeros(len(targ), np.int32)
    ns = lib.centres(.0004, len(targ), targ, maxs, hs, X1, X2, ss, x1, x2, v1, v2)
    assert ns > 0
    return ns, hs, X1, X2, ss


NS, HS, X1, X2, SS = centres()
STEP = {t: int(SS[i]) for i, t in enumerate(TARGETS)}
X1r, X2r = X1.reshape(-1, 3), X2.reshape(-1, 3)


def ckpt_times(): return sorted(set([s['t'][0] for s in SHOTS] + [T_FINAL]))


def run_ckpt():
    ct = ckpt_times(); nproc = int(os.environ.get('NPROC', os.cpu_count() or 4))
    if not os.path.exists(f'{SIMD}/icP_{TAG}.npy'):
        env = dict(os.environ, ICONLY='1', OUTDIR=SIMD)
        subprocess.run([sys.executable, os.path.join(JOB, 'run7.py'), os.environ.get('SCALE', '32'), '42', TAG], env=env, check=True)
    # LV7-M3: low-memory checkpoints. Each worker advances its slice of stars from one checkpoint time to the next and
    # writes its rows straight into the full-size files (memory = one slice, not every checkpoint at once).
    from numpy.lib.format import open_memmap
    Pi = np.load(f'{SIMD}/icP_{TAG}.npy', mmap_mode='r'); N = len(Pi)
    for t in ct:
        for q in 'PV': open_memmap(f'{SIMD}/ck_{TAG}_{t:.4f}_{q}.npy.part', mode='w+', dtype=np.float64, shape=(N, 3)).flush()
    procs = [subprocess.Popen([sys.executable, __file__, '_slice', str(k), str(nproc)]) for k in range(nproc)]
    for p in procs: assert p.wait() == 0
    for t in ct:
        for q in 'PV': os.replace(f'{SIMD}/ck_{TAG}_{t:.4f}_{q}.npy.part', f'{SIMD}/ck_{TAG}_{t:.4f}_{q}.npy')
    # our 'Sun': a median-outcome star that starts 8 kpc out in the Milky Way's disc
    ic = np.load(f'{SIMD}/ic_{TAG}.npz'); P = np.load(f'{SIMD}/ck_{TAG}_{T_FINAL:.4f}_P.npy')
    s = STEP[T_FINAL]; c = np.stack([X1r[s], X2r[s]]); com = (c[0] * M1 + c[1] * M2) / MT
    sel = (ic['owner'] == 0) & (ic['kind'] == 0) & (ic['R0'] > 7) & (ic['R0'] < 9); r = np.linalg.norm(P[sel] - com, axis=1)
    idx = np.where(sel & (ic['R0'] > 7.95) & (ic['R0'] < 8.05))[0]; rr = np.linalg.norm(P[idx] - com, axis=1)
    sun = int(idx[np.argmin(np.abs(rr - np.median(r)))]); np.save(f'{SIMD}/sun_{TAG}.npy', np.array([sun]))
    print('checkpoints', ct, 'sun', sun, 'thrown out %.1f%% stays %.1f%% centre %.1f%%' % ((r >= 12).mean() * 100, ((r >= 4) & (r < 12)).mean() * 100, (r < 4).mean() * 100), flush=True)


def _slice(k, n):
    Pi = np.load(f'{SIMD}/icP_{TAG}.npy', mmap_mode='r'); Vi = np.load(f'{SIMD}/icV_{TAG}.npy', mmap_mode='r'); N = len(Pi)
    a0, a1 = N * k // n, N * (k + 1) // n
    P = np.array(Pi[a0:a1], np.float64); V = np.array(Vi[a0:a1], np.float64); m = a1 - a0     # copies: the C code writes into them
    s0 = 0
    for t in ckpt_times():
        s1 = STEP[t]
        if s1 > s0: lib.advance(m, P.reshape(-1), V.reshape(-1), s0, s1, HS, X1, X2); s0 = s1
        for q, arr in (('P', P), ('V', V)):
            mm = np.load(f'{SIMD}/ck_{TAG}_{t:.4f}_{q}.npy.part', mmap_mode='r+'); mm[a0:a1] = arr; mm.flush(); del mm
        print(f'slice {k}: t={t}', flush=True)


# ------------------------------------------------------------------ drawing
PLATE = {}
def plate():
    if not PLATE:
        d = os.path.join(JOB, 'plate')
        for k in ('fg', 'glow'): PLATE[k] = cv2.resize(cv2.imread(f'{d}/{k}.png'), (W, H), interpolation=cv2.INTER_AREA).astype(np.float32)
        PLATE['m'] = cv2.resize(cv2.imread(f'{d}/mask.png', 0), (W, H), interpolation=cv2.INTER_AREA).astype(np.float32)[..., None] / 255
    return PLATE


def text(im, items):
    from PIL import Image, ImageDraw, ImageFont
    pil = Image.fromarray(im[:, :, ::-1]); d = ImageDraw.Draw(pil, 'RGBA'); k = W / 3840
    for (s, x, y, sz, anchor, col, a) in items:
        if a <= 0: continue
        f = ImageFont.truetype(os.environ.get('FONT', os.path.join(JOB, 'Teko.ttf')), int(sz * k))
        try: f.set_variation_by_axes([600])
        except Exception: pass
        c = tuple(col[:3]) + (int(255 * a),)
        d.text((x * k + 3, y * k + 4), s, font=f, fill=(0, 0, 0, int(150 * a)), anchor=anchor); d.text((x * k, y * k), s, font=f, fill=c, anchor=anchor)
    return np.array(pil)[:, :, ::-1].copy()


GOLD = (255, 214, 120); WH = (255, 255, 255); GR = (200, 205, 215)


class Film:
    def __init__(self):
        import gal
        self.gal = gal; self.N = gal.N
        self.sun = int(np.load(f'{SIMD}/sun_{TAG}.npy')[0])
        self.P = None; self.V = None; self.step = None; self.h = None; self.hstep = -999; self.expo = {}
        # exposures come from fixed frames; the first worker saves them so the others skip the extra warm-up renders
        import hashlib
        hs = hashlib.md5()
        for fn in ('film7.py', 'film7_m2.py', 'gal.py', 'ggl.py', 'photo7.py', 'mesh7.py'):      # any change to the look makes a new file
            hs.update(open(os.path.join(JOB, fn), 'rb').read())
        hs.update(repr(sorted((k, v) for k, v in os.environ.items() if k in ('TAG', 'SCALE', 'W', 'HF', 'MESH', 'MGRID', 'PTAU', 'MESHK', 'MESHB', 'MESHC', 'MESHR', 'PBLOOM', 'PLO', 'PSUB', 'PCMP0', 'PSTR0', 'PSPARK', 'GLGAIN', 'RENDERER'))).encode())
        self.expf = f'{SIMD}/expo_{TAG}_{W}_{hs.hexdigest()[:10]}.json'
        if os.path.exists(self.expf):
            import json; self.expo = json.load(open(self.expf))
        self.photo = None; self.pt = None
        if os.environ.get('MESH'):
            import photo7; self.photo7 = photo7

    def photo_layer(self, cam, col, c, t, sky=False):
        if self.photo is None or (self.pt is not None and t < self.pt):
            self.photo = self.photo7.Photo(sys.modules[__name__])
        self.photo.goto(t); self.pt = t
        return self.photo.render(cam, col, c, t, gals=(1,) if sky else (0, 1), dust_gals=(1,) if sky else (0, 1))

    def _save_expo(self):
        import json
        try:
            tmp = self.expf + f'.{os.getpid()}'; json.dump({k: float(v) for k, v in self.expo.items()}, open(tmp, 'w')); os.replace(tmp, self.expf)
        except OSError: pass

    def push_cam(self, c, com, sun, k):
        """wide view of both galaxies (k=0) -> above our galaxy's disc, our Sun and the centre in view (k=1)"""
        gal = self.gal
        n0 = gal.RM[0] @ np.array([0, 0, 1.0])
        dA = c[1] - c[0]; dA /= np.linalg.norm(dA)
        if n0 @ np.array([0, 0, 1.0]) < 0: n0 = -n0
        # start: behind and above our galaxy, Andromeda looming beyond it
        C0 = c[0] - dA * 48 + n0 * 26; T0 = c[0] + dA * 26
        # end: above our disc, our Sun and the centre in view
        dirn = (C0 - sun) / np.linalg.norm(C0 - sun); nn = n0 if dirn @ n0 > 0 else -n0
        e1 = .40 * dirn + .92 * nn; e1 /= np.linalg.norm(e1)
        aim = sun * .6 + c[0] * .4; C1 = aim + e1 * 40
        return lerp(C0, C1, k), lerp(T0, aim, k)

    def ring(self, im, cam, sun, a):
        d = sun - cam.C; z = d @ cam.fw
        if z <= 0: return im
        x = W / 2 + cam.f * (d @ cam.rt) / z; y = H / 2 - cam.f * (d @ cam.up) / z
        ov = im.copy(); r = int(W * .018)
        cv2.circle(ov, (int(x * 16), int(y * 16)), r * 16, (120, 214, 255), max(2, W // 520), cv2.LINE_AA, 4)
        return cv2.addWeighted(ov, a, im, 1 - a, 0)

    def goto(self, t, shot_start):
        s1 = STEP[t]
        if self.P is None or self.step is None or s1 < self.step or self.cur_ck != shot_start:
            self.P = np.load(f'{SIMD}/ck_{TAG}_{shot_start:.4f}_P.npy'); self.V = np.load(f'{SIMD}/ck_{TAG}_{shot_start:.4f}_V.npy')
            self.step = STEP[shot_start]; self.cur_ck = shot_start; self.hstep = -999
        if s1 > self.step:
            lib.advance(self.N, self.P.reshape(-1), self.V.reshape(-1), self.step, s1, HS, X1, X2); self.step = s1
        return self.P, np.stack([X1r[s1], X2r[s1]])

    def frame(self, f):
        _, si, u, t = FR[f]; sh = SHOTS[si]; gal = self.gal
        if sh['name'] not in ('cold', 'sun', 'crash'): return self.frame2(f)
        if sh['kind'] in ('push', 'out') and 'close' not in self.expo and not getattr(self, '_probe', False):
            # exposure follows the camera: 'wide' from the push's first frame, 'close' from its last (our disc up close).
            # Both come from fixed frames, so every render worker gets the same values.
            fp = [i for i, x in enumerate(FR) if SHOTS[x[1]]['kind'] == 'push']
            self._probe = True
            for key, fi in (('wide', fp[0]), ('close', fp[-1])):
                img = self.frame(fi); self.expo[key] = 1.0 / max(np.percentile(img.mean(2), 99.95), 1e-12)
            self._probe = False; self._save_expo()
        P, c = self.goto(t, sh['t'][0])
        if self.h is None or abs(f - self.hstep) >= 10:
            self.h = None; self.hstep = f
        gal.MESH_GALS = (1,) if sh['kind'] == 'sky' else (0, 1)
        col, h, dust, dtau = gal.attrs(P, c, t, h=self.h); self.h = h
        dtau = dtau * 4
        com = (c[0] * M1 + c[1] * M2) / MT; sun = P[self.sun]
        tag = ('OUR SIMULATION · TIME SPED UP', 3750, 245, 80, 'rs', GR, 1.0)
        if sh['kind'] == 'sky':
            look = c[1] + (c[0] - c[1]) * 0 + np.array([0, 0, 1.0]) * lerp(0, 6, ease(u))
            cam = gal.Cam(sun, look, up=gal.RM[0] @ np.array([0, 0, 1.0]), fov=lerp(110, 104, ease(u)), W=W, H=H, znear=.25)
            v = cam.vec(); v[14] = H * .45
            class _C: pass
            cc = _C(); cc.W, cc.H = W, H; cc.vec = lambda: v; cc.C = cam.C; cc.f = cam.f
            img, st = gal.render(P, col, h, dust, dtau, cc, nsub=12, pointfrac=.0005, gss=1.0, zr=(.25, 3000), sgmax=W * .03, zglow=1.5, pnear=.05)
            if hasattr(self, 'photo7'):
                ph, _ = self.photo_layer(cc, col, c, t, sky=True); img = img + ph
            key = sh['name']
            if getattr(self, '_probe', False): return img
            if key not in self.expo:
                f0 = next(i for i, x in enumerate(FR) if x[1] == si)      # always from the shot's first frame
                if f0 != f:
                    self._probe = True; img0 = self.frame(f0); self._probe = False
                else: img0 = img
                self.expo[key] = 1.0 / max(np.percentile(img0.mean(2), 99.93), 1e-12); self._save_expo()
            im, _ = gal.tone(img, st, exposure=self.expo[key], bloom=.22, star_gain=.7)
            pl = plate(); x = im.astype(np.float32)
            x = x * (1 - pl['m']) + pl['glow'] * .55 * (1 - pl['m']) + pl['fg'] * pl['m']
            im = np.clip(x, 0, 255).astype(np.uint8)
            items = [('+4 BILLION YEARS', 3750, 160, 130, 'rs', GOLD, 1.0), ('YOUR SKY', 90, 160, 130, 'ls', GOLD, 1.0), tag]
            return text(im, items)
        if sh['kind'] == 'out':
            el = math.radians(lerp(30, 24, ease(u))); az = math.radians(lerp(125, 140, ease(u))); D = lerp(84, 80, ease(u))
            C = com + D * np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
            tgt = com
            k = ease(u / .45)                                   # start where the push to our Sun ended, then pull back
            if k < 1:
                Cp, Tp = self.push_cam(c, com, sun, 1.0)
                C = lerp(Cp, C, k); tgt = lerp(Tp, com, k)
            cam = gal.Cam(C, tgt, fov=52, W=W, H=H)
            img, st = gal.render(P, col, h, dust, dtau, cam, nsub=6, pointfrac=.0002, gss=1.0)
            if hasattr(self, 'photo7'):
                ph, pm = self.photo_layer(cam, col, c, t); img = img * pm + ph; st = st * pm
            ex = math.exp(lerp(math.log(self.expo['close']), math.log(self.expo['wide']), ease(u / .45)))
            im, _ = gal.tone(img, st, exposure=ex, star_gain=.3, bloom=float(os.environ.get('PBLOOM', .08)))
            self.last_out = (C, com)
            a = 1 - ease(u / .15)                               # the YOU ARE HERE ring fades as we pull back
            if a > 0: im = self.ring(im, cam, sun, a)
            return text(im, [tag])
        if sh['kind'] == 'push':
            C, tgt = self.push_cam(c, com, sun, ease(u / .8))
            cam = gal.Cam(C, tgt, fov=52, W=W, H=H)
            img, st = gal.render(P, col, h, dust, dtau, cam, nsub=6, pointfrac=.0002, gss=1.0)
            if hasattr(self, 'photo7'):
                ph, pm = self.photo_layer(cam, col, c, t); img = img * pm + ph; st = st * pm
            if getattr(self, '_probe', False): return img
            ex = math.exp(lerp(math.log(self.expo['wide']), math.log(self.expo['close']), ease(u / .8)))
            im, _ = gal.tone(img, st, exposure=ex, star_gain=.3, bloom=float(os.environ.get('PBLOOM', .08)))
            d = sun - cam.C; z = d @ cam.fw; x = W / 2 + cam.f * (d @ cam.rt) / z; y = H / 2 - cam.f * (d @ cam.up) / z
            a = ease((u - .35) / .2)
            if a > 0: im = self.ring(im, cam, sun, a)
            items = [('YOU ARE HERE', x, y - W * .028, 125, 'ms', GOLD, a), ('OUR SUN', x, y + W * .048, 100, 'ms', WH, a), tag]
            items = [(s_, x_ * 3840 / W if i < 2 else x_, y_ * 3840 / W if i < 2 else y_, *r_) for i, (s_, x_, y_, *r_) in enumerate(items)]
            return text(im, items)


import film7_m2; film7_m2.install(sys.modules[__name__])


def render(a, b):
    out = os.environ.get('OUT', os.path.join(JOB, 'frames')); os.makedirs(out, exist_ok=True)
    F = Film()
    for f in range(a, min(b, len(FR))):
        p = f'{out}/f{f:05d}.jpg'
        if os.path.exists(p): continue
        try: fd = os.open(p + '.lock', os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.close(fd)   # claim the frame, so workers can share a range
        except FileExistsError: continue
        try:
            t0 = time.time(); im = F.frame(f)
            cv2.imwrite(p + '.tmp.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, 94]); os.replace(p + '.tmp.jpg', p)
            print(f'f{f:05d} {FR[f][1]} {time.time() - t0:.2f}s', flush=True)
        finally:
            try: os.remove(p + '.lock')
            except OSError: pass


def shot_spans(a, b):
    """(shot index, first frame, end frame) for every shot overlapping frames [a, b)."""
    sp = {}
    for f in range(max(0, a), min(b, len(FR))):
        i = FR[f][1]; lo, hi = sp.get(i, (f, f)); sp[i] = (min(lo, f), max(hi, f + 1))
    return sorted(((i, lo, hi) for i, (lo, hi) in sp.items()), key=lambda x: x[1])


def render_shots(a, b):
    """Workers share [a, b) one whole shot at a time (longest first): each shot starts from its own checkpoint,
    so no worker re-runs the simulation through frames another worker renders."""
    out = os.environ.get('OUT', os.path.join(JOB, 'frames')); os.makedirs(out, exist_ok=True)
    for i, lo, hi in sorted(shot_spans(a, b), key=lambda x: x[1] - x[2]):
        if all(os.path.exists(f'{out}/f{f:05d}.jpg') for f in range(lo, hi)): continue
        try: fd = os.open(f'{out}/shot{i:02d}_{lo}_{hi}.claim', os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.close(fd)
        except FileExistsError: continue
        print(f'shot {i} {SHOTS[i]["name"]} frames {lo}-{hi - 1}', flush=True)
        render(lo, hi)


def split(n):
    """Cut the film into n ranges of about equal length, each starting at a shot boundary."""
    starts = [lo for _, lo, _ in shot_spans(0, len(FR))]; cuts = [0]
    for k in range(1, n):
        cuts.append(min(starts, key=lambda s: abs(s - len(FR) * k / n)))
    cuts.append(len(FR)); return [(cuts[k], cuts[k + 1]) for k in range(n)]


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'plan':
        for i, s in enumerate(SHOTS): print(i, s['name'], s['dur'], s['t'])
        print('frames', len(FR), 'targets', len(TARGETS), 'steps', NS)
    elif cmd == 'ckpt': run_ckpt()
    elif cmd == 'ckcheck':      # exit 0 when every checkpoint this shot list needs exists
        miss = [t for t in ckpt_times() if not os.path.exists(f'{SIMD}/ck_{TAG}_{t:.4f}_P.npy')]
        print('missing', miss); sys.exit(1 if miss else 0)
    elif cmd == '_slice': _slice(int(sys.argv[2]), int(sys.argv[3]))
    elif cmd == 'render': render(int(sys.argv[2]), int(sys.argv[3]))
    elif cmd == 'render_shots': render_shots(int(sys.argv[2]), int(sys.argv[3]))
    elif cmd == 'split': print('\n'.join(f'{x} {y}' for x, y in split(int(sys.argv[2]))))
