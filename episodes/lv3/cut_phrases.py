"""Cut phrases out of the approved LV3 narration take (no new paid audio), on real silence found in the audio.
Each phrase is an exact substring of the take's text. The cut points sit inside the silent run nearest the
phrase's first and last letters (alignment times on Eleven v4 can drift ~0.1-0.5 s, so they only point the search).
Usage: python3 episodes/lv3/cut_phrases.py OUT_DIR  (writes p0.wav, p1.wav, ... at 48 kHz mono, and a report)"""
import json, os, sys, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
META = os.path.join(ROOT, 'jobs/lv3-narration-v4/audio/narration-metadata.json')
SR = 48000


def load():
    meta = json.load(open(META)); al = meta['alignment']
    wavp = os.path.join(os.path.dirname(META), 'narration.wav')
    with wave.open(wavp) as w:
        r = w.getframerate(); raw = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32) / 32768
        if w.getnchannels() == 2: raw = raw.reshape(-1, 2).mean(1)
    return ''.join(al['characters']), al['character_start_times_seconds'], al['character_end_times_seconds'], raw, r


def cut(phrase, text, st, en, raw, r, occurrence=0):
    k = -1
    for _ in range(occurrence + 1): k = text.find(phrase, k + 1)
    assert k >= 0, f'not in take: {phrase[:40]}'
    e = k + len(phrase) - 1
    while not text[e].isalnum(): e -= 1
    hop = int(.005 * r); env = np.sqrt(np.convolve(raw ** 2, np.ones(hop) / hop, 'same')[::hop]); db = 20 * np.log10(env + 1e-9)
    thr = np.percentile(db[db > -80], 90) - 40; quiet = db < thr

    def runs(t0, t1):
        f0, f1 = max(0, int(t0 / .005)), min(len(quiet), int(t1 / .005)); out = []; s = None
        for f in range(f0, f1 + 1):
            q = f < f1 and quiet[f]
            if q and s is None: s = f
            if not q and s is not None:
                if f - s >= 8: out.append((s * .005, f * .005))      # >= 40 ms of silence
                s = None
        return out
    # start: the silent run closest before the first letter's onset (search -0.7 .. +0.25 s)
    a = runs(st[k] - .7, st[k] + .25); assert a, f'no silence before: {phrase[:30]}'
    s0, s1 = min(a, key=lambda g: abs(g[1] - (st[k] + .08)))
    t_in = max(s0, s1 - .06)
    # end: the silent run closest after the last letter (search -0.25 .. +0.9 s)
    b = runs(en[e] - .25, en[e] + .9); assert b, f'no silence after: {phrase[-30:]}'
    e0, e1 = min(b, key=lambda g: abs(g[0] - en[e]))
    t_out = min(e1, e0 + .08)
    seg = raw[int(t_in * r):int(t_out * r)].copy()
    if r != SR: seg = np.interp(np.arange(int(len(seg) * SR / r)) * r / SR, np.arange(len(seg)), seg).astype(np.float32)
    f = int(.01 * SR); seg[:f] *= np.linspace(0, 1, f); seg[-f:] *= np.linspace(1, 0, f)
    edge = lambda x: 20 * np.log10(np.abs(x).max() + 1e-9)
    return seg, dict(phrase=phrase, t_in=round(t_in, 3), t_out=round(t_out, 3), dur=round(len(seg) / SR, 3),
                     head_db=float(round(edge(seg[:int(.025 * SR)]), 1)), tail_db=float(round(edge(seg[-int(.025 * SR):]), 1)))


if __name__ == '__main__':
    import soundfile as sf
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    phrases = json.load(open(os.path.join(out, 'phrases.json')))
    text, st, en, raw, r = load(); rep = []
    for i, p in enumerate(phrases):
        seg, info = cut(p['text'], text, st, en, raw, r, p.get('occurrence', 0))
        sf.write(os.path.join(out, f'p{i}.wav'), seg, SR, subtype='PCM_24'); rep.append(info); print(info)
    json.dump(rep, open(os.path.join(out, 'cuts.json'), 'w'), indent=1)
