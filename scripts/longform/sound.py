"""Sound build: narration laid out line by line, a music bed from library tracks anchored to story moments, ducking,
music-only breaths, silences, ambience and sound effects; writes the mix (WAV) and the timing JSON the picture uses.

  python3 scripts/longform/build.py sound SPEC NARRATION_META.json MIX.wav TIMING.json
  env VOICE_OUT=voice.wav writes the voice-only stem on the same timeline (for cutting Shorts); BED_OUT=bed.wav the rest

The paid narration is one continuous take with per-character alignment (ElevenLabs metadata). Each script line is
found in the take and cut out, then the planned pauses are re-inserted, so every anchor re-fits to the real voice.

Spec "sound" section (episodes/lv1/spec.json has a full example):
  sr, lead (silence before line 0), voice_peak, title (anchor; the title hit)
  tracks {key: file}               music {xfade, cues [{track, from, to, gain, anchor: [track_time, story_anchor]}]}
  voice_fx {hp, mud, presence, air, comp} (see voice_fx)
  duck {bed_db, floor, knee, power, window, mid_dip_db}      breaths {marks, gain, ramp, after, before}
  silences [{from, to, floor, ease_in, swell}]    end_fade {seconds, power}
  ambience {file, offset, dur, beds [{from, to, gain}]}
  samples {name: {file, dur, offset, fade: [in, out]}}
  sfx [steps run in order]: {sfx|sample, args, at (anchor or list), gain, until}
                            {marks: {mark: [{sfx|sample, args, rel: start|end, off, gain, repeat: [n, every]}]}}
                            {pulse: {sfx, args, from, to, every, gain, ramp: [db, seconds], second: {sfx, args, delay, gain}}}
                            {plugin: name}  -> plugins.<name>(ctx) for story-specific sound (ctx: see SoundCtx)
Synthesised effects (whoosh, impact, riser, tick, thump) share one seeded random generator, so a mix is repeatable.
"""
import os, sys, json, wave, subprocess, numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from longform.timeline import Timeline
from longform.film import rpath, load_module

SR = 48000
VR = 24000      # narration sample rate after cutting (the take is resampled per line)


# ------------------------------------------------------------------ audio I/O
def load(path, dur=None, offset=0.0, sr=SR):
    cmd = ['ffmpeg', '-v', 'error', '-ss', str(offset), '-i', path] + (['-t', str(dur)] if dur else []) + ['-ac', '2', '-ar', str(sr), '-f', 'f32le', '-']
    return np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, np.float32).reshape(-1, 2).copy()


def write_wav(path, x, sr=SR):
    with wave.open(path, 'wb') as w:
        ch = 1 if x.ndim == 1 else x.shape[1]
        w.setnchannels(ch); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())


def _biquad(kind, f0, sr, db=0.0, q=0.707):
    """RBJ cookbook biquad (b, a): 'hp', 'peak', 'hshelf'."""
    A = 10 ** (db / 40); w = 2 * np.pi * f0 / sr; cw, sw = np.cos(w), np.sin(w); al = sw / (2 * q)
    if kind == 'hp':
        b = [(1 + cw) / 2, -(1 + cw), (1 + cw) / 2]; a = [1 + al, -2 * cw, 1 - al]
    elif kind == 'peak':
        b = [1 + al * A, -2 * cw, 1 - al * A]; a = [1 + al / A, -2 * cw, 1 - al / A]
    else:   # high shelf, slope 1
        sa = 2 * np.sqrt(A) * al
        b = [A * ((A + 1) + (A - 1) * cw + sa), -2 * A * ((A - 1) + (A + 1) * cw), A * ((A + 1) + (A - 1) * cw - sa)]
        a = [(A + 1) - (A - 1) * cw + sa, 2 * ((A - 1) - (A + 1) * cw), (A + 1) - (A - 1) * cw - sa]
    return np.array(b) / a[0], np.array(a) / a[0]


def voice_fx(x, sr, F):
    """Make the narration carry on small speakers: cut rumble and mud, lift presence (2-4 kHz, where words are
    understood), then gently compress so quiet syllables aren't buried. F = {hp, mud: [f, dB, Q], presence: [f, dB, Q],
    air: [f, dB], comp: {thr_db, ratio, window}}"""
    from scipy.signal import lfilter
    y = x.astype(np.float64)
    if F.get('hp'): y = lfilter(*_biquad('hp', F['hp'], sr), y)
    for k in ('mud', 'presence'):
        if F.get(k): f, db, q = F[k]; y = lfilter(*_biquad('peak', f, sr, db, q), y)
    if F.get('air'): y = lfilter(*_biquad('hshelf', F['air'][0], sr, F['air'][1]), y)
    c = F.get('comp')
    if c:
        w = int(c.get('window', .012) * sr); env = np.sqrt(np.convolve(y * y, np.ones(w) / w, 'same')) + 1e-9
        thr = np.abs(y).max() * 10 ** (c['thr_db'] / 20)
        y *= np.minimum(1.0, (env / thr) ** (1 / c['ratio'] - 1))
    return y.astype(np.float32)


def duck_bed(m, voice, D, sr=SR):
    """Music bed level, ducked under the voice; with mid_dip_db the music's 0.4-5 kHz is also carved out while
    the voice speaks, so words stay clear on phone and laptop speakers. Returns (bed, duck curve)."""
    win = int(D.get('window', .3) * sr)
    env = np.convolve(np.abs(voice), np.ones(win) / win, 'same')
    fl = D.get('floor', .32); duck = fl + (1 - fl) / (1 + (env / D.get('knee', .02)) ** D.get('power', 1.3))
    m = m * (10 ** (D.get('bed_db', -7) / 20) * duck[:, None])
    if D.get('mid_dip_db'):
        from scipy.signal import butter, sosfiltfilt
        mid = sosfiltfilt(butter(2, [400, 5000], 'bandpass', fs=sr, output='sos'), m, axis=0).astype(np.float32)
        m += mid * (10 ** (D['mid_dip_db'] / 20) - 1) * np.clip((1 - duck) / (1 - fl), 0, 1)[:, None]
    return m.astype(np.float32), duck


def place(buf, clip, at, gain_db, sr=SR):
    i = int(at * sr); j = min(len(buf), i + len(clip))
    if i < len(buf): buf[i:j] += clip[:j - i] * 10 ** (gain_db / 20)


def fade(y, fi=.02, fo=.3, sr=SR):
    a, b = int(fi * sr), int(fo * sr); y = y.copy(); y[:a] *= np.linspace(0, 1, a)[:, None]; y[-b:] *= np.linspace(1, 0, b)[:, None]; return y


# ------------------------------------------------------------------ synthesised effects (seeded)
class Synth:
    def __init__(self, seed=7, sr=SR): self.rng = np.random.default_rng(seed); self.sr = sr

    def lowpass(self, x, fc):
        X = np.fft.rfft(x, axis=0); f = np.fft.rfftfreq(len(x), 1 / self.sr); g = 1 / (1 + (f / fc) ** 4)
        X *= g[:, None] if X.ndim == 2 else g; return np.fft.irfft(X, n=len(x), axis=0)

    def band(self, x, lo, hi):
        X = np.fft.rfft(x, axis=0); f = np.fft.rfftfreq(len(x), 1 / self.sr); X *= ((f > lo) & (f < hi))[:, None]; return np.fft.irfft(X, n=len(x), axis=0)

    def whoosh(self, d=1.1, peak=.55):
        n = int(d * self.sr); t = np.arange(n) / self.sr
        env = np.interp(t, [0, d * peak, d], [0, 1, 0]) ** 1.6
        noise = self.rng.standard_normal((n, 2)).astype(np.float32)
        lo = self.band(noise, 200, 1200); hi = self.band(noise, 1200, 6000)
        mixw = np.interp(t, [0, d * peak, d], [0.2, 1.0, 0.3])[:, None]
        pan = np.stack([np.interp(t, [0, d], [0.3, 1.0]), np.interp(t, [0, d], [1.0, 0.3])], 1)
        return (lo * (1 - mixw) + hi * mixw) * env[:, None] * pan * 0.5

    def impact(self, d=2.6):
        n = int(d * self.sr); t = np.arange(n) / self.sr
        f = 52 * np.exp(-t * 0.6) + 28
        sub = np.sin(2 * np.pi * np.cumsum(f) / self.sr) * np.exp(-t * 1.6)
        burst = self.lowpass(self.rng.standard_normal(n).astype(np.float32), 900) * np.exp(-t * 9) * 0.8
        body = self.lowpass(self.rng.standard_normal(n).astype(np.float32), 300) * np.exp(-t * 2.5) * 0.6
        y = (sub * 0.9 + burst + body); return np.stack([y, y], 1) * 0.8

    def riser(self, d=2.8):
        n = int(d * self.sr); t = np.arange(n) / self.sr
        noise = self.rng.standard_normal((n, 2)).astype(np.float32)
        parts = [self.band(noise, lo, hi) * np.interp(t, [0, d * a, d], [0, 0, 1])[:, None] for lo, hi, a in
                 [(200, 800, 0.0), (800, 2500, 0.3), (2500, 7000, 0.6)]]
        tone = np.sin(2 * np.pi * np.cumsum(np.interp(t, [0, d], [180, 720])) / self.sr)
        y = sum(parts) * 0.35 + np.stack([tone, tone], 1) * 0.12 * (t / d)[:, None]
        return y * (t / d)[:, None] ** 1.8

    def tick(self):
        n = int(0.08 * self.sr); t = np.arange(n) / self.sr
        y = np.sin(2 * np.pi * 1800 * t) * np.exp(-t * 60) * 0.3; return np.stack([y, y], 1)

    # --- the two clocks of long video 2: YOU (warm, wooden) and EARTH (bright, glassy), and Earth's clock racing
    def tock(self, d=.35):
        """YOU clock: a warm wooden tock (two damped partials over a soft low body)."""
        n = int(d * self.sr); t = np.arange(n) / self.sr
        y = (np.sin(2 * np.pi * 950 * t) * np.exp(-t * 55) * 0.35 + np.sin(2 * np.pi * 2380 * t) * np.exp(-t * 90) * 0.18
             + np.sin(2 * np.pi * 140 * t) * np.exp(-t * 22) * 0.5)
        y += self.band(self.rng.standard_normal((n, 1)).astype(np.float32), 1500, 6000)[:, 0] * np.exp(-t * 300) * 0.2
        return np.stack([y, y], 1)

    def glass(self, d=.18, pan=0.0):
        """EARTH clock: a bright glassy tick (inharmonic partials, very short)."""
        n = int(d * self.sr); t = np.arange(n) / self.sr
        y = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * k) for f, a, k in [(3150, .3, 70), (5120, .18, 110), (7890, .08, 160)])
        y += self.band(self.rng.standard_normal((n, 1)).astype(np.float32), 4000, 12000)[:, 0] * np.exp(-t * 400) * 0.15
        return np.stack([y * (1 - pan * .5), y * (1 + pan * .5)], 1)

    def race(self, d=4.0, r0=2.0, r1=120.0, settle=0.0):
        """Earth's clock racing: glass ticks whose rate climbs exponentially from r0 to r1 per second until they blur into
        a whirr, under a rising airy rush. settle > 0 slows back down over the last `settle` seconds (landing on a number)."""
        n = int(d * self.sr); out = np.zeros((n, 2), np.float32); g = self.glass()
        tt = 0.0; k = 0
        while tt < d:
            u = tt / d
            if settle and tt > d - settle: u = (d - settle) / d * (1 - (tt - (d - settle)) / settle) ** 2
            rate = r0 * (r1 / r0) ** u
            i = int(tt * self.sr); j = min(n, i + len(g)); amp = 0.5 + 0.5 * min(1, 8 / rate)
            out[i:j] += g[:j - i] * amp * (1 if k % 2 == 0 else 0.8); tt += 1 / rate; k += 1
        t = np.arange(n) / self.sr
        rush = self.band(self.rng.standard_normal((n, 2)).astype(np.float32), 800, 9000) * (t / d)[:, None] ** 2 * 0.25
        if settle: rush *= np.clip((d - t) / settle, 0, 1)[:, None]
        return out + rush

    def thump(self, f0=55, d=.25):
        n = int(d * self.sr); tt = np.arange(n) / self.sr
        y = np.sin(2 * np.pi * f0 * tt * (1 - .3 * tt / d)) * np.exp(-tt * 18); return np.stack([y, y], 1)


# ------------------------------------------------------------------ narration
def cut_take(meta_path, lines, pre=0.04, post=0.12):
    """Find each script line in the paid take (character alignment), cut it out, resample to VR. Returns (clips, cofs)."""
    meta = json.load(open(meta_path)); al = meta['alignment']
    wavp = meta.get('audioPath') or os.path.join(os.path.dirname(meta_path), 'narration.wav')
    text = ''.join(al['characters']); st, en = al['character_start_times_seconds'], al['character_end_times_seconds']
    with wave.open(wavp) as w:
        r = w.getframerate(); raw = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32) / 32768
        if w.getnchannels() == 2: raw = raw.reshape(-1, 2).mean(1)
    spans, pos = [], 0
    for ln in lines:
        txt = ln['text']; k = text.find(txt[:25], pos); assert k >= 0, f'line not found in take: {txt[:40]}'
        e = k + len(txt) - 1; pos = e
        spans.append((k, e))
    # The alignment is not the audio: Eleven v4 gives a sentence's final '.' the whole pause that follows it, so
    # en[e] lands on the next line's first sound, and onsets run ~0.1 s late. Cutting on it puts the start of each
    # next line at the end of this one (heard twice) and keeps the take's own pause on top of the planned one.
    # So every cut is placed in the real silence between lines, found in the audio itself.
    hop = int(.01 * r); env = np.sqrt(np.convolve(raw ** 2, np.ones(hop) / hop, 'same')[::hop]); db = 20 * np.log10(env + 1e-9)
    loud = db > (np.percentile(db[db > -80], 90) - 38)               # speech frames, relative to this take's level

    def gap(t0, t1):
        """Longest silent run in [t0, t1] (s): returns (speech end, next speech start) in seconds, or None."""
        f0, f1 = max(0, int(t0 * 100)), min(len(loud), int(t1 * 100)); best, run = None, None
        for f in range(f0, f1):
            if not loud[f]: run = f if run is None else run
            if (loud[f] or f == f1 - 1) and run is not None:
                stop = f if loud[f] else f + 1
                if stop - run >= 6 and (best is None or stop - run > best[1] - best[0]): best = (run, stop)
                run = None
        return None if best is None else (best[0] / 100, best[1] / 100)

    def last_letter(k, e):
        while e > k and not text[e].isalnum(): e -= 1
        return e
    total = len(raw) / r; cuts = []
    for i, (k, e) in enumerate(spans):
        le = last_letter(k, e)
        nxt = st[spans[i + 1][0]] if i + 1 < len(spans) else total
        g = gap(st[le] + .03, nxt + .25)                               # silence after the last word, before the next line
        if g is None: g = gap(st[le] - .8, nxt + .25)                   # the alignment can drift late (up to ~0.5 s in a long
                                                                        # take): look back; the line break is the longest pause
        if g is None: g = (en[le], en[le])                              # run-on: fall back to the alignment
        cuts.append(g)
    # A long take's alignment can drift by a whole phrase (seen in the video 34 Hindi take, lines 32-46: up to 3 s),
    # and then every cut lands inside a sentence. CUT_OVERRIDES names a JSON file {line index: [speech end, next
    # speech start]} of cuts checked by hand against the take's real pauses (scripts/longform/resegment.py).
    ov = os.environ.get('CUT_OVERRIDES')
    if ov:
        for key, v in json.load(open(ov)).items(): cuts[int(key)] = (float(v[0]), float(v[1]))
    if os.environ.get('CUT_DEBUG'): json.dump([list(map(float, g)) for g in cuts], open(os.environ['CUT_DEBUG'], 'w'))
    out, cofs = [], []
    for i, (k, e) in enumerate(spans):
        if i == 0:
            g0 = gap(max(0, st[k] - 1.0), st[k] + .3); start = g0[1] if g0 else st[k]
        else:
            start = cuts[i - 1][1]
        a = max(0, start - pre, cuts[i - 1][0] + .02 if i else 0)       # never reach back into the previous line
        b = min(cuts[i][0] + post, cuts[i][1] - .02)                     # a short natural tail, never into the next line
        on = max(start, a)                                              # the line's real first sound in the audio
        shift = (st[k] - a) - (on - a + pre) if st[k] - on > .1 else 0.0  # alignment running late: re-anchor the line to it
        cofs.append([round(max(0.0, st[j] - a - shift), 3) for j in range(k, e + 1)])
        c = raw[int(a * r):int(b * r)].copy()
        nf = min(len(c), int(.015 * r)); c[:nf] *= np.linspace(0, 1, nf); c[len(c) - nf:] *= np.linspace(1, 0, nf)
        out.append(np.interp(np.arange(0, len(c), r / VR), np.arange(len(c)), c).astype(np.float32))
    return out, cofs


class SoundCtx:
    """What a sound plug-in gets: the timeline, the buffers and the helpers."""
    def __init__(self, tl, sfx, music, synth, samples, sr):
        self.tl, self.at, self.sfx, self.music, self.synth, self.samples, self.sr = tl, tl.at, sfx, music, synth, samples, sr
        self.load, self.place, self.fade = load, place, fade


def build(spec_path, meta_path, out_wav, out_timing, dub=None):
    """dub (scripts/longform/dub.py): {T, total, voice} = a fixed published timeline (music, effects, marks follow it)
    and a ready voice track at sr (e.g. another language placed line by line); the take is then not cut here."""
    S = json.load(open(spec_path)); C = S['sound']; lines = S['lines']
    sr = C.get('sr', SR)
    if dub is None:
        # 1. voice: per-line clips with the planned pauses
        clips, cofs = cut_take(meta_path, lines)
        t = C.get('lead', 0.4); T = []
        for i, (ln, c) in enumerate(zip(lines, clips)):
            d = len(c) / VR; T.append(dict(i=i, sec=ln['section'], mark=ln.get('mark'), start=round(t, 3), end=round(t + d, 3), cofs=cofs[i])); t += d + ln.get('pause', 0.0)
        total = t; N = int(total * sr)
        voice = np.zeros(N, np.float32)
        for c, x in zip(clips, T):
            up = np.interp(np.arange(0, len(c), VR / sr), np.arange(len(c)), c).astype(np.float32)
            i = int(x['start'] * sr); voice[i:i + len(up)] += up[:N - i]
    else:
        T = [dict(x) for x in dub['T']]; total = dub['total']; N = int(total * sr)
        voice = np.zeros(N, np.float32); vv = dub['voice'][:N]; voice[:len(vv)] = vv
    if C.get('voice_fx'): voice = voice_fx(voice, sr, C['voice_fx'])
    voice = voice / np.abs(voice).max() * C.get('voice_peak', .5)
    v = np.stack([voice, voice], 1)
    starts = {}
    for x in T: starts.setdefault(x['sec'], x['start'])
    secs = list(starts); bounds = {s: (starts[s], starts[secs[k + 1]] if k + 1 < len(secs) else total) for k, s in enumerate(secs)}
    timing = dict(total=round(total, 3), title=0.0, lines=T, sections={s: [round(a, 2), round(b, 2)] for s, (a, b) in bounds.items()})
    tl = Timeline(dict(timing, sections=bounds, total=total), lines)
    title = tl.at(C['title']); tl.title = title
    at = tl.at
    tracks = {k: rpath(p) for k, p in C['tracks'].items()}

    # 2. music bed: cues crossfaded, each placed so a chosen moment of the track lands on a story moment
    m = np.zeros((N, 2), np.float32); MU = C['music']; XF = MU.get('xfade', 1.2)
    for k, q in enumerate(MU['cues']):
        a, b = at(q['from']), at(q['to'])
        tt = q['anchor'][0] - (at(q['anchor'][1]) - a)
        pre = XF if k else 0; a0 = max(0, a - pre)
        src0 = tt - pre; padn = int(max(0, -src0) * sr)
        seg = load(tracks[q['track']], (b - a0) + XF - max(0, -src0), max(0, src0)) * 10 ** (q.get('gain', 0) / 20)
        if padn: seg = np.concatenate([np.zeros((padn, 2), np.float32), seg])
        i = int(a0 * sr); seg = seg[:max(0, min(len(seg), N - i))].copy()
        if k:
            n = int(pre * sr); seg[:n] *= np.linspace(0, 1, n)[:, None]
        tail = int(XF * sr); end_i = int(b * sr) - i
        if end_i < len(seg): seg[end_i:end_i + tail] *= np.linspace(1, 0, len(seg[end_i:end_i + tail]))[:, None]; seg[end_i + tail:] = 0
        m[i:i + len(seg)] += seg
        print(f"cue {q['track']:5s} story {a:6.1f}-{b:6.1f}s  track from {tt:6.1f}s")
    for s in C.get('silences', []):       # a held silence, easing in and swelling back
        s0, s1 = int(at(s['from']) * sr), int(at(s['to']) * sr)
        gs = np.ones(N, np.float32); r0, r1 = int(s.get('ease_in', .25) * sr), int(s.get('swell', 1.6) * sr); fl = s.get('floor', .06)
        gs[s0 - r0:s0] = np.linspace(1, fl, r0); gs[s0:s1] = fl; gs[s1:s1 + r1] = np.linspace(fl, 1, r1) ** 2; m *= gs[:, None]
    D = C.get('duck', {})                 # music bed level + follow the voice down (and clear the voice's band)
    m, duck = duck_bed(m, voice, D, sr)
    B = C.get('breaths')                  # music-only breaths open up between lines
    if B:
        for x in T:
            if x['mark'] in B.get('marks', ['breath', 'end']) and x['i'] + 1 <= len(T):
                a = x['end'] + B.get('after', .15); b = T[x['i'] + 1]['start'] - B.get('before', .25) if x['i'] + 1 < len(T) else total
                g = np.ones(N, np.float32); ia, ib = int(a * sr), int(b * sr); r = int(B.get('ramp', .4) * sr); gg = B.get('gain', 1.6)
                g[ia:ib] = gg; g[ia:ia + r] = np.linspace(1, gg, r); g[ib - r:ib] = np.linspace(gg, 1, r); m *= g[:, None]
    E = C.get('end_fade')
    if E: m[int((total - E['seconds']) * sr):] *= np.linspace(1, 0, N - int((total - E['seconds']) * sr))[:, None] ** E.get('power', 1.5)

    # 3. ambience beds
    AM = C.get('ambience')
    if AM:
        src = load(rpath(AM['file']), AM['dur'], AM.get('offset', 0.0)); src /= np.abs(src).max() + 1e-9
        for bed in AM['beds']:
            a, b = at(bed['from']), at(bed['to']); n = int((b - a) * sr); y = np.resize(src, (n, 2)) * 10 ** (bed['gain'] / 20)
            f = min(int(1.5 * sr), n // 3); y[:f] *= np.linspace(0, 1, f)[:, None]; y[-f:] *= np.linspace(1, 0, f)[:, None]
            i = int(a * sr); m[i:i + n] += y[:N - i]

    # 4. sound effects
    sfx = np.zeros((N, 2), np.float32); syn = Synth(C.get('seed', 7), sr)
    samples = {}
    for name, d in C.get('samples', {}).items():
        y = load(rpath(d['file']), d.get('dur'), d.get('offset', 0.0))
        samples[name] = fade(y, *d['fade']) if 'fade' in d else y

    def make(ev):
        if 'sample' in ev: return samples[ev['sample']]
        return getattr(syn, ev['sfx'])(*ev.get('args', []))

    def put(ev, t0):
        n = ev.get('repeat', [1, 0])
        for j in range(n[0]):
            y = make(ev)
            if 'until' in ev: y = y[:int((at(ev['until']) - t0) * sr)]
            place(sfx, y, t0 + j * n[1], ev['gain'])

    plugins = load_module(rpath(S['plugins'])) if S.get('plugins') else None
    for step in C.get('sfx', []):
        if 'marks' in step:
            for x in T:
                for ev in step['marks'].get(x['mark'] or '', []):
                    put(ev, x['start' if ev.get('rel', 'start') == 'start' else 'end'] + ev.get('off', 0.0))
        elif 'pulse' in step:
            p = step['pulse']; h0, h1 = at(p['from']), at(p['to']); tb = h0; rdb, rs = p.get('ramp', [0, 1])
            while tb < h1:
                k_ = min(1, (tb - h0) / rs); place(sfx, make(p), tb, p['gain'] + rdb * k_)
                s2 = p.get('second')
                if s2: place(sfx, make(s2), tb + s2['delay'], s2['gain'] + rdb * k_)
                tb += p['every']
        elif 'plugin' in step:
            getattr(plugins, step['plugin'])(SoundCtx(tl, sfx, m, syn, samples, sr))
        else:
            for a in (step['at'] if isinstance(step['at'], list) else [step['at']]): put(step, at(a))

    mix = v + m + sfx
    if os.environ.get('VOICE_OUT'): write_wav(os.environ['VOICE_OUT'], v[:, 0], sr)
    if os.environ.get('BED_OUT'): write_wav(os.environ['BED_OUT'], np.clip(m + sfx, -1, 1), sr)   # music + effects, same scale as VOICE_OUT
    mix /= max(1.0, np.abs(mix).max() / .95)
    write_wav(out_wav, mix, sr)
    timing['title'] = round(title, 3)
    json.dump(timing, open(out_timing, 'w'), indent=1)
    print('total', round(total, 2), 's; sections', {s: (round(a, 1), round(b, 1)) for s, (a, b) in bounds.items()})


def loudness(path):
    """Integrated loudness (LUFS) and true peak (dBTP) via ffmpeg's EBU R128 meter."""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
    tail = r[r.rfind('Summary:'):]
    import re
    I = float(re.search(r'I:\s+(-?[\d.]+) LUFS', tail).group(1)); P = float(re.search(r'Peak:\s+(-?[\d.]+) dBFS', tail).group(1))
    return I, P


def build_short(spec_path, voice_wav, out_wav, timing=None):
    """A Short's mix from a long video's voice-only stem (VOICE_OUT of the long build): the spec's narration pieces,
    10 ms fades at each cut, music cues ducked under the voice, the very end softened for the loop, then hits.

    Spec "sound": {cues [{track, track_at | anchor [track_time, story_anchor], from, to, gain, fade_in, fade_out}],
                   duck {...}, end_soften [seconds, to_level], hits [{sample|file, offset, dur, at, gain}], plugin}"""
    from longform.timeline import Timeline, cut_from
    S = json.load(open(spec_path)); C = S['sound']
    if S.get('source'):                                   # narration cut from a long video's take
        src = json.load(open(rpath(S['source']['spec'])))
        stiming = json.load(open(timing or os.environ.get('LONGFORM_TIMING') or rpath(src['timing'])))
        tm, lines, plan = cut_from(stiming, src['lines'], S['source']['segments'])
    else:                                                 # its own take: the whole take placed at timing['lead']
        tm = json.load(open(timing or rpath(S['timing']))); lines = S['lines']
        with wave.open(voice_wav) as w: n = w.getnframes() / w.getframerate()
        plan = [dict(a=0.0, b=n, t0=tm.get('lead', 0.0))]
    tl = Timeline(tm, lines); at = tl.at; total = tm['total']; sr = SR
    with wave.open(voice_wav) as w:
        V = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32) / 32767; vr, ch = w.getframerate(), w.getnchannels()
    if ch > 1: V = V.reshape(-1, ch).mean(1)
    if vr != sr: V = np.interp(np.arange(int(len(V) * sr / vr)) * vr / sr, np.arange(len(V)), V).astype(np.float32)   # e.g. a 24 kHz take
    N = int(total * sr); v = np.zeros(N, np.float32)
    for p in plan:
        s = V[int(p['a'] * sr):int(p['b'] * sr)].copy(); f = int(.01 * sr); s[:f] *= np.linspace(0, 1, f); s[-f:] *= np.linspace(1, 0, f)
        i = int(p['t0'] * sr); v[i:i + len(s)] += s[:N - i]
    m = np.zeros((N, 2), np.float32)
    for q in C.get('cues', []):
        a, b = at(q['from']), at(q['to'])
        tt = q['track_at'] if 'track_at' in q else q['anchor'][0] - (at(q['anchor'][1]) - a)
        seg = load(rpath(q['track']), b - a, tt) * 10 ** (q.get('gain', 0) / 20); n = len(seg)
        if q.get('fade_in'): k = int(q['fade_in'] * sr); seg[:k] *= np.linspace(0, 1, k)[:, None]
        if q.get('fade_out'): k = int(q['fade_out'] * sr); seg[-k:] *= np.linspace(1, 0, k)[:, None]
        i = int(a * sr); m[i:i + n] += seg[:N - i]
    if C.get("voice_fx"):                 # the stem or own take is unprocessed; never set this when the long spec has voice_fx too
        pk = np.abs(v).max(); v = voice_fx(v, sr, C['voice_fx']); v *= pk / max(np.abs(v).max(), 1e-9)
    m, _ = duck_bed(m, v, C.get('duck', {}), sr)
    es = C.get('end_soften')
    if es: m[-int(es[0] * sr):] *= np.linspace(1, es[1], int(es[0] * sr))[:, None]
    for h in C.get('hits', []):
        x = load(rpath(h['file']), h['dur'], h.get('offset', 0.0)) * 10 ** (h['gain'] / 20); i = int(at(h['at']) * sr); m[i:i + len(x)] += x[:N - i]
    if C.get('plugin'):
        plugins = load_module(rpath(S['plugins']), 'short_plugins')
        getattr(plugins, C['plugin'])(SoundCtx(tl, m, m, Synth(C.get('seed', 7), sr), {}, sr))
    out = np.stack([v, v], 1) + m; out /= max(1.0, np.abs(out).max() / .95)
    write_wav(out_wav, out, sr)
    print('short mix', round(total, 2), 's ->', out_wav)
