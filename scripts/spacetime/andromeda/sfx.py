"""Sound for the Andromeda Short: every effect comes from an event on screen; tails fold modulo D so the loop is
seamless. Music: Majestic-12 (Alex Jones / Xander Jones, YouTube Audio Library), offset so its post-break downbeat
lands on the first pass (10.0 s). Run: python3 sfx.py MUSIC48.wav OUT.wav"""
import sys as _s, os as _o; _s.path.insert(0, _o.path.join(_o.path.dirname(_o.path.abspath(__file__)), '..'))  # shared engine.py
import sys, math
import numpy as np, soundfile as sf
from scipy import signal
from timeline import D
T_BH0, T_BH = 22.0, 26.0
OFFSET = 33.2
SR = 48000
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




def chirp(t0, t1, f0=32., f1=240.):
    """Gravitational-wave chirp: f ~ (t_c - t)^(-3/8), amplitude ~ f^(2/3)."""
    n = int((t1 - t0) * SR); t = np.arange(n) / SR; T = t1 - t0
    tau = np.maximum(T - t, 1e-3)
    f = f0 * (tau / T) ** (-3 / 8); f = np.minimum(f, f1)
    ph = 2 * math.pi * np.cumsum(f) / SR
    a = (f / f1) ** (2 / 3)
    y = (np.sin(ph) + .35 * np.sin(2 * ph) + .15 * np.sin(3 * ph)) * a * np.minimum(1, t / .5)
    return y


def build(music_path, fx_gain=.6, music_db=0.0):
    T0, T1 = -4.0, D + 10.0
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

    # the three choices pop in
    for k, nn in enumerate(('C5', 'F5', 'A5')):
        put(pluck(NOTE[nn], 1.2), 1.0 + .18 * k, .24, pan=(k - 1) * .5, rev=.4)
    # the invisible wells meet: a deep swell
    dur = 6.5; rb = brown(int(dur * SR)); tt = np.arange(len(rb)) / SR
    sw = np.sin(np.pi * np.clip(tt / dur, 0, 1)) ** 2
    put(np.stack([lp(rb, 120) * sw, lp(brown(len(rb)), 120) * sw], 1) * 1.5, 3.0, .75, rev=.25)
    # rush into the first pass, impact, the tails tearing out
    put(whoosh(1.6, 200, 2400), 8.5, .30, rev=.4)
    put(boom(5.0, 75, 26, .6), 10.0, .80, rev=.45)
    w = whoosh(2.2, 3200, 250); put(w, 10.05, .22, pan=-.3, rev=.5); put(whoosh(2.4, 2800, 300), 10.25, .18, pan=.35, rev=.5)
    # gravity pulls them back: a rising drone, the second plunge
    put(drone(2.4, 43.65, 1.6), 15.7, .20, rev=.3)
    put(boom(4.0, 60, 28, .4), 18.0, .55, rev=.5)
    # the black holes: chirp, then the merger
    put(chirp(T_BH0 + .4, T_BH), T_BH0 + .4, .65, rev=.35)
    rv = whoosh(1.2, 300, 3500)[::-1]; put(rv, T_BH - 1.1, .22, rev=.4)
    put(boom(6.5, 62, 18, .5), T_BH, 1.0, rev=.55)
    sh = sum(bell(NOTE[n_], 5.0, .5) for n_ in ('F4', 'C5', 'F5', 'A5')) / 4
    put(sh, T_BH + .03, .22, rev=.8)
    # the answer lights up
    ch = sum(bell(NOTE[n_], 3.0, .8) for n_ in ('F5', 'A5', 'C6')) / 3
    put(ch, 27.0, .20, rev=.6)

    ir = reverb_ir()
    rvb = np.stack([signal.fftconvolve(wet[:, c], ir[:, c])[:n] for c in range(2)], 1)
    fx = dry + rvb * .8
    L = int(D * SR); i0 = int(-T0 * SR)
    loop = np.zeros((L, 2))
    for k_ in range(-1, 3):
        a = i0 + k_ * L
        s0, s1 = max(0, a), min(n, a + L)
        if s1 > s0: loop[s0 - a:s1 - a] += fx[s0:s1]
    mus, msr = sf.read(music_path); assert msr == SR
    m = mus[int(OFFSET * SR): int(OFFSET * SR) + L]
    tt = np.arange(L) / SR
    # the last 0.7 s crossfade into the music that leads into frame 0 (track position t + OFFSET - D)
    xf = np.clip((tt - (D - .7)) / .7, 0, 1)
    lead = mus[int((OFFSET - D) * SR) + np.arange(L)]
    m = m * (1 - xf)[:, None] + lead * xf[:, None]
    # a breath before the merger: duck the music, then let it back in under the boom
    duck = 1 - .55 * np.clip((tt - (T_BH - 1.0)) / .6, 0, 1) * (1 - np.clip((tt - (T_BH + .1)) / 1.2, 0, 1))
    m = m * duck[:, None] * 10 ** (music_db / 20)
    return m + loop * fx_gain


if __name__ == '__main__':
    mix = build(sys.argv[1])
    import pyloudnorm as pyln
    meter = pyln.Meter(SR); lu = meter.integrated_loudness(mix)
    mix = mix * 10 ** ((-14.0 - lu) / 20)
    print('loudness before', round(lu, 2), 'peak after gain', round(20 * math.log10(np.abs(mix).max()), 2))
    sf.write(sys.argv[2], mix.astype(np.float32), SR, subtype='FLOAT')
