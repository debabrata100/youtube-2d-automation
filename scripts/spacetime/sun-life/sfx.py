"""Sound that comes from the picture: every effect is caused by an event on screen (scene.events + planet transits).
The effects track is built on an extended timeline and folded modulo D, so tails and the next cloud's rumble wrap
seamlessly into frame 0 (the Short loops). Music: a library track under it, offset so its swells hit the story.
Run: python3 sfx.py MUSIC.wav OFFSET OUT.wav"""
import sys as _s, os as _o; _s.path.insert(0, _o.path.join(_o.path.dirname(_o.path.abspath(__file__)), '..'))  # shared engine.py
import sys, math, json
import numpy as np, soundfile as sf
from scipy import signal
import scene as S

SR = 48000
D = S.D
rng = np.random.default_rng(4)


def env_exp(n, tau): return np.exp(-np.arange(n) / (tau * SR))


def lp(x, f, o=2): b, a = signal.butter(o, f / (SR / 2), 'low'); return signal.lfilter(b, a, x)
def hp(x, f, o=2): b, a = signal.butter(o, f / (SR / 2), 'high'); return signal.lfilter(b, a, x)
def bp(x, f1, f2, o=2): b, a = signal.butter(o, [f1 / (SR / 2), f2 / (SR / 2)], 'band'); return signal.lfilter(b, a, x)


def brown(n):
    w = rng.normal(0, 1, n); b = np.cumsum(w); b = hp(b, 15); return b / (np.abs(b).max() + 1e-9)


def reverb_ir(sec=3.2, damp=6000):
    n = int(sec * SR)
    ir = np.stack([rng.normal(0, 1, n), rng.normal(0, 1, n)], 1) * env_exp(n, sec / 6.5)[:, None]
    ir[:, 0] = lp(ir[:, 0], damp); ir[:, 1] = lp(ir[:, 1], damp)
    ir[:int(.012 * SR)] = 0
    return ir / np.sqrt((ir ** 2).sum(0))[None]


NOTE = {'F3': 174.61, 'A3': 220.0, 'C4': 261.63, 'D4': 293.66, 'F4': 349.23, 'G4': 392.0, 'A4': 440.0, 'C5': 523.25,
        'D5': 587.33, 'F5': 698.46, 'G5': 783.99, 'A5': 880.0, 'C6': 1046.5}
PLANET_NOTE = {'MERCURY': 'C6', 'VENUS': 'G5', 'EARTH': 'F5', 'MARS': 'D5', 'JUPITER': 'F3', 'SATURN': 'A3', 'URANUS': 'C5', 'NEPTUNE': 'A4'}


def bell(f, dur=3.0, bright=1.0):
    n = int(dur * SR); t = np.arange(n) / SR
    parts = [(1, 1, 1.0), (2.0, .45, .55), (2.76, .3, .35), (5.4, .12 * bright, .18), (8.9, .05 * bright, .1)]
    y = sum(a * np.sin(2 * math.pi * f * r * t) * np.exp(-t / (dur * d)) for r, a, d in parts)
    y *= np.minimum(1, t / .004)
    return y / np.abs(y).max()


def pluck(f, dur=1.6):
    n = int(dur * SR); t = np.arange(n) / SR
    y = (np.sin(2 * math.pi * f * t) + .3 * np.sin(4 * math.pi * f * t) + .12 * np.sin(6 * math.pi * f * t)) * np.exp(-t / .35)
    return y * np.minimum(1, t / .003)


def boom(dur=4.0, f0=70, f1=30, noise=.5):
    n = int(dur * SR); t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / .5)
    ph = 2 * math.pi * np.cumsum(f) / SR
    y = np.sin(ph) * np.exp(-t / 1.1) + noise * lp(rng.normal(0, 1, n), 300) * np.exp(-t / .35)
    return y * np.minimum(1, t / .002)


def whoosh(dur=2.4, f_lo=300, f_hi=3500):
    n = int(dur * SR); t = np.arange(n) / SR
    x = rng.normal(0, 1, n); out = np.zeros(n)
    blk = 1024
    for i in range(0, n, blk):
        u = i / n; fc = f_lo + (f_hi - f_lo) * math.sin(math.pi * u) ** 1.5
        seg = bp(x[max(0, i - 2048):i + blk], fc * .6, min(fc * 1.6, SR / 2 - 100))[-min(blk, n - i):]
        out[i:i + blk] = seg
    e = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.6
    return out * e / (np.abs(out * e).max() + 1e-9)


def drone(dur, f, rise=1.0):
    n = int(dur * SR); t = np.arange(n) / SR
    fr = f * (1 + (rise - 1) * (t / dur) ** 2)
    ph = 2 * math.pi * np.cumsum(fr) / SR
    saw = sum(np.sin(k * ph) / k for k in range(1, 9))
    return lp(saw, 900) * (t / dur) ** 1.5


def transits():
    """times each planet passes in front of the Sun as seen from the camera (the planet's note plays)."""
    out = []
    prev = {}
    for f in range(int(8.5 * 30), int(21.5 * 30)):
        t = f / 30.0; cam = S.camera(t)
        az = math.atan2(cam.C[1], cam.C[0])
        for i, p in enumerate(S.PL):
            st = S.planet_state(i, t)
            if st is None: continue
            ang = math.atan2(st[0][1], st[0][0])
            d = math.atan2(math.sin(ang - az), math.cos(ang - az))
            if i in prev and prev[i] < 0 <= d and abs(d) < .5: out.append((t, p[0], 1.0))
            if i in prev and abs(d) > 2.6 and abs(prev[i]) > 2.6 and np.sign(d) != np.sign(prev[i]): out.append((t, p[0], .55))
            prev[i] = d
    return out


def build(music_path, offset, out_path, music_gain_db=1.0, fade_end=2.6, fx_gain=.55):
    T0, T1 = -10.0, D + 10.0
    n = int((T1 - T0) * SR)
    dry = np.zeros((n, 2)); wet = np.zeros((n, 2))

    def put(sig, t, g=1.0, pan=0.0, rev=.35):
        i = int((t - T0) * SR); sig = np.asarray(sig)
        if sig.ndim == 1: sig = np.stack([sig * math.cos((pan + 1) * math.pi / 4), sig * math.sin((pan + 1) * math.pi / 4)], 1) * 1.414
        j = min(n, i + len(sig))
        if j <= max(i, 0): return
        s0 = max(0, -i)
        dry[max(i, 0):j] += sig[s0:j - i] * g * (1 - rev * .5)
        wet[max(i, 0):j] += sig[s0:j - i] * g * rev

    # the cloud: a deep rumble that swells as it falls in (tau -9 .. 4.2, anchored at 0; folds into the end)
    dur = 13.2; rb = brown(int(dur * SR)); tt = np.arange(len(rb)) / SR - 9.0
    swell = np.clip((tt + 9) / 9, 0, 1) ** 2 * .35 + np.clip(tt / 4.2, 0, 1) ** 2 * .65
    swell *= 1 - np.clip((tt - 4.0) / .3, 0, 1)
    rumble = lp(rb, 140) * swell * 1.6 + bp(rng.normal(0, 1, len(rb)), 500, 2500) * swell ** 2 * .04
    put(np.stack([rumble, lp(brown(len(rb)), 140) * swell * 1.6], 1), -9.0, .55, rev=.2)
    # rising tone into ignition
    k = int(3.2 * SR); t = np.arange(k) / SR
    rise = np.sin(2 * math.pi * np.cumsum(110 * 2 ** (t / 3.2 * 2)) / SR) * (t / 3.2) ** 3
    put(lp(rise, 2000), S.T_IGNITE - 3.2, .10, rev=.5)

    ev = S.events()
    for e in ev:
        if e['kind'] == 'ignite':
            put(boom(5, 80, 28, .6), e['t'], .7, rev=.45)
            sh = sum(bell(NOTE[n_], 4.0, .6) for n_ in ('F4', 'C5', 'F5', 'A5')) / 4
            put(sh, e['t'] + .02, .30, rev=.7)
        elif e['kind'] == 'form':
            put(bell(NOTE[PLANET_NOTE[e['planet']]], 3.2), e['t'], .16, pan=rng.uniform(-.5, .5), rev=.6)
        elif e['kind'] == 'swallow':
            put(boom(2.5, 55, 30, .9), e['t'], .55, rev=.4)
            put(hp(whoosh(.9, 1500, 6000), 1200), e['t'] - .05, .10, rev=.3)
        elif e['kind'] == 'puff':
            put(whoosh(2.2, 250, 2600), e['t'] - .5, .28, pan=rng.uniform(-.3, .3), rev=.55)
            put(boom(3.0, 60, 32, .3), e['t'], .45, rev=.5)
        elif e['kind'] == 'collapse':
            w = whoosh(1.4, 3000, 300)[::-1]
            put(w, e['t'] - 1.3, .25, rev=.4)
            put(boom(5.0, 50, 20, .2), e['t'], .75, rev=.5)
            k = int(9 * SR); t = np.arange(k) / SR
            ring = (np.sin(2 * math.pi * 1396.9 * t) + .6 * np.sin(2 * math.pi * 2093 * t + 1) + .3 * np.sin(2 * math.pi * 2794 * t)) * np.exp(-t / 3.5) * np.minimum(1, t / .8)
            put(ring, e['t'] + .9, .035, rev=.8)
    for (t, name, g) in transits():
        put(pluck(NOTE[PLANET_NOTE[name]]), t, .10 * g, pan=rng.uniform(-.6, .6), rev=.6)
    # the giant: a low drone that rises as it swells
    put(drone(S.T_RG1 - S.T_RG0 + 1.0, 43.65, 1.5), S.T_RG0, .22, rev=.3)
    # the dive and the ashes: air
    k = int(14 * SR); t = np.arange(k) / SR
    air = bp(rng.normal(0, 1, k), 2500, 9000) * np.sin(np.pi * t / 14) ** 2
    put(np.stack([air, bp(rng.normal(0, 1, k), 2500, 9000) * np.sin(np.pi * t / 14) ** 2], 1), 37.0, .05, rev=.6)

    ir = reverb_ir()
    rv = np.stack([signal.fftconvolve(wet[:, c], ir[:, c])[:n] for c in range(2)], 1)
    fx = dry + rv * .8
    # fold the extended timeline into one loop
    L = int(D * SR); i0 = int(-T0 * SR)
    loop = np.zeros((L, 2))
    for k_ in range(-1, 3):
        a = i0 + k_ * L
        s0, s1 = max(0, a), min(n, a + L)
        if s1 > s0: loop[s0 - a:s1 - a] += fx[s0:s1]
    # music
    mus, msr = sf.read(music_path)
    assert msr == SR
    m = mus[int(offset * SR): int(offset * SR) + L]
    if len(m) < L: m = np.concatenate([m, np.zeros((L - len(m), 2))])
    tt = np.arange(L) / SR
    fe = np.clip((D - tt) / fade_end, 0, 1) ** 1.5
    fs_ = np.clip(tt / .4, 0, 1)
    m = m * (fe * fs_)[:, None] * 10 ** (music_gain_db / 20)
    mix = m + loop * fx_gain
    return mix


if __name__ == '__main__':
    mus, off, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    mix = build(mus, off, out)
    import pyloudnorm as pyln
    meter = pyln.Meter(SR); lu = meter.integrated_loudness(mix)
    mix = mix * 10 ** ((-14.0 - lu) / 20)
    pk = np.abs(mix).max()
    print('loudness before', round(lu, 2), 'peak after gain', round(20 * math.log10(pk), 2))
    sf.write(out, mix.astype(np.float32), SR, subtype='FLOAT')
