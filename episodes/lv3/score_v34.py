"""Original score for LV3 v3.4 (17 Dec 2026; v3.3 plus an editor's pass: a synth pulse for momentum, swells into every reveal,
suck-outs before questions, energy rising rock by rock): composed to the narration, beat by beat.
Four feelings, scored on purpose: CURIOUS (pizzicato pulse, harp, the celesta "Moon theme"), DANGER (low-string
ostinato, timpani, horns, brass stabs), ANXIOUS (heartbeat, a rising tremolo cluster, an endless Shepard riser) and
RELIEF (a warm major swell, choir, harp glissando, the Moon theme turned major). Hits land on the story's impacts.
Rendered with FluidSynth + FluidR3_GM (MIT licence) plus synthesized layers; no third-party music.
Usage: python3 episodes/lv3/score_v33.py out/score-v33.wav"""
import json, math, os, subprocess, sys
from collections import defaultdict
import numpy as np
import mido

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, HERE)
from longform.timeline import Timeline
import lines4

TL = Timeline(json.load(open(os.path.join(HERE, 'timing4.json'))), [dict(text=x) for x in lines4.TEXT])
at = TL.at
TOTAL = TL.total
SR = 48000
SF2 = '/usr/share/sounds/sf2/FluidR3_GM.sf2'

# channels -> General MIDI programs
STR, TRM, PIZ, CEL, PNO, TIM, CHO, HRN, CB, DRM, HRP, PAD, VC, BRS, SWP, GLK = range(16)
PROG = {STR: 48, TRM: 44, PIZ: 45, CEL: 8, PNO: 0, TIM: 47, CHO: 52, HRN: 60, CB: 43, HRP: 46, PAD: 89, VC: 42, BRS: 61, SWP: 95, GLK: 11}
VOL = {STR: 104, TRM: 80, PIZ: 96, CEL: 84, PNO: 92, TIM: 112, CHO: 88, HRN: 92, CB: 108, DRM: 104, HRP: 92, PAD: 72, VC: 102, BRS: 84, SWP: 70, GLK: 64}
REV = {STR: 85, TRM: 80, PIZ: 55, CEL: 90, PNO: 70, TIM: 60, CHO: 100, HRN: 75, CB: 40, DRM: 45, HRP: 85, PAD: 90, VC: 55, BRS: 60, SWP: 100, GLK: 90}

NOTE = {'C': 0, 'C#': 1, 'Db': 1, 'D': 2, 'D#': 3, 'Eb': 3, 'E': 4, 'F': 5, 'F#': 6, 'Gb': 6, 'G': 7, 'G#': 8, 'Ab': 8, 'A': 9, 'A#': 10, 'Bb': 10, 'B': 11}
QUAL = {'m': [0, 3, 7], 'M': [0, 4, 7], 'dim': [0, 3, 6], 'm9': [0, 3, 7, 14], 'M7': [0, 4, 7, 11], 'm6': [0, 3, 7, 9],
        '7sus': [0, 5, 7, 10], 'sus': [0, 5, 7], 'm7': [0, 3, 7, 10], 'sus2': [0, 2, 7], 'M9': [0, 4, 7, 14]}

EV = []                      # (t, dur, ch, pitch, vel)
ENV = defaultdict(list)      # ch -> [[(t, level), ...], ...]  (expression, combined by max)
SYN = []                     # synthesized layers: (kind, a, b, params)
CUES = []                    # (a, b, mood): for the level automation
SUCK = []                    # (a, b): near-silence windows before questions
TARGET = dict(curious=-23.5, wonder=-25, mystery=-28, awe=-21, danger=-20.5, anxious=-23, relief=-21, bitter=-25, hush=-40, question=-26)


def pc(root): return NOTE[root]
def nn(root, octave): return 12 * (octave + 1) + NOTE[root]


def note(t, dur, ch, p, vel):
    if t < 0 or t >= TOTAL: return
    EV.append((t, max(.05, dur), ch, int(p), int(max(1, min(127, vel)))))


def expr(ch, pts): ENV[ch].append(pts)


def env(ch, a, b, lvl, fi=.8, fo=1.0, mid=None):
    """Expression for one cue: fade in, hold (or follow mid points), fade out."""
    pts = [(a - .05, 0), (a + fi, lvl)] + (mid or []) + [(b - fo, mid[-1][1] if mid else lvl), (b, 0)]
    expr(ch, sorted(pts))


def chord(root, q, octave):
    base = nn(root, octave); return [base + i for i in QUAL[q]]


def voicing(root, q, lo=50, hi=74):
    """Close-ish voicing of a chord's tones inside [lo, hi]."""
    out = []
    for k in range(-2, 7):
        for i in QUAL[q]:
            p = 12 * k + NOTE[root] + i
            if lo <= p <= hi: out.append(p)
    return sorted(set(out))


def grid(a, b, bpm):
    beat = 60.0 / bpm; n = max(1, int((b - a) / (4 * beat) + .999)); return beat, [a + i * 4 * beat for i in range(n)]


MOTIF_MINOR = [(69, 1), (74, 1), (76, 1), (77, 1), (76, 1.5), (74, .5), (72, 1), (69, 1)]     # the Moon theme
MOTIF_MAJOR = [(69, 1), (74, 1), (76, 1), (78, 1), (81, 2), (78, 1), (76, 1)]


def motif(t, beat, ch, minor=True, vel=72, shift=0, dur_k=1.0):
    for p, d in (MOTIF_MINOR if minor else MOTIF_MAJOR):
        note(t, d * beat * .95 * dur_k, ch, p + shift, vel); t += d * beat * dur_k
    return t


# ------------------------------------------------------------------ moods
CUR = [('D', 'm'), ('Bb', 'M'), ('F', 'M'), ('C', 'M')]
CUR_DRIVE = [('D', 'm'), ('C', 'M'), ('Bb', 'M'), ('A', 'M')]
DGR = [('D', 'm'), ('Eb', 'M'), ('D', 'm'), ('C#', 'dim')]
MYS = [('D', 'm9'), ('Bb', 'M7'), ('G', 'm6'), ('A', '7sus')]
AWE = [('D', 'm'), ('Bb', 'M'), ('G', 'm'), ('A', 'M')]
WON = [('F', 'M7'), ('G', 'm7'), ('Bb', 'M7'), ('C', 'sus')]
REL = [('Bb', 'M'), ('C', 'M'), ('D', 'M'), ('D', 'M')]
REL_SOFT = [('F', 'M'), ('C', 'M'), ('D', 'm'), ('Bb', 'M')]
BIT = [('D', 'm'), ('Bb', 'M7'), ('G', 'm'), ('A', 'sus')]


def curious(a, b, bpm=96, prog=CUR, motif_every=4, lvl=.8, drive=False, theme=True, minor=True, harp=True):
    CUES.append((a, b, 'curious'))
    SYN.append(('pulse', a, b, dict(bpm=bpm, prog=prog, div=16)))
    beat, bars = grid(a, b, bpm)
    for k, t in enumerate(bars):
        r, q = prog[k % len(prog)]
        for p in voicing(r, q, 55, 72): note(t, 4 * beat, STR, p, 58)
        note(t, 4 * beat, CB, nn(r, 1) if NOTE[r] > 4 else nn(r, 2), 72)
        tones = chord(r, q, 3); pat = [tones[0], tones[2], tones[0] + 12, tones[2], tones[1] + 12, tones[2], tones[0] + 12, tones[2]]
        for i, p in enumerate(pat):
            tt = t + i * beat / 2
            if tt < b - .1: note(tt, beat * .4, PIZ, p, 84 if i % 2 == 0 else 66)
        if harp:
            for i, p in enumerate(chord(r, q, 4) + [nn(r, 5)]): note(t + i * beat / 4, 2 * beat, HRP, p, 52)
        if drive:
            for i in range(8): note(t + i * beat / 2, beat * .45, VC, nn(r, 2), 78 if i % 2 == 0 else 60)
        if theme and motif_every and k % motif_every == 1 and t + 8 * beat < b + .5:
            motif(t, beat, CEL, minor=minor, vel=76)
    for ch, l in [(STR, .5 * lvl), (CB, .6 * lvl), (PIZ, .85 * lvl), (HRP, .7 * lvl), (CEL, .9 * lvl)] + ([(VC, .7 * lvl)] if drive else []):
        env(ch, a, b, l, fi=.5, fo=.8)


def danger(a, b, bpm=120, prog=DGR, lvl=.9, stabs=True, choir=False, build=True):
    CUES.append((a, b, 'danger'))
    beat, bars = grid(a, b, bpm); s16 = beat / 4
    acc = {0, 3, 6, 8, 11, 14}
    for k, t in enumerate(bars):
        r, q = prog[k % len(prog)]; root = nn(r, 2) if NOTE[r] <= 4 else nn(r, 1)
        for i in range(16):
            tt = t + i * s16
            if tt >= b - .05: break
            p = root + (1 if i in (7, 15) else 0) + (12 if i in (4, 12) else 0)
            note(tt, s16 * .8, VC, p, 100 if i in acc else 66)
            if i % 4 == 0: note(tt, s16 * 3.5, CB, root - 12 if root > 40 else root, 92 if i in acc else 70)
        note(t, beat, TIM, nn('D', 2), 104); note(t + 2 * beat, beat, TIM, nn('A', 1), 92)
        if k % 2 == 1:
            for i in range(4): note(t + 3 * beat + i * beat / 4, beat / 4, TIM, nn('D', 2), 70 + 10 * i)
        note(t, 4 * beat, HRN, nn('D', 3), 72); note(t, 4 * beat, HRN, nn('A', 3), 68)
        note(t, 4 * beat, TRM, nn('D', 5), 56); note(t, 4 * beat, TRM, nn('Eb', 5), 52)
        if stabs and k % 2 == 0:
            for p in [nn('D', 3), nn('F', 3), nn('A', 3)]: note(t, beat * .35, BRS, p + (1 if q == 'M' else 0) * 0, 92)
        note(t, beat * .3, DRM, 36, 96)
        if choir:
            for p in voicing(r, q, 60, 74): note(t, 4 * beat, CHO, p, 70)
    rise = [(a + (b - a) * .9, lvl * (1.0 if build else .9))] if build else None
    for ch, l in [(VC, .85 * lvl), (CB, .8 * lvl), (TIM, 1.0 * lvl), (HRN, .7 * lvl), (TRM, .55 * lvl), (BRS, .75 * lvl), (DRM, .8 * lvl)] + ([(CHO, .8 * lvl)] if choir else []):
        env(ch, a, b, l * (.75 if build else 1), fi=.25, fo=.6, mid=[(a + (b - a) * .92, l)] if build else None)


def anxious(a, b, bpm0=66, bpm1=100, lvl=.85, riser=True, cluster=True, tick=True):
    CUES.append((a, b, 'anxious'))
    # heartbeat (synth), accelerating
    t, beats = a + .15, []
    while t < b - .2:
        u = (t - a) / max(b - a, 1e-3); beats.append((t, .55 + .45 * u)); t += 60.0 / (bpm0 + (bpm1 - bpm0) * u)
    SYN.append(('heart', a, b, dict(beats=beats, lvl=lvl)))
    if riser: SYN.append(('shepard', a, b, dict(lvl=.5 * lvl)))
    note(a, b - a, CB, nn('D', 1), 80); note(a, b - a, SWP, nn('D', 2), 60); note(a, b - a, SWP, nn('A', 2), 55)
    if cluster:
        step = max(1.6, (b - a) / 6); t = a; k = 0
        while t < b - .3:
            for p in (nn('A', 4) + k, nn('Bb', 4) + k): note(t, step + .1, TRM, p, 58 + 4 * k)
            t += step; k += 1
    if tick:
        for bt, _ in beats[::2]: note(bt, .15, GLK, nn('D', 6), 40)
    for ch, l in [(CB, .7 * lvl), (SWP, .6 * lvl), (TRM, .2 * lvl), (GLK, .6 * lvl)]:
        env(ch, a, b, l, fi=.6, fo=.4, mid=[(b - .5, l * (1.6 if ch == TRM else 1.0))])


def relief(a, b, bpm=66, prog=REL, lvl=.9, theme=True, gliss=True, choir=True, minor=False):
    CUES.append((a, b, 'relief'))
    beat, bars = grid(a, b, bpm)
    if gliss:
        sc = [0, 2, 4, 5, 7, 9, 11] if not minor else [0, 2, 3, 5, 7, 8, 10]
        ps = [nn('D', 4) + 12 * o + s for o in range(3) for s in sc][:16]
        for i, p in enumerate(ps): note(a + i * .035, 1.5, HRP, p, 64)
    for k, t in enumerate(bars):
        r, q = prog[k % len(prog)]
        for p in voicing(r, q, 50, 79): note(t, 4 * beat, STR, p, 72)
        note(t, 4 * beat, CB, nn(r, 2) if NOTE[r] <= 4 else nn(r, 1), 78)
        if choir:
            for p in voicing(r, q, 62, 76): note(t, 4 * beat, CHO, p, 66)
        note(t, 4 * beat, HRN, voicing(r, q, 55, 67)[0], 60)
        for i, p in enumerate(chord(r, q, 3) + chord(r, q, 4)): note(t + i * beat / 3, 2 * beat, HRP, p, 50)
    if theme and b - a > 6 * beat:
        motif(a + 4 * beat if b - a > 10 * beat else a + .3, beat, PNO, minor=minor, vel=74)
    sw = [(a + (b - a) * .45, lvl)]
    for ch, l in [(STR, .9 * lvl), (CB, .7 * lvl), (CHO, .6 * lvl), (HRN, .55 * lvl), (HRP, .75 * lvl), (PNO, .9 * lvl)]:
        env(ch, a, b, l * .7, fi=1.0, fo=1.4, mid=[(a + (b - a) * .45, l)])


def mystery(a, b, bpm=60, prog=MYS, lvl=.75, theme=True):
    CUES.append((a, b, 'mystery'))
    SYN.append(('pulse', a, b, dict(bpm=bpm, prog=prog, div=8)))
    beat, bars = grid(a, b, bpm)
    for k, t in enumerate(bars):
        r, q = prog[k % len(prog)]
        for p in voicing(r, q, 50, 70): note(t, 4 * beat, SWP, p, 60)
        for p in voicing(r, q, 62, 72)[:2]: note(t, 4 * beat, CHO, p, 52)
        if k % 2 == 0: note(t, 4 * beat, PNO, nn(r, 2) if NOTE[r] <= 4 else nn(r, 1), 58)
        note(t + 2 * beat, 2 * beat, CEL, voicing(r, q, 74, 86)[-1], 44)
        if theme and k % 4 == 1: motif(t, beat * 1.0, CEL, minor=True, vel=60, dur_k=1.0)
    for ch, l in [(SWP, .7 * lvl), (CHO, .55 * lvl), (PNO, .8 * lvl), (CEL, .8 * lvl)]:
        env(ch, a, b, l, fi=1.0, fo=1.0)


def awe(a, b, bpm=66, prog=AWE, lvl=.85, theme=False):
    CUES.append((a, b, 'awe'))
    beat, bars = grid(a, b, bpm)
    for k, t in enumerate(bars):
        r, q = prog[k % len(prog)]
        for p in voicing(r, q, 50, 77): note(t, 4 * beat, STR, p, 70)
        for p in voicing(r, q, 60, 74): note(t, 4 * beat, CHO, p, 64)
        for p in voicing(r, q, 50, 62)[:2]: note(t, 4 * beat, HRN, p, 66)
        note(t, 4 * beat, CB, nn(r, 2) if NOTE[r] <= 4 else nn(r, 1), 82)
        if k % 2 == 0:
            for i in range(12): note(t + 2 * beat + i * beat / 6, beat / 6, TIM, nn('D', 2), 40 + 5 * i)
    if theme: motif(a + 4 * beat, beat * 1.2, HRN, minor=True, vel=72)
    for ch, l in [(STR, .85 * lvl), (CHO, .7 * lvl), (HRN, .7 * lvl), (CB, .75 * lvl), (TIM, .8 * lvl)]:
        env(ch, a, b, l, fi=1.0, fo=1.2)


def wonder(a, b, bpm=84, prog=WON, lvl=.8, theme=True, minor=False):
    CUES.append((a, b, 'wonder'))
    SYN.append(('pulse', a, b, dict(bpm=bpm, prog=prog, div=16)))
    beat, bars = grid(a, b, bpm)
    for k, t in enumerate(bars):
        r, q = prog[k % len(prog)]
        for p in voicing(r, q, 55, 72): note(t, 4 * beat, STR, p, 54)
        note(t, 4 * beat, CB, nn(r, 2) if NOTE[r] <= 4 else nn(r, 1), 66)
        tones = [p for p in voicing(r, q, 60, 88)]
        seq = tones + tones[-2:0:-1]
        for i in range(16):
            tt = t + i * beat / 4
            if tt < b - .1: note(tt, beat * .9, HRP, seq[i % len(seq)], 58 if i % 4 else 70)
        if theme and k % 4 == 1: motif(t, beat, CEL, minor=minor, vel=70, shift=-2 if not minor else 0)
    for ch, l in [(STR, .5 * lvl), (CB, .55 * lvl), (HRP, .85 * lvl), (CEL, .85 * lvl)]:
        env(ch, a, b, l, fi=.8, fo=1.0)


def bitter(a, b, bpm=62, prog=BIT, lvl=.8, theme=True):
    CUES.append((a, b, 'bitter'))
    SYN.append(('pulse', a, b, dict(bpm=bpm, prog=prog, div=8)))
    beat, bars = grid(a, b, bpm)
    for k, t in enumerate(bars):
        r, q = prog[k % len(prog)]
        for p in voicing(r, q, 50, 70): note(t, 4 * beat, STR, p, 60)
        note(t, 4 * beat, CB, nn(r, 2) if NOTE[r] <= 4 else nn(r, 1), 68)
        lo = chord(r, q, 3)
        for i, p in enumerate([lo[0], lo[2], lo[1] + 12, lo[2]]): note(t + i * beat, beat * 1.4, PNO, p, 50)
        note(t + beat, 3 * beat, VC, voicing(r, q, 50, 60)[-1], 62)
    if theme: motif(a + 4 * beat if b - a > 12 * beat else a + .2, beat, PNO, minor=True, vel=72)
    for ch, l in [(STR, .6 * lvl), (CB, .55 * lvl), (PNO, .9 * lvl), (VC, .65 * lvl)]:
        env(ch, a, b, l, fi=1.0, fo=1.3)


def hush(a, b, lvl=.3):
    CUES.append((a, b, 'hush'))
    note(a, b - a, PAD, nn('D', 3), 50); note(a, b - a, PAD, nn('A', 3), 46)
    env(PAD, a, b, lvl, fi=.4, fo=.4)


def question(a, b, lvl=.8):
    CUES.append((a, b, 'question'))
    """An unresolved question chord: A sus4 that never resolves, harp upward."""
    for p in [nn('A', 3), nn('D', 4), nn('E', 4), nn('A', 4)]: note(a, b - a, STR, p, 66)
    note(a, b - a, CB, nn('A', 1), 70)
    for i, p in enumerate([nn('A', 4), nn('D', 5), nn('E', 5), nn('A', 5)]): note(a + i * .09, 2.0, HRP, p, 60)
    note(a + .4, 1.6, CEL, nn('E', 6), 58)
    env(STR, a, b, .7 * lvl, fi=.4, fo=.6, mid=[(b - .8, .9 * lvl)]); env(CB, a, b, .6 * lvl, fi=.4, fo=.6)
    env(HRP, a, b, .8, fi=.05, fo=.6); env(CEL, a, b, .8, fi=.05, fo=.4)


def _speaking(t):
    return any(L['start'] - .1 <= t <= L['end'] for L in TL.T['lines'])


def hit(t, big=1.0, tail=2.5, chord_=('D', 'm')):
    r, q = chord_
    if _speaking(t): big *= .45; tail *= .7               # a hit under a spoken word stays out of its way
    note(t, tail, TIM, nn('D', 2), 127); note(t, tail, TIM, nn('A', 1), 120)
    note(t, .6, DRM, 35, 127); note(t, .6, DRM, 36, 120)
    if big > .7: note(t, tail * 1.5, DRM, 49, 110 if big > .9 else 80)
    for p in [nn(r, 2), nn(r, 3)] + chord(r, q, 3): note(t, tail * .6, BRS, p, int(100 + 25 * big))
    for p in voicing(r, q, 38, 74): note(t, tail, STR, p, 112)
    if big > .9:
        for p in voicing(r, q, 60, 76): note(t, tail * 1.3, CHO, p, 100)
    for ch, l in [(TIM, 1.0), (DRM, 1.0), (BRS, .95), (STR, .9)] + ([(CHO, .9)] if big > .9 else []):
        l *= min(1.0, .35 + big * .65)
        expr(ch, [(t - .04, 0), (t, l), (t + tail * .5, l * .8), (t + tail, 0)])
    SYN.append(('boom', t, t + tail, dict(lvl=.9 * big)))


# ------------------------------------------------------------------ the cue sheet (story order)
def A(x): return at(x)


def score():
    # cold open
    danger(0.0, A('E0+0.45'), bpm=120, lvl=1.0, choir=True)
    for w in ['W0:One barely-0.05', 'W0:One shoves-0.05', 'W0:And one-0.05']: hit(A(w), .6, 1.2)
    hit(A('W0:our Moon'), .8, 1.6)
    mystery(A('L1-0.3'), A('E2+0.5'), lvl=.75)
    curious(A('L3-0.4'), A('L4-0.2'), bpm=92, prog=CUR, motif_every=2, lvl=.85)
    question(A('L4-0.2'), A('E4+0.5'))
    anxious(A('E4+0.5'), A('W6:It won-0.05'), bpm0=64, bpm1=104, lvl=.95)
    relief(A('W6:It won-0.05'), A('W6:So let-0.2'), bpm=72, prog=REL_SOFT, lvl=.8, theme=False, choir=False)
    curious(A('W6:So let-0.2'), A('E8-0.2'), bpm=104, prog=CUR_DRIVE, drive=True, motif_every=4, lvl=.9)
    hush(A('E8-0.2'), A('title'), .35)
    hit(A('title'), 1.0, 3.0)
    # rock 1: small and curious
    curious(A('L9-0.6'), A('W11:heat+0.3'), bpm=100, prog=CUR, motif_every=4, lvl=.85)
    hit(A('W11:heat+0.4'), .7, 1.8)
    wonder(A('W11:heat+1.6'), A('E13+0.4'), bpm=84, prog=MYS, lvl=.7, theme=False, minor=True)
    curious(A('L14-0.3'), A('W14:So, not-0.1'), bpm=100, prog=CUR, motif_every=0, lvl=.75, harp=False)
    relief(A('W14:So, not-0.1'), A('E14+0.5'), bpm=80, prog=REL_SOFT, lvl=.55, theme=False, choir=False, gliss=True)
    curious(A('L15-0.3'), A('L16-0.1'), bpm=100, prog=CUR, motif_every=2, lvl=.8)
    question(A('L16-0.1'), A('E16+1.2'))
    # rock 2: danger
    danger(A('L17-0.6'), A('E20+0.4'), bpm=116, lvl=.95)
    hit(A('L18+0.7'), .95, 2.4)
    anxious(A('L21-0.2'), A('L22-0.05'), bpm0=76, bpm1=112, lvl=.9, cluster=True)
    curious(A('L22-0.05'), A('E22+0.3'), bpm=108, prog=CUR_DRIVE, drive=True, motif_every=0, lvl=.85)
    relief(A('L23-0.2'), A('E23+0.4'), bpm=76, prog=REL_SOFT, lvl=.6, theme=False, choir=False)
    danger(A('L24-0.2'), A('W25:Our air-0.1'), bpm=112, lvl=.85, stabs=False, build=False)
    wonder(A('W25:Our air-0.1'), A('E25+0.3'), bpm=84, prog=WON, lvl=.7, theme=False)
    anxious(A('L26-0.2'), A('E26+0.3'), bpm0=78, bpm1=96, lvl=.75, riser=False)
    question(A('L27-0.2'), A('E27+1.0'))
    # rock 3: the monks' mystery
    mystery(A('L28-0.6'), A('E30-0.3'), lvl=.85, theme=True)
    anxious(A('W30:Did they-0.3'), A('L31-0.05'), bpm0=70, bpm1=108, lvl=.9)
    curious(A('L31-0.05'), A('L33-0.2'), bpm=100, prog=CUR_DRIVE, drive=True, motif_every=0, lvl=.85)
    hush(A('L33-0.2'), A('E33+0.3'), .3); hit(A('L33-0.15'), .5, 1.2)
    curious(A('L34-0.2'), A('E34+0.3'), bpm=100, prog=CUR, motif_every=0, lvl=.75)
    relief(A('L35-0.2'), A('E35+0.4'), bpm=64, prog=MYS, lvl=.65, theme=False, choir=True, gliss=False, minor=True)
    danger(A('L36-0.2'), A('E36+0.3'), bpm=112, lvl=.85, stabs=True)
    relief(A('L37-0.2'), A('E37+0.4'), bpm=70, prog=REL_SOFT, lvl=.6, theme=False, choir=False)
    question(A('L38-0.1'), A('E38+1.2'))
    # rock 4: Tycho, the dinosaurs (ancient awe)
    awe(A('L39-0.6'), A('E42+0.3'), lvl=.9, theme=True)
    hit(A('W40:really hit'), .9, 2.4)
    relief(A('L43-0.2'), A('E44+0.6'), bpm=64, prog=REL_SOFT, lvl=.8, theme=True, choir=True)
    curious(A('L45-0.2'), A('E45+0.3'), bpm=96, prog=CUR, motif_every=0, lvl=.75)
    mystery(A('L46-0.2'), A('E46+1.2'), lvl=.8, theme=False)
    # rock 5: the far side, building to the answer
    mystery(A('L47-0.6'), A('L50-0.2'), lvl=.8, theme=True)
    hit(A('L48+1.4'), .7, 1.8)
    anxious(A('L50-0.2'), A('L52-0.05'), bpm0=70, bpm1=124, lvl=1.0)
    hit(A('L52'), 1.0, 3.0)
    danger(A('L52+0.9'), A('W53:Did you-0.1'), bpm=120, lvl=.95, choir=True)
    curious(A('W53:Did you-0.1'), A('E53+0.8'), bpm=100, prog=CUR, motif_every=0, lvl=.7)
    # the tides: why the Moon leaves
    wonder(A('L54-0.3'), A('E54+0.4'), bpm=80, prog=WON, lvl=.85, theme=True)
    anxious(A('L55-0.2'), A('W55:So, you can-0.1'), bpm0=72, bpm1=100, lvl=.8, riser=True, cluster=True)
    relief(A('W55:So, you can-0.1'), A('E55+1.4'), bpm=66, prog=REL, lvl=1.0, theme=False, choir=True)
    mystery(A('L56-0.2'), A('E56+0.4'), lvl=.85, theme=False)
    hit(A('W56:The Earth'), .7, 1.6)
    # rock 6: Theia (our best scene): dread, the hit, the birth of the Moon
    anxious(A('L57-0.4'), A('L58-0.1'), bpm0=72, bpm1=104, lvl=1.0)
    danger(A('L58-0.1'), A('W58:collision-0.05'), bpm=126, lvl=1.0, choir=True)
    hit(A('W58:collision'), 1.0, 3.5)
    danger(A('W58:collision+1.4'), A('E58+0.4'), bpm=126, lvl=1.0, choir=True, build=False)
    relief(A('L59-0.4'), A('E59+0.6'), bpm=64, prog=REL, lvl=1.0, theme=True, choir=True)
    # inside the Moon, the newborn Moon
    curious(A('L60-0.2'), A('E61+0.3'), bpm=92, prog=CUR, motif_every=4, lvl=.75)
    wonder(A('L62-0.3'), A('E62+0.4'), bpm=72, prog=WON, lvl=.85, theme=True)
    bitter(A('L63-0.3'), A('E63+1.0'), lvl=.85, theme=True)
    # the end: bittersweet, the question, the tease, warm release
    bitter(A('L64-0.4'), A('E65+0.8'), lvl=.8, theme=True)
    curious(A('L66-0.2'), A('E66+1.2'), bpm=92, prog=CUR, motif_every=0, lvl=.6, harp=True)
    mystery(A('L67-0.3'), A('E67+0.3'), lvl=.7, theme=False)
    relief(A('E67+0.3'), TOTAL - .2, bpm=60, prog=REL_SOFT, lvl=.75, theme=True, choir=True, gliss=True)
    # ---- the editor's pass
    for x in ['L9-0.5', 'L17-0.5', 'L28-0.5', 'L39-0.5', 'L47-0.5', 'L57-0.5', 'title']:      # a swell into every reveal
        tt = A(x); SYN.append(('swell', tt - 1.7, tt, dict(lvl=1.0))); SYN.append(('boom', tt, tt + 2.0, dict(lvl=.55)))
    for x in ['L4', 'L8', 'L21', 'W30:Did they', 'L66']:                                     # sting, then the question lands in the quiet
        tt = A(x); SUCK.append((tt - .5, tt - .02)); hit(tt - .62, .5, .55)



# ------------------------------------------------------------------ MIDI + render
def write_midi(path):
    mf = mido.MidiFile(ticks_per_beat=480); tr = mido.MidiTrack(); mf.tracks.append(tr)
    tr.append(mido.MetaMessage('set_tempo', tempo=500000, time=0))           # 120 bpm: 1 s = 960 ticks
    msgs = []
    for ch in range(16):
        if ch == DRM: continue
        msgs.append((0, 0, mido.Message('program_change', channel=ch, program=PROG[ch])))
    for ch in range(16):
        msgs.append((0, 1, mido.Message('control_change', channel=ch, control=7, value=VOL[ch])))
        msgs.append((0, 1, mido.Message('control_change', channel=ch, control=91, value=REV[ch])))
        msgs.append((0, 1, mido.Message('control_change', channel=ch, control=93, value=20)))
    for t, d, ch, p, v in EV:
        msgs.append((t, 3, mido.Message('note_on', channel=ch, note=p, velocity=v)))
        msgs.append((t + d, 2, mido.Message('note_off', channel=ch, note=p, velocity=0)))
    ts = np.arange(0, TOTAL + 1, .04)
    for ch in range(16):
        e = np.zeros_like(ts)
        for pts in ENV.get(ch, []):
            xs, ys = zip(*pts); e = np.maximum(e, np.interp(ts, xs, ys, left=0, right=0))
        last = -1
        for t, v in zip(ts, e):
            val = int(round(min(1, v) * 127))
            if val != last: msgs.append((t, 1, mido.Message('control_change', channel=ch, control=11, value=val))); last = val
    msgs.sort(key=lambda m: (m[0], m[1])); now = 0
    for t, _, m in msgs:
        tick = int(round(t * 960)); m.time = max(0, tick - now); now = max(now, tick); tr.append(m)
    mf.save(path)


def synth_layers(N, only=None, skip=()):
    out = np.zeros((N, 2), np.float32); rng = np.random.default_rng(3)
    for kind, a, b, P in SYN:
        if (only and kind not in only) or kind in skip: continue
        i0, i1 = int(a * SR), min(N, int(b * SR))
        if i1 <= i0: continue
        t = np.arange(i1 - i0) / SR
        if kind == 'heart':
            for bt, v in P['beats']:
                for off, g in ((0, 1.0), (.2, .55)):
                    j = int((bt + off) * SR); n = int(.35 * SR)
                    if j + n >= N: continue
                    tt = np.arange(n) / SR; f = 46 + 40 * np.exp(-tt / .03)
                    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / .09) * (1 - np.exp(-tt / .003))
                    out[j:j + n] += (y * g * v * P['lvl'] * .9)[:, None]
        elif kind == 'shepard':
            L = len(t); y = np.zeros(L, np.float32); per = 5.0
            for k in range(8):
                oc = k + (t / per) % 1.0; f = 27.5 * 2 ** oc
                amp = np.exp(-((np.log2(f / 440.0)) ** 2) / (2 * 1.1 ** 2))
                ph = 2 * np.pi * np.cumsum(f) / SR
                y += (amp * (np.sin(ph) * .6 + np.sin(2 * ph) * .15)).astype(np.float32)
            ramp_ = np.clip(t / max(1e-3, (b - a)), 0, 1) ** 1.5; fade = np.minimum(1, np.minimum(t / .8, (t[-1] - t) / .3 + 1e-3))
            y *= .12 * P['lvl'] * (.3 + .7 * ramp_) * fade
            out[i0:i1, 0] += y; out[i0:i1, 1] += np.roll(y, 240)
        elif kind == 'pulse':
            bpm, prog, div = P['bpm'], P['prog'], P['div']; beat = 60.0 / bpm; stepd = beat * 4 / div
            rock = sum(1 for x in ('L9', 'L17', 'L28', 'L39', 'L47', 'L57') if a >= at(x) - 1)     # energy rises rock by rock
            lvl = (.55 + .07 * rock) * (1.0 if div == 16 else .8)
            nsteps = int((b - a) / stepd); bar_len = 4 * beat
            for k in range(nsteps):
                tt = a + k * stepd; bi = int((tt - a) / bar_len); r, q = prog[bi % len(prog)]
                tones = voicing(r, q, 62, 81); seq = tones + tones[-2:0:-1]; p = seq[k % len(seq)]
                f0 = 440.0 * 2 ** ((p - 69) / 12.0); n = int(.22 * SR); j = int(tt * SR)
                if j + n >= N: break
                tl = np.arange(n) / SR; e = np.exp(-tl / .085) * (1 - np.exp(-tl / .003))
                u = (tt - a) / max(b - a, 1e-3); cut = 900 + 2600 * u + 500 * rock
                y = np.zeros(n, np.float32)
                for h in range(1, 11):
                    if f0 * h > 9000: break
                    y += (np.sin(2 * np.pi * f0 * h * tl) + .6 * np.sin(2 * np.pi * f0 * 1.004 * h * tl)) / h * math.exp(-f0 * h / cut)
                acc = 1.0 if k % 4 == 0 else .7
                fade = min(1.0, (tt - a) / 1.2, (b - tt) / .8)
                y *= e * .05 * lvl * acc * max(fade, 0)
                out[j:j + n, 0] += y; dj = j + int(3 * stepd * SR)          # ping-pong echo
                if dj + n < N: out[dj:dj + n, 1] += y * .55
                out[j:j + n, 1] += y * .35
                if k % (div // 4) == 0:                                     # a soft sub pulse on each beat
                    fs = 440.0 * 2 ** ((nn(r, 1) - 69) / 12.0); ns = int(.3 * SR)
                    if j + ns < N:
                        ts_ = np.arange(ns) / SR; ys = np.sin(2 * np.pi * fs * ts_) * np.exp(-ts_ / .12) * (1 - np.exp(-ts_ / .004)) * .09 * lvl * max(fade, 0)
                        out[j:j + ns] += ys[:, None]
        elif kind == 'swell':                                               # reverse-cymbal style riser into a downbeat
            n = i1 - i0; tl = np.arange(n) / SR; u = tl / max(tl[-1], 1e-3)
            noise = rng.standard_normal(n).astype(np.float32)
            import scipy.signal as ss_
            bl, al_ = ss_.butter(2, [300 / (SR / 2), 9000 / (SR / 2)], btype='band'); noise = ss_.lfilter(bl, al_, noise).astype(np.float32)
            env_ = u ** 3.2; ton = np.sin(2 * np.pi * np.cumsum(110 * 2 ** (u * 2.5)) / SR) * .5
            y = (noise * .55 + ton) * env_ * .22 * P['lvl']
            out[i0:i1, 0] += y; out[i0:i1, 1] += np.roll(y, 300)
        elif kind == 'boom':
            n = int(3.0 * SR); j = i0
            if j + n >= N: n = N - j - 1
            tt = np.arange(n) / SR; f = 32 + 25 * np.exp(-tt / .15)
            y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / .9) * (1 - np.exp(-tt / .004))
            out[j:j + n] += (y * .7 * P['lvl'])[:, None]
    return out


def ir(seconds=3.2):
    n = int(seconds * SR); t = np.arange(n) / SR; rng = np.random.default_rng(9)
    e = np.exp(-t / (seconds / 6.9)) * (1 - np.exp(-t / .01))
    l = rng.standard_normal(n) * e; r = rng.standard_normal(n) * e
    import scipy.signal as ss
    b, a_ = ss.butter(2, 6000 / (SR / 2)); l = ss.lfilter(b, a_, l); r = ss.lfilter(b, a_, r)
    return (np.stack([l, r], 1) / np.sqrt((l ** 2).sum())).astype(np.float32)


def main(out):
    import soundfile as sf, scipy.signal as ss, pyloudnorm as pyln
    score(); mid = out.replace('.wav', '.mid'); write_midi(mid)
    raw = out.replace('.wav', '.raw.wav')
    subprocess.run(['fluidsynth', '-ni', '-q', '-g', '0.45', '-r', str(SR), '-o', 'synth.reverb.room-size=0.82', '-o', 'synth.reverb.width=1.0',
                    '-o', 'synth.reverb.level=0.75', '-o', 'synth.chorus.active=0', '-o', 'synth.polyphony=512',
                    '-F', raw, SF2, mid], check=True)
    x, sr = sf.read(raw, dtype='float32'); assert sr == SR
    N = int(TOTAL * SR) + SR; x = np.pad(x, ((0, max(0, N - len(x))), (0, 0)))[:N]
    syn = synth_layers(N, skip=('pulse', 'swell'))
    mod = synth_layers(N, only=('pulse', 'swell'))
    # the modern layer sits 6 dB under the orchestra in the curious sections (self-calibrated)
    idx = np.concatenate([np.arange(int(a * SR), int(b * SR)) for a, b, m in CUES if m == 'curious'])
    ro = np.sqrt((x[idx] ** 2).mean()) + 1e-9; rp = np.sqrt((mod[idx] ** 2).mean()) + 1e-9
    gmod = 10 ** (-6 / 20) * ro / rp
    h = ir(); wet = np.stack([ss.fftconvolve(x[:, k], h[:, k])[:N] for k in range(2)], 1)
    y = x + .22 * wet + syn * .16 + mod * gmod
    # level automation: every cue brought to its mood's target (RMS over the cue, hits excluded from the measurement)
    hits = [(a, b) for k, a, b, P in SYN if k == 'boom']
    g = np.ones(N, np.float32); mono = y.mean(1)
    for a, b, mood in CUES:
        i0, i1 = int(a * SR), min(N, int(b * SR))
        if i1 - i0 < SR // 4: continue
        mask = np.ones(i1 - i0, bool)
        for ha, hb in hits:
            ja, jb = max(i0, int(ha * SR)), min(i1, int((ha + 1.5) * SR))
            if jb > ja: mask[ja - i0:jb - i0] = False
        seg = mono[i0:i1][mask] if mask.sum() > SR // 8 else mono[i0:i1]
        lv = 20 * np.log10(np.sqrt((seg ** 2).mean()) + 1e-9)
        g[i0:i1] = 10 ** (np.clip(TARGET[mood] - lv, -30, 24) / 20)
    for ha, hb in hits:                                    # hits keep the level of the cue before them, not boosted further
        ja = int(ha * SR); g[ja:int(hb * SR)] = np.minimum(g[ja:int(hb * SR)], g[max(0, ja - SR // 2)])
    for sa, sb in SUCK:                                       # near-silence before a question
        g[int(sa * SR):int(sb * SR)] *= .06
    k = int(.12 * SR); g = np.convolve(g, np.ones(k) / k, mode='same').astype(np.float32)
    y = y * g[:, None]
    # hits ride on top at a fixed level
    for ha, hb in hits:
        pass
    meter = pyln.Meter(SR); lu = meter.integrated_loudness(y)
    y *= 10 ** ((-16.0 - lu) / 20)
    y = np.tanh(y * 1.1) / 1.1                            # soft-clip the biggest hits
    pk = np.abs(y).max()
    if pk > .97: y *= .97 / pk
    sf.write(out, y.astype(np.float32), SR, subtype='PCM_24')
    print('pulse gain', round(float(gmod), 3)); print('score', out, f'{lu:.1f} LUFS raw -> -16, notes {len(EV)}, synth layers {len(SYN)}')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'out', 'score-v33.wav'))
