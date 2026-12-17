"""Sound for LV3 launch Short C: the five approved narration pieces (cut, not re-voiced) + an original score from the
LV3 v3.4 engine, mixed like the long video (voice_fx, ducked bed with a mid dip), then -14 LUFS / <= -1 dBTP.
Moods: CURIOUS pulse under the real flash -> CURIOUS drive through the crater photos -> a sting and silence before
"By how much?" -> MYSTERY through the dive to one atom -> BITTERSWEET over the 300 flashes, held at level for the loop.
Usage: PYTHONPATH=scripts python3 episodes/lv3/mix_shortC.py"""
import os, sys, json, subprocess, importlib.util
import numpy as np, soundfile as sf, scipy.signal as ss, pyloudnorm as pyln
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, HERE)
spec = importlib.util.spec_from_file_location('score_v34', os.path.join(HERE, 'score_v34.py'))
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
from longform.sound import voice_fx, duck_bed, Synth
SPEC = json.load(open(os.path.join(HERE, 'spec4.json'))); SND = SPEC['sound']
OUT = os.path.join(ROOT, 'out', 'shortC'); SR = S.SR
CUTS = json.load(open(os.path.join(OUT, 'cuts.json')))
STARTS = [0.0, 7.05, 12.55, 17.95]          # v1.1: 0.25 s less silence before "By how much?"
D = round(STARTS[-1] + CUTS[-1]['dur'] + .5, 2)
S.TOTAL = D; S._speaking = lambda t: False


def score():
    S.SYN.append(('boom', 0.0, 1.4, dict(lvl=.5)))                        # the real flash lands on frame 0
    S.curious(0.0, STARTS[1] - .1, bpm=100, prog=S.CUR, motif_every=4, lvl=.85)
    S.curious(STARTS[1] - .1, STARTS[2] - .5, bpm=104, prog=S.CUR_DRIVE, drive=True, motif_every=0, lvl=.9)
    S.hit(STARTS[2] - .3, .55, .6)                                        # v1.1: a sting under the gap, no dead silence
    S.mystery(STARTS[2] - .05, STARTS[3] - .3, lvl=.9, theme=True)
    S.SYN.append(('swell', STARTS[3] - 1.6, STARTS[3] - .05, dict(lvl=.9)))
    S.bitter(STARTS[3] - .4, D + 1.6, lvl=.9, theme=True)


def main():
    score(); mid = os.path.join(OUT, 'score.mid'); S.write_midi(mid); raw = os.path.join(OUT, 'score.raw.wav')
    subprocess.run(['fluidsynth', '-ni', '-q', '-g', '0.45', '-r', str(SR), '-o', 'synth.reverb.room-size=0.82', '-o', 'synth.reverb.width=1.0',
                    '-o', 'synth.reverb.level=0.75', '-o', 'synth.chorus.active=0', '-o', 'synth.polyphony=512', '-F', raw, S.SF2, mid], check=True)
    x, _ = sf.read(raw, dtype='float32'); N = int(D * SR); x = np.pad(x, ((0, max(0, N - len(x))), (0, 0)))[:N]
    syn = S.synth_layers(N, skip=('pulse', 'swell')); mod = S.synth_layers(N, only=('pulse', 'swell'))
    h = S.ir(); wet = np.stack([ss.fftconvolve(x[:, k], h[:, k])[:N] for k in range(2)], 1)
    y = x + .22 * wet + syn * .16 + mod * .44
    hits = [(a, b) for k, a, b, P in S.SYN if k == 'boom']; g = np.ones(N, np.float32); mono = y.mean(1)
    for a, b, mood in S.CUES:
        i0, i1 = int(a * SR), min(N, int(b * SR))
        if i1 - i0 < SR // 4: continue
        mask = np.ones(i1 - i0, bool)
        for ha, hb in hits:
            ja, jb = max(i0, int(ha * SR)), min(i1, int((ha + 1.5) * SR))
            if jb > ja: mask[ja - i0:jb - i0] = False
        seg = mono[i0:i1][mask] if mask.sum() > SR // 8 else mono[i0:i1]
        g[i0:i1] = 10 ** (np.clip(S.TARGET[mood] - 20 * np.log10(np.sqrt((seg ** 2).mean()) + 1e-9), -30, 24) / 20)
    for ha, hb in hits:
        ja = int(ha * SR); g[ja:int(hb * SR)] = np.minimum(g[ja:int(hb * SR)], g[max(0, ja - SR // 2)])
    for sa, sb in S.SUCK: g[int(sa * SR):int(sb * SR)] *= .06
    j0 = int((STARTS[2] - .35) * SR); j1 = int((STARTS[2] + .05) * SR)
    if 'shortC' in OUT: g[j0:j1] *= .45                                 # a dip, not silence
    k = int(.12 * SR); g = np.convolve(g, np.ones(k) / k, mode='same').astype(np.float32); g[:k] = g[k]
    music = y * g[:, None]
    meter = pyln.Meter(SR); music *= 10 ** ((-16.0 - meter.integrated_loudness(music)) / 20)     # same reference as LV3's score
    # voice: the approved pieces at their places, the LV3 voice chain
    v = np.zeros(N, np.float32)
    for i, t0 in enumerate(STARTS):
        p, _ = sf.read(os.path.join(OUT, f'p{i}.wav'), dtype='float32'); j = int(t0 * SR); v[j:j + len(p)] += p[:N - j]
    v *= SND.get('voice_peak', .5) / np.abs(v).max()
    pk = np.abs(v).max(); v = voice_fx(v, SR, SND['voice_fx']).astype(np.float32); v *= pk / np.abs(v).max()
    bed, _ = duck_bed(music, v, dict(SND['duck'], bed_db=-9.0), SR)          # a Short carries more music than the long video
    fx = Synth(5, SR); e = np.zeros((N, 2), np.float32)
    w = fx.whoosh(1.4, .7); j = int((STARTS[2] + .2) * SR); e[j:j + len(w)] += w[:N - j] * 10 ** (-13 / 20)   # the dive
    mix = np.stack([v, v], 1) + bed + e
    mix *= 10 ** ((-14.0 - meter.integrated_loudness(mix)) / 20); mix = np.tanh(mix * 1.05) / 1.05
    mix *= 10 ** ((-14.0 - meter.integrated_loudness(mix)) / 20)
    up = ss.resample_poly(mix, 4, 1, axis=0); tp = 20 * np.log10(np.abs(up).max() + 1e-12)
    if tp > -2.0: mix *= 10 ** ((-2.0 - tp) / 20)              # AAC adds ~1 dB of overshoot
    sf.write(os.path.join(OUT, 'mix.wav'), mix.astype(np.float32), SR, subtype='PCM_24')
    # voice over music, through a 350 Hz - 7 kHz "phone speaker" filter, where the voice speaks
    b, a = ss.butter(2, [350 / (SR / 2), 7000 / (SR / 2)], 'band')
    vf = ss.lfilter(b, a, v); mf = ss.lfilter(b, a, bed.mean(1)); win = int(.4 * SR); ratios = []
    for j in range(0, N - win, win):
        vv = np.sqrt((vf[j:j + win] ** 2).mean()); mm = np.sqrt((mf[j:j + win] ** 2).mean())
        if vv > 1e-3: ratios.append(20 * np.log10(vv / (mm + 1e-9)))
    up = ss.resample_poly(mix, 4, 1, axis=0)
    print('mix', round(D, 2), 's  LUFS', round(meter.integrated_loudness(mix), 2), ' TP', round(20 * np.log10(np.abs(up).max()), 2),
          ' voice-over-music (speaker) median', round(float(np.median(ratios)), 1), 'dB, 10th pct', round(float(np.percentile(ratios, 10)), 1))


if __name__ == '__main__':
    main()
