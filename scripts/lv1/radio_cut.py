"""Long video 1: full-length sound draft (scratch voice + music cue map + synthesised SFX + night ambience).
Lets us judge the score against the story before any picture work.  python3 scripts/lv1/radio_cut.py (LINES_DIR | jobs/<paid>/audio/narration-metadata.json) OUT.wav TIMING.json
The paid take is cut per line and the planned pauses re-inserted, so every music anchor re-fits automatically."""
import sys, json, pathlib, numpy as np, wave
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from full_lines import LINES
import coldopen_audio as CA
SR = CA.SR; VR = 24000
ROOT = pathlib.Path(__file__).resolve().parents[2]
A = ROOT / 'assets'
M = {'eh': A / 'music/6-space-event-horizon.mp3', 'lan': A / 'music/8-space-laniakea.mp3', 'fvd': A / 'music/4-tense-a-false-vacuum-decay.mp3',
     'spa': A / 'music/8-space-spaghettification.mp3', 'aet': A / 'music/9-drone-aether.mp3', 'sing': A / 'music/6-space-singularity.mp3',
     'red': A / 'music/9-home-red-shift.mp3', 'night': A / 'sfx/outdoor-suburb-ambience.mp3'}   # all Audio Library, no attribution
M = {k: str(v) for k, v in M.items()}
src = pathlib.Path(sys.argv[1])

def from_alignment(meta_path, wav_path):
    """Paid narration (one continuous take + character alignment): find each script line's start/end in the take,
    then cut the take into per-line clips so our planned pauses (breaths, silences) can be re-inserted exactly."""
    import wave as W
    meta = json.loads(pathlib.Path(meta_path).read_text()); al = meta['alignment']
    text = ''.join(al['characters']); st, en = al['character_start_times_seconds'], al['character_end_times_seconds']
    with W.open(str(wav_path)) as w: r = w.getframerate(); raw = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32) / 32768
    if w.getnchannels() == 2: raw = raw.reshape(-1, 2).mean(1)
    out, pos = [], 0
    for sec, txt, pause, mark in LINES:
        k = text.find(txt[:25], pos); assert k >= 0, f'line not found in take: {txt[:40]}'
        e = k + len(txt) - 1; pos = e
        a, b = max(0, st[k] - 0.04), en[e] + 0.12
        c = raw[int(a * r):int(b * r)]
        out.append(np.interp(np.arange(0, len(c), r / VR), np.arange(len(c)), c).astype(np.float32))
    return out

if src.is_dir():   # scratch: one .npy clip per line
    clips = [np.load(src / f'{i:02d}.npy') for i in range(len(LINES))]
else:              # paid take: path to narration-metadata.json (audio next to it, or audioPath inside)
    meta = json.loads(src.read_text()); wavp = pathlib.Path(meta.get('audioPath') or src.with_name('narration.wav'))
    clips = from_alignment(src, wavp)
t = 0.4; T = []
for i, ((sec, txt, pause, mark), c) in enumerate(zip(LINES, clips)):
    d = len(c) / VR; T.append(dict(i=i, sec=sec, mark=mark, start=round(t, 3), end=round(t + d, 3))); t += d + pause
total = t; N = int(total * SR)
voice = np.zeros(N, np.float32)
for c, x in zip(clips, T):
    up = np.interp(np.arange(0, len(c), VR / SR), np.arange(len(c)), c).astype(np.float32)
    i = int(x['start'] * SR); voice[i:i + len(up)] += up[:N - i]
voice = voice / np.abs(voice).max() * .5
v = np.stack([voice, voice], 1)
S = {}  # section start = first line start; end = next section start
for x in T: S.setdefault(x['sec'], x['start'])
secs = list(S); bounds = {s: (S[s], S[secs[k + 1]] if k + 1 < len(secs) else total) for k, s in enumerate(secs)}
L = {x['i']: x for x in T}

# 2. music: each cue = (track, track_time_at_cue_start, cue_start, cue_end, gain_db); crossfades of 1.2 s at joins
title = L[8]['end'] + 0.15
cues = [
 ('eh', 4.5, 0.0, title - 1.5, 0),
 ('eh', 48.0, title - 1.5, bounds['s1'][0] - 0.6, 0),                       # lift 49.5 s lands on the title
 ('lan', None, bounds['s1'][0] - 0.6, bounds['s2'][0] - 0.6, 4),            # rise (20 s) blooms in the Lagoon breath
 ('fvd', None, bounds['s2'][0] - 0.6, bounds['s3'][0] - 0.6, -1),           # +22 dB hit (16 s) on "Then, in 2021"
 ('spa', None, bounds['s3'][0] - 0.6, bounds['s4'][0] - 0.6, 0),            # peak (~74 s) in the full-Moon breath
 ('aet', 30.0, bounds['s4'][0] - 0.6, L[33]['end'] + 0.2, 1),               # dark drone to "Would it swallow us?"
 ('sing', None, L[34]['start'] - 0.15, bounds['home'][0] - 0.6, 0),         # answer "No." restarts the energy
 ('red', None, bounds['home'][0] - 0.6, total, 1),                          # lift (156 s) on "That darkness is how..."
]
anchor = {  # track time that must coincide with a story time (onsets measured at 0.1 s)
 'lan': (22.8, L[11]['end'] + 0.4),            # bloom after its dip, in the Lagoon breath
 'fvd': (17.9, L[19]['start'] - 0.05),         # its dip falls in the pause, the +24 dB hit on "Then, in 2021"
 'spa': (65.0, L[26]['start']),                # strongest section under the full-Moon line and breath
 'sing': (144.0, L[36]['start']),              # loudest stretch under the flares
 'red': (150.0, L[42]['start'] - 0.3)}         # the lift on "That darkness is how we discovered the universe"
m = np.zeros((N, 2), np.float32); XF = 1.2
for k, (tr, tt, a, b, g) in enumerate(cues):
    if tt is None: tt = anchor[tr][0] - (anchor[tr][1] - a)
    pre = XF if k else 0; a0 = max(0, a - pre)
    src0 = tt - pre; padn = int(max(0, -src0) * SR)
    seg = CA.load(M[tr], (b - a0) + XF - max(0, -src0), max(0, src0)) * 10 ** (g / 20)
    if padn: seg = np.concatenate([np.zeros((padn, 2), np.float32), seg])
    i = int(a0 * SR); seg = seg[:max(0, min(len(seg), N - i))].copy()
    if k:  # fade in over the crossfade
        n = int(pre * SR); seg[:n] *= np.linspace(0, 1, n)[:, None]
    tail = int(XF * SR); end_i = int(b * SR) - i
    if end_i < len(seg): seg[end_i:end_i + tail] *= np.linspace(1, 0, len(seg[end_i:end_i + tail]))[:, None]; seg[end_i + tail:] = 0
    m[i:i + len(seg)] += seg
    print(f'cue {tr:5s} story {a:6.1f}-{b:6.1f}s  track from {tt:6.1f}s')
# silence beat on "Would it swallow us?" -> "No."
s0, s1 = int((L[33]['end'] + 0.05) * SR), int((L[34]['start'] - 0.1) * SR); m[s0:s1] *= 0.06
# ducking: music -9 dB bed, voice-follower duck, breaths/title open up
env = np.convolve(np.abs(voice), np.ones(int(.3 * SR)) / int(.3 * SR), 'same')
duck = .32 + .68 / (1 + (env / .02) ** 1.3)
m *= 10 ** (-7 / 20) * duck[:, None]
# music-only breaths: open the music up by +6 dB between the line and the next one (0.4 s ramps)
for x in T:
    if x['mark'] in ('breath', 'end') and x['i'] + 1 <= len(T):
        a = x['end'] + 0.15; b = T[x['i'] + 1]['start'] - 0.25 if x['i'] + 1 < len(T) else total
        g = np.ones(N, np.float32); ia, ib = int(a * SR), int(b * SR); r = int(.4 * SR)
        g[ia:ib] = 1.6; g[ia:ia + r] = np.linspace(1, 1.6, r); g[ib - r:ib] = np.linspace(1.6, 1, r); m *= g[:, None]
# end: let the music ring out, fade last 3 s
m[int((total - 3) * SR):] *= np.linspace(1, 0, N - int((total - 3) * SR))[:, None] ** 1.5

# 3. night ambience (quiet stretch 39-92 s of the suburb recording, insects), under the rooftop moments
amb_src = CA.load(M['night'], 53, 39.0); amb_src /= np.abs(amb_src).max() + 1e-9
def amb(a, b, gdb):
    n = int((b - a) * SR); y = np.resize(amb_src, (n, 2)) * 10 ** (gdb / 20)
    f = min(int(1.5 * SR), n // 3); y[:f] *= np.linspace(0, 1, f)[:, None]; y[-f:] *= np.linspace(1, 0, f)[:, None]
    i = int(a * SR); m[i:i + n] += y[:N - i]
amb(0, L[3]['end'] + 1, -30); amb(L[40]['start'], total, -28)

# 4. sound effects
sfx = np.zeros((N, 2), np.float32); P = CA.place
P(sfx, CA.whoosh(1.0), L[2]['start'] - 0.5, -12)
for q in (5, 6, 7): P(sfx, CA.whoosh(0.7, .4), L[q]['start'] - 0.3, -16)
P(sfx, CA.riser(2.9), title - 2.9, -9); P(sfx, CA.impact(), title, -3)
for x in T:
    if x['mark'] == 'step':   # step card: riser in, whoosh + low impact on the card, counter ticks
        P(sfx, CA.riser(2.0), x['start'] - 2.2, -14); P(sfx, CA.whoosh(1.2, .6), x['start'] - 0.6, -12); P(sfx, CA.impact(2.0), x['start'], -10)
        for k in range(6): P(sfx, CA.tick(), x['start'] + 0.4 + 0.18 * k, -18)
    if x['mark'] == 'boom': P(sfx, CA.impact(2.6), x['end'] - 0.35, -6)
    if x['mark'] == 'hit': P(sfx, CA.whoosh(0.9, .7), x['start'] - 0.7, -14)
    if x['mark'] == 'tick':
        P(sfx, CA.tick(), x['end'] - 0.2, -8); P(sfx, CA.tick(), x['end'] - 0.08, -10)
    if x['mark'] == 'flare':
        for k in range(3): P(sfx, CA.whoosh(0.5, .3), x['start'] + 3.2 + 0.9 * k, -15)
# heartbeat under Sgr A* and the question (synth: two low thumps per beat, 60 bpm)
def thump(f0=55, d=.25):
    n = int(d * SR); tt = np.arange(n) / SR; y = np.sin(2 * np.pi * f0 * tt * (1 - .3 * tt / d)) * np.exp(-tt * 18); return np.stack([y, y], 1)
hb0, hb1 = L[32]['start'] + 2.0, L[34]['start'] - 0.2
tb = hb0
while tb < hb1:
    k_ = min(1, (tb - hb0) / 4); P(sfx, thump(), tb, -14 + 6 * k_); P(sfx, thump(50), tb + .28, -18 + 6 * k_); tb += 1.0

mix = v + m + sfx
import os
if os.environ.get('STEMS'): np.save('/tmp/lv1radio/stem_music.npy', np.sqrt((m[:len(m)//4800*4800].mean(1).reshape(-1,4800)**2).mean(1))); np.save('/tmp/lv1radio/stem_voice.npy', v[::480,0])
mix /= max(1.0, np.abs(mix).max() / .95)
with wave.open(sys.argv[2], 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(mix, -1, 1) * 32767).astype('<i2').tobytes())
json.dump(dict(total=round(total, 3), title=round(title, 3), lines=T, sections={s: [round(a, 2), round(b, 2)] for s, (a, b) in bounds.items()}), open(sys.argv[3], 'w'), indent=1)
print('total', round(total, 2), 's; sections', {s: (round(a, 1), round(b, 1)) for s, (a, b) in bounds.items()})
