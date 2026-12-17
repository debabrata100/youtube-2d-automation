"""Score + sound effects for LV3 launch Short A ("Our Moon Was Born Like This"), 22 s, no narration.
Reuses the LV3 v3.4 score engine (FluidSynth + FluidR3_GM orchestra, synthesized heartbeat, Shepard riser, swell, boom):
ANXIOUS while Theia closes in -> the HIT -> DANGER while the worlds melt and spray -> MYSTERY as the ring wraps and the
clump gathers -> RELIEF (the Moon theme in major) at "OUR MOON" -> BITTERSWEET to the end ("it's been leaving us"),
held at full level so the loop back to the heartbeat is seamless. Effects: a riser into the hit, the impact, two whooshes.
Usage: PYTHONPATH=scripts python3 episodes/lv3/score_shortA.py out/shortA/mix.wav"""
import os, sys, subprocess, importlib.util
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, HERE)
spec = importlib.util.spec_from_file_location('score_v34', os.path.join(HERE, 'score_v34.py'))
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
from longform.sound import Synth

D, T_HIT, T_MOON, T_END = 22.0, 3.4, 14.5, 19.9
S.TOTAL = D
S._speaking = lambda t: False
S.TARGET.update(mystery=-22, bitter=-21, relief=-20, anxious=-21)   # no voice to make room for: no quiet stretches


def score():
    S.SYN.append(('boom', 0.0, 1.6, dict(lvl=.5)))                     # a hit on frame 0
    S.anxious(0.0, T_HIT - .05, bpm0=84, bpm1=128, lvl=1.0)
    S.SYN.append(('swell', T_HIT - 1.7, T_HIT, dict(lvl=1.0)))
    S.hit(T_HIT, 1.0, 3.5)
    S.danger(T_HIT + 1.2, 9.6, bpm=126, lvl=1.0, choir=True, build=False)
    S.mystery(9.4, T_MOON - .05, lvl=.9, theme=True)
    S.SYN.append(('swell', T_MOON - 1.7, T_MOON, dict(lvl=1.0))); S.SYN.append(('boom', T_MOON, T_MOON + 2.0, dict(lvl=.55)))
    S.relief(T_MOON - .05, T_END + .1, bpm=64, prog=S.REL, lvl=1.0, theme=True, choir=True)
    S.bitter(T_END - .1, D + 1.6, lvl=.9, theme=True)                   # still playing at the cut: the loop restarts on the heartbeat


def main(out):
    import soundfile as sf, scipy.signal as ss, pyloudnorm as pyln
    SR = S.SR
    score(); mid = out.replace('.wav', '.mid'); S.write_midi(mid)
    raw = out.replace('.wav', '.raw.wav')
    subprocess.run(['fluidsynth', '-ni', '-q', '-g', '0.45', '-r', str(SR), '-o', 'synth.reverb.room-size=0.82', '-o', 'synth.reverb.width=1.0',
                    '-o', 'synth.reverb.level=0.75', '-o', 'synth.chorus.active=0', '-o', 'synth.polyphony=512', '-F', raw, S.SF2, mid], check=True)
    x, sr = sf.read(raw, dtype='float32'); assert sr == SR
    N = int(D * SR); x = np.pad(x, ((0, max(0, N - len(x))), (0, 0)))[:N]
    syn = S.synth_layers(N, skip=('pulse', 'swell')); mod = S.synth_layers(N, only=('pulse', 'swell'))
    h = S.ir(); wet = np.stack([ss.fftconvolve(x[:, k], h[:, k])[:N] for k in range(2)], 1)
    y = x + .22 * wet + syn * .16 + mod * .45
    # level automation per mood (same targets as LV3), hits measured out
    hits = [(a, b) for k, a, b, P in S.SYN if k == 'boom']
    g = np.ones(N, np.float32); mono = y.mean(1)
    for a, b, mood in S.CUES:
        i0, i1 = int(a * SR), min(N, int(b * SR))
        if i1 - i0 < SR // 4: continue
        mask = np.ones(i1 - i0, bool)
        for ha, hb in hits:
            ja, jb = max(i0, int(ha * SR)), min(i1, int((ha + 1.5) * SR))
            if jb > ja: mask[ja - i0:jb - i0] = False
        seg = mono[i0:i1][mask] if mask.sum() > SR // 8 else mono[i0:i1]
        lv = 20 * np.log10(np.sqrt((seg ** 2).mean()) + 1e-9)
        g[i0:i1] = 10 ** (np.clip(S.TARGET[mood] - lv, -30, 24) / 20)
    for ha, hb in hits:
        ja = int(ha * SR); g[ja:int(hb * SR)] = np.minimum(g[ja:int(hb * SR)], g[max(0, ja - SR // 2)])
    k = int(.12 * SR); g = np.convolve(g, np.ones(k) / k, mode='same').astype(np.float32); g[:k] = g[k]
    y = y * g[:, None]
    # sound effects (no narration: these carry the physical moments)
    fx = Synth(11, SR); e = np.zeros_like(y)

    def put(sig, t, gain_db):
        i = int(t * SR); n = min(len(sig), N - i); e[i:i + n] += sig[:n] * 10 ** (gain_db / 20)
    put(fx.riser(2.6), T_HIT - 2.6, -9)
    put(fx.impact(3.2), T_HIT, -2)
    put(fx.whoosh(1.4, .45), 6.7, -10)
    put(fx.whoosh(1.6, .6), 12.1, -12)
    put(fx.impact(2.0) * .5, T_MOON, -10)
    y = y + e
    meter = pyln.Meter(SR); lu = meter.integrated_loudness(y); y *= 10 ** ((-14.0 - lu) / 20)
    y = np.tanh(y * 1.05) / 1.05
    # true peak <= -1 dBTP (4x oversampled check, then a plain gain if needed)
    up = ss.resample_poly(y, 4, 1, axis=0); tp = 20 * np.log10(np.abs(up).max() + 1e-12)
    if tp > -1.2: y *= 10 ** ((-1.2 - tp) / 20)
    sf.write(out, y.astype(np.float32), SR, subtype='PCM_24')
    up = ss.resample_poly(y, 4, 1, axis=0)
    print('mix', out, 'LUFS', round(meter.integrated_loudness(y), 2), 'TP', round(20 * np.log10(np.abs(up).max()), 2), 'notes', len(S.EV))


if __name__ == '__main__':
    main(sys.argv[1])
