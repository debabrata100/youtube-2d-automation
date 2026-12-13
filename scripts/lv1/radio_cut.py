"""Long video 1: full-length sound draft (scratch voice + music cue map + synthesised SFX + night ambience).
Lets us judge the score against the story before any picture work.  python3 scripts/lv1/radio_cut.py (LINES_DIR | jobs/<paid>/audio/narration-metadata.json) OUT.wav TIMING.json
The paid take is cut per line and the planned pauses re-inserted, so every music anchor re-fits automatically."""
import os, sys, json, pathlib, numpy as np, wave
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from full_lines import LINES
import coldopen_audio as CA
SR = CA.SR; VR = 24000
ROOT = pathlib.Path(__file__).resolve().parents[2]
A = ROOT / 'assets'
M = {'eh': A / 'music/6-space-event-horizon.mp3', 'lan': A / 'music/8-space-laniakea.mp3', 'fvd': A / 'music/4-tense-a-false-vacuum-decay.mp3',
     'spa': A / 'music/8-space-spaghettification.mp3', 'aet': A / 'music/9-drone-aether.mp3', 'sing': A / 'music/6-space-singularity.mp3',
     'red': A / 'music/9-home-red-shift.mp3', 'night': A / 'sfx/outdoor-suburb-ambience.mp3',
     'mj12': A / 'music/10-curio-majestic-12.mp3', 'bts': A / 'music/10-curio-between-the-spaces.mp3', 'tsm': A / 'music/10-curio-theres-something-more.mp3',
     'anc': A / 'music/11-danger-ancient-civilisations.mp3', 'dss9': A / 'music/11-danger-deep-space-sector-9.mp3'}   # all Audio Library, no attribution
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
    out, pos = [], 0; global COFS; COFS = []
    for sec, txt, pause, mark in LINES:
        k = text.find(txt[:25], pos); assert k >= 0, f'line not found in take: {txt[:40]}'
        e = k + len(txt) - 1; pos = e
        a, b = max(0, st[k] - 0.04), en[e] + 0.12
        COFS.append([round(st[j] - a, 3) for j in range(k, e + 1)])     # character starts within the clip (word timing)
        c = raw[int(a * r):int(b * r)]
        out.append(np.interp(np.arange(0, len(c), r / VR), np.arange(len(c)), c).astype(np.float32))
    return out

COFS = None
if src.is_dir():   # scratch: one .npy clip per line
    clips = [np.load(src / f'{i:02d}.npy') for i in range(len(LINES))]
else:              # paid take: path to narration-metadata.json (audio next to it, or audioPath inside)
    meta = json.loads(src.read_text()); wavp = pathlib.Path(meta.get('audioPath') or src.with_name('narration.wav'))
    clips = from_alignment(src, wavp)
t = 0.4; T = []
for i, ((sec, txt, pause, mark), c) in enumerate(zip(LINES, clips)):
    d = len(c) / VR; T.append(dict(i=i, sec=sec, mark=mark, start=round(t, 3), end=round(t + d, 3), **({'cofs': COFS[i]} if COFS else {}))); t += d + pause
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
SCORE = os.environ.get('LV1_SCORE', 'v3')
if SCORE == 'v2':
    cues = [
     ('eh', 4.5, 0.0, title - 1.5, 0),
     ('eh', 48.0, title - 1.5, bounds['s1'][0] - 0.6, 0),                       # lift 49.5 s lands on the title
     ('lan', None, bounds['s1'][0] - 0.6, bounds['s2'][0] - 0.6, 4),            # rise (20 s) blooms in the Lagoon breath
     ('fvd', None, bounds['s2'][0] - 0.6, bounds['s3'][0] - 0.6, -1),           # +22 dB hit (16 s) on "Then, in 2021"
     ('spa', None, bounds['s3'][0] - 0.6, bounds['s4'][0] - 0.6, 0),            # peak (~74 s) in the full-Moon breath
     ('aet', 30.0, bounds['s4'][0] - 0.6, L[33]['end'] + 0.2, 1),               # dark drone to "Would it swallow us?"
     ('sing', None, L[34]['start'] - 0.3, bounds['home'][0] - 0.6, 3),          # Singularity from its own intro: builds under S2, full on "its temper"
     ('red', None, bounds['home'][0] - 0.6, total, 1),                          # lift (156 s) on "That darkness is how..."
    ]
    anchor = {  # track time that must coincide with a story time (onsets measured at 0.1 s)
     'lan': (22.8, L[11]['end'] + 0.4),            # bloom after its dip, in the Lagoon breath
     'fvd': (17.9, L[19]['start'] - 0.05),         # its dip falls in the pause, the +24 dB hit on "Then, in 2021"
     'spa': (65.0, L[26]['start']),                # strongest section under the full-Moon line and breath
     'sing': (2.3, L[34]['start']),                # after the silence, Singularity rises from its own first note under "No." (no mid-phrase jump)
     'red': (150.0, L[42]['start'] - 0.3)}         # the lift on "That darkness is how we discovered the universe"
else:
    # v3 (13 Dec): Debabrata found v2 "too airy, no curiosity or danger" (pads, major keys, no bass, 7 unrelated keys).
    # One minor-key score with a pulse: curiosity (F/D/A minor) -> danger (G minor, heavy bass) -> silence -> flares -> home.
    t19 = L[19]['start'] - 0.1
    cues = [
     ('mj12', None, 0.0, bounds['s1'][0] - 0.6, 0),                  # mystery pulse, swells into the title
     ('bts', None, bounds['s1'][0] - 0.6, t19, 0),                     # D minor investigative pulse; full band arrives in the Lagoon breath
     ('tsm', None, t19, bounds['s3'][0] - 0.6, -2),                    # A minor drive starts on "Then, in 2021"
     ('anc', None, bounds['s3'][0] - 0.6, bounds['s4'][0] - 0.6, -2),  # G minor, heavy low end: the crowd
     ('dss9', None, bounds['s4'][0] - 0.6, L[33]['end'] + 0.2, 0),     # same key, builds to its peak on "Would it swallow us?"
     ('sing', None, L[34]['start'] - 0.3, bounds['home'][0] - 0.6, 3),  # after the silence, rises from its opening under "No."
     ('red', None, bounds['home'][0] - 0.6, total, 1),
    ]
    anchor = {
     'mj12': (24.0, 0.0),                           # starts in its full pulse; its dip falls on 'the quiet suburbs', swells after
     'bts': (82.0, L[11]['end'] + 0.4),             # the full band enters in the Lagoon breath, carries the supernova danger
     'tsm': (9.6, t19 + .05),                       # past its soft intro: in at full drive on "Then, in 2021"
     'anc': (16.5, bounds['s3'][0] + 1.0),          # its build peaks into the Step 3 card
     'dss9': (63.0, L[33]['end'] - 0.1),            # loudest bar under "Would it swallow us?"
     'sing': (2.3, L[34]['start']),
     'red': (150.0, L[42]['start'] - 0.3)}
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
s0, s1 = int((L[33]['end'] + 0.05) * SR), int((L[34]['start'] - 0.1) * SR)
gs = np.ones(N, np.float32); r0, r1 = int(.25 * SR), int(1.6 * SR)       # ease into the silence, then let the drone swell back under "No."
gs[s0 - r0:s0] = np.linspace(1, .06, r0); gs[s0:s1] = .06; gs[s1:s1 + r1] = np.linspace(.06, 1, r1) ** 2; m *= gs[:, None]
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
P(sfx, CA.riser(2.9), title - 2.9, -9)
if SCORE == 'v2': P(sfx, CA.impact(), title, -3)
for x in T:
    if x['mark'] == 'step':   # step card: riser in, whoosh + low impact on the card, counter ticks
        P(sfx, CA.riser(2.0), x['start'] - 2.2, -14)
        if SCORE == 'v2': P(sfx, CA.whoosh(1.2, .6), x['start'] - 0.6, -12); P(sfx, CA.impact(2.0), x['start'], -10)
        for k in range(6): P(sfx, CA.tick(), x['start'] + 0.4 + 0.18 * k, -18)
    if x['mark'] == 'boom': P(sfx, CA.impact(2.6), x['end'] - 0.35, -6)
    if x['mark'] == 'hit': P(sfx, CA.whoosh(0.9, .7), x['start'] - 0.7, -14)
    if x['mark'] == 'tick':
        P(sfx, CA.tick(), x['end'] - 0.2, -8); P(sfx, CA.tick(), x['end'] - 0.08, -10)
    if x['mark'] == 'flare' and SCORE == 'v2':
        for k in range(3): P(sfx, CA.whoosh(0.5, .3), x['start'] + 3.2 + 0.9 * k, -15)
# heartbeat under Sgr A* and the question (synth: two low thumps per beat, 60 bpm)
def thump(f0=55, d=.25):
    n = int(d * SR); tt = np.arange(n) / SR; y = np.sin(2 * np.pi * f0 * tt * (1 - .3 * tt / d)) * np.exp(-tt * 18); return np.stack([y, y], 1)
hb0, hb1 = L[32]['start'] + 2.0, L[34]['start'] - 0.2
tb = hb0
while tb < hb1:
    k_ = min(1, (tb - hb0) / 4); P(sfx, thump(), tb, -14 + 6 * k_); P(sfx, thump(50), tb + .28, -18 + 6 * k_); tb += 1.0

if SCORE != 'v2':
    # v3 sound effects (13 Dec): real Audio Library samples on the story's big moments, on top of the synth bed above
    X = lambda n, dur=None, off=0.0: CA.load(str(A / 'sfx' / f'{n}.mp3'), dur, off)
    def wt(i, w):
        txt = LINES[i][1]; k = max(0, txt.find(w)); return L[i]['start'] + (L[i]['cofs'][k] if 'cofs' in L[i] else 0)
    def fade(y, fi=.02, fo=.3):
        a, b = int(fi * SR), int(fo * SR); y = y.copy(); y[:a] *= np.linspace(0, 1, a)[:, None]; y[-b:] *= np.linspace(1, 0, b)[:, None]; return y
    swish = fade(X('rake-swing-whoosh-hall', 1.2, 3.45), .25, .4)        # one clean swing, the airy start trimmed
    boom = X('big-explosion-distant', 1.4, 0.88)                         # deep, distant boom (its onset trimmed)
    blast = X('big-explosion-cut-off', 2.2)
    crack = X('thunder-crack', 3.2)
    for x in T:
        if x['mark'] == 'step': P(sfx, swish, x['start'] - 0.75, -10); P(sfx, boom, x['start'] - 0.02, -14)
    P(sfx, swish, title - 0.75, -9); P(sfx, boom, title - 0.02, -8)
    P(sfx, blast, wt(14, 'one supernova') + .08, -9)                     # the supernova inside the 60-light-year zone (1:15)
    P(sfx, crack, wt(21, 'deadly') - .12, -14); P(sfx, boom, wt(21, 'deadly') - .05, -10)       # gamma-ray burst insert (2:04)
    P(sfx, boom, L[33]['start'] - 0.75, -6)                               # 4.3 million Suns collapse into the black hole (3:21)
    rum = fade(X('distant-thunder', 26, 2.6), 2.0, 2.5)                  # low rumble under Step 4, ends before the silence
    P(sfx, rum[:int((L[33]['end'] - bounds['s4'][0]) * SR)], bounds['s4'][0], -20)
    c0 = wt(36, 'five') + .4; c1 = L[37]['start']; tick = fade(X('clock-ticking', c1 - c0 + .3, 0.5), .1, .4)
    P(sfx, tick, c0, -17)                                                  # the 24-hour flare clock (3:48)
    d = c1 - c0; uu = np.linspace(0, 1, 2001); ee = uu * uu * (3 - 2 * uu)
    for f in (0.09, 0.27, 0.41, 0.58, 0.77, 0.9):                         # a soft crack on each flare as the hand passes it
        tf = c0 + .15 + float(np.interp(f, ee, uu)) * (d - .6); P(sfx, crack[:int(1.2 * SR)], tf, -24)

mix = v + m + sfx
if os.environ.get('VOICE_OUT'):                       # voice-only stem on the same timeline (for cutting Shorts)
    with wave.open(os.environ['VOICE_OUT'], 'wb') as w_:
        w_.setnchannels(1); w_.setsampwidth(2); w_.setframerate(SR); w_.writeframes((np.clip(v[:, 0], -1, 1) * 32767).astype('<i2').tobytes())
import os
if os.environ.get('STEMS'): np.save('/tmp/lv1radio/stem_music.npy', np.sqrt((m[:len(m)//4800*4800].mean(1).reshape(-1,4800)**2).mean(1))); np.save('/tmp/lv1radio/stem_voice.npy', v[::480,0])
mix /= max(1.0, np.abs(mix).max() / .95)
with wave.open(sys.argv[2], 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(mix, -1, 1) * 32767).astype('<i2').tobytes())
json.dump(dict(total=round(total, 3), title=round(title, 3), lines=T, sections={s: [round(a, 2), round(b, 2)] for s, (a, b) in bounds.items()}), open(sys.argv[3], 'w'), indent=1)
print('total', round(total, 2), 's; sections', {s: (round(a, 1), round(b, 1)) for s, (a, b) in bounds.items()})
