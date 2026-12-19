"""Sound for Short 43: music bed (Between The Spaces) + synthesised effects anchored to the picture.
python3 sfx.py OUT.wav [voice.wav]  -> 48 kHz stereo mix (voice ducks the music when given)."""
import sys, math, subprocess, numpy as np
import scene

SR = 48000
rng = np.random.default_rng(4343)
import os
MUSIC = os.environ.get('S43_MUSIC', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'assets', 'music', '10-curio-between-the-spaces.mp3'))


def load(path, start=0.0, dur=None):
    cmd = ['ffmpeg', '-v', 'error', '-ss', str(start), '-i', path] + (['-t', str(dur)] if dur else []) + ['-f', 'f32le', '-ac', '2', '-ar', str(SR), '-']
    a = np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32).reshape(-1, 2)
    return a.copy()


def env_exp(n, tau): return np.exp(-np.arange(n) / (tau * SR))


def lp(x, fc):
    a = math.exp(-2 * math.pi * fc / SR); y = np.empty_like(x); s = 0.0
    for i in range(len(x)): s = (1 - a) * x[i] + a * s; y[i] = s
    return y


def lp_fast(x, fc, passes=2):
    # one-pole low-pass via cumulative trick (vectorised with scipy if present)
    try:
        from scipy.signal import lfilter
        a = math.exp(-2 * math.pi * fc / SR)
        for _ in range(passes): x = lfilter([1 - a], [1, -a], x)
        return x
    except ImportError:
        return lp(x, fc)


def hp_fast(x, fc): return x - lp_fast(x, fc, 1)


def thump(dur=.5, f0=70, f1=38, amp=1.0):
    n = int(dur * SR); t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t * 18); ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * env_exp(n, .13)
    nz = lp_fast(rng.standard_normal(n), 900) * env_exp(n, .05) * .9
    return (body + nz) * amp


def crackle(dur=1.6, rate=90, amp=.5, bright=6000):
    n = int(dur * SR); x = np.zeros(n)
    k = int(rate * dur); pos = (rng.random(k) ** 1.4 * n * .95).astype(int)
    for p in pos:
        m = int(rng.uniform(.002, .006) * SR); seg = rng.standard_normal(m) * env_exp(m, .0015) * rng.uniform(.3, 1)
        x[p:p + m] += seg[:max(0, min(m, n - p))]
    x = hp_fast(x, 1500)
    return x * env_exp(n, dur * .45) * amp


def firework(scale=1.0, dist=0.0):
    """Burst: thump + crackle; dist 0 (close) .. 1 (far: quieter, duller)."""
    th = thump(.7, 75, 36, .9 * scale)
    cr = crackle(1.8, 60 + 60 * scale, .45 * scale)
    n = max(len(th), int(.12 * SR) + len(cr)); x = np.zeros(n)
    x[:len(th)] += th; x[int(.12 * SR):int(.12 * SR) + len(cr)] += cr
    if dist > 0: x = lp_fast(x, 5000 * (1 - dist) + 700) * (1 - .55 * dist)
    return x


def whoosh(dur=.9, up=True, amp=.6):
    n = int(dur * SR); t = np.arange(n) / n
    nz = rng.standard_normal(n)
    e = np.sin(np.pi * t) ** 1.5
    # sweep a band-pass by blending two low-passes
    lo = lp_fast(nz, 600); hi = lp_fast(nz, 4000)
    mixk = t if up else 1 - t
    return (lo * (1 - mixk) + hi * mixk) * e * amp


def tick(amp=.35):
    n = int(.05 * SR); t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 2600 * t) * .6 + rng.standard_normal(n) * .4) * env_exp(n, .006) * amp


def blip(f=880, amp=.3):
    n = int(.18 * SR); t = np.arange(n) / SR
    return np.sin(2 * np.pi * f * t + 3 * np.sin(2 * np.pi * f * 2 * t) * env_exp(n, .02)) * env_exp(n, .06) * amp


def tear(amp=.55):
    n = int(.45 * SR); nz = rng.standard_normal(n)
    am = (rng.random(n // 300 + 1) > .45).repeat(300)[:n] * 1.0
    return hp_fast(lp_fast(nz * am, 5000), 700) * np.sin(np.linspace(0, np.pi, n)) ** .6 * amp


def riser(dur=1.4, amp=.35):
    n = int(dur * SR); t = np.arange(n) / SR
    f = 120 * (2 ** (t / dur * 3)); ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) * .5 + lp_fast(rng.standard_normal(n), 2500) * .5) * (t / dur) ** 2 * amp


def stereo(x, pan=0.0):
    l = math.cos((pan + 1) * math.pi / 4); r = math.sin((pan + 1) * math.pi / 4)
    return np.stack([x * l * 1.41, x * r * 1.41], 1)


def build(out, voice=None):
    D = scene.D; N = int(D * SR) + SR
    fx = np.zeros((N, 2))

    def put(t, sig, pan=0.0, g=1.0):
        i = int(t * SR); s = stereo(sig, pan) * g
        if i >= N: return
        fx[i:i + len(s)] += s[:N - i]

    wt, ls, le = scene.wt, scene.ls, scene.le
    # opening: soft riser into the sweep, whoosh as midnight races round
    put(0.0, riser(scene.T_SWEEP0(), .22))
    put(scene.T_SWEEP0() - .1, whoosh(scene.T_SWEEP1() - scene.T_SWEEP0() + .3, True, .45))
    # tiny distant fireworks while zones flip during the sweep
    for k in range(18):
        t = scene.T_SWEEP0() + (scene.T_SWEEP1() - scene.T_SWEEP0()) * (k + rng.random()) / 18
        put(t, firework(.35, .8), rng.uniform(-.7, .7), .55)
    # rewind
    put(scene.T_SWEEP1() + .02, whoosh(.55, False, .55))
    # pins
    put(wt(1, 'japan'), blip(780)); put(wt(1, 'new'), blip(980))
    tg = wt(1, 'new', True)
    for k in range(int((wt(2, 'neither') - tg) / .3)): put(tg + .12 + .3 * k, tick(.38))
    put(wt(2, 'neither') + .05, thump(.35, 110, 70, .35))
    # swoop to Kiritimati, countdown ticks, then the first fireworks of 2027
    put(wt(2, 'neither', True) + .1, whoosh(1.0, True, .5))
    tk = wt(2, 'christmas')
    for s in (3, 2, 1):
        if tk - s > wt(2, 'neither', True): put(tk - s, tick(.45))
    for b in scene.bursts():
        if abs(b.t0 - tk) < 2.5: put(b.t0, firework(1.2, 0.0), rng.uniform(-.5, .5), .85)
    # New Zealand an hour later (smaller, farther)
    for b in scene.bursts():
        if wt(2, 'beats') < b.t0 < ls(3): put(b.t0, firework(.6, .55), rng.uniform(-.6, .2), .35)
    # dive to Samoa
    put(ls(3) - .1, whoosh(1.1, False, .45))
    for b in scene.bursts():
        if abs(b.t0 - wt(4, 'celebrates')) < 2.5: put(b.t0, firework(1.1, 0.0), rng.uniform(-.6, .1), .85)
    # a whole day: fast ticking clock while the hours spin, then American Samoa finally celebrates
    tw0, tw1 = wt(4, 'waits'), scene.T_ASAM()
    k = 0
    for t in np.arange(tw0, tw1, .09):
        put(t, tick(.22 + .12 * (k % 2))); k += 1
    for b in scene.bursts():
        if scene.T_ASAM() - .1 < b.t0 < ls(5) + 1.5: put(b.t0, firework(.9, .1), rng.uniform(.1, .7), .7)
    # date line jump, calendar, the lost Friday
    put(min(ls(5) + .5, wt(5, 'jumped') - .8), whoosh(.9, True, .4))
    put(wt(5, 'jumped'), whoosh(.6, True, .55)); put(wt(5, 'jumped') + .25, thump(.4, 95, 55, .4))
    put(wt(5, 'friday') - .15, whoosh(.35, True, .3))
    put(wt(5, 'never'), tear(.6))
    # the last place: whoosh out and down, one lonely pop over the empty islands
    put(ls(6) + .05, whoosh(1.4, False, .45))
    put(wt(6, 'two') + .45, firework(.5, .45), .15, .45)
    put(wt(6, 'lives'), firework(.8, .3), 0.0, .55)

    # music
    tk_film = wt(2, 'christmas'); off = max(0.0, 82.0 - tk_film)
    mus = load(MUSIC, off, D + 1)[:N]
    m = np.zeros((N, 2)); m[:len(mus)] = mus
    g = np.ones(N)
    # dip for the lonely ending, back up for the loop
    a, b = int((wt(6, 'two') - .2) * SR), int((le(6) + .3) * SR)
    g[a:b] = np.interp(np.arange(a, b), [a, a + .4 * SR, b - .4 * SR, b], [1, .45, .45, 1])
    m *= g[:, None] * .40

    mix = m + fx * .9
    if voice:
        v = load(voice)[:N]; vv = np.zeros((N, 2)); vv[:len(v)] = v
        # duck music under speech
        e = np.abs(vv[:, 0]); k = int(.05 * SR)
        envv = np.convolve(e, np.ones(k) / k, 'same'); duck = 1 - .80 * np.clip(envv / (envv.max() * .15 + 1e-9), 0, 1)
        duck = np.convolve(duck, np.ones(int(.15 * SR)) / int(.15 * SR), 'same')
        mix = m * duck[:, None] + fx * .7 * (.35 + .65 * duck[:, None]) + vv * 2.4
    # gentle fade at the very end so the loop restarts cleanly
    n_end = int(D * SR); mix = mix[:n_end]
    f = int(.25 * SR); mix[-f:] *= np.linspace(1, .6, f)[:, None]
    mix[:int(.01 * SR)] *= np.linspace(0, 1, int(.01 * SR))[:, None]
    pk = np.abs(mix).max(); mix = mix / pk * .89
    import wave
    with wave.open(out, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
    print('wrote', out, len(mix) / SR, 's, music offset', round(off, 2))


if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
