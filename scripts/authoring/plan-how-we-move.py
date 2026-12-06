"""Short: "How We REALLY Move Through Space" (6 Dec 2026).
Script, fact check and competitor check: project doc claude/next-short-how-we-really-move-v2.md.

Picture = three footage sequences in the backdrop (global frame = story frame):
  0-15 s    scripts/helix/render-helix.py      myth vortex -> real 60-degree helix; Earth fastest June 2, slowest Dec 2
  15-20 s   scripts/gaiasky/flight-earth-spin.py  real Earth (Gaia Sky), camera circling westward 50 degrees
  20-31.5 s scripts/helix/render-galaxy-lap.py  zoom out to the Milky Way (NASA/JPL-Caltech PIA10748), one lap traced

Usage: python3 scripts/authoring/plan-how-we-move.py --script-only
       python3 scripts/scratch-narration.py stories/how-we-move.json jobs/hwm-scratch-1 --speed 0.86
       python3 scripts/authoring/plan-how-we-move.py
Render with --caption-style config/caption-styles/shorts-punch.json (no --music flag).
"""
import json, math, pathlib, re, sys
from datetime import date
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from recipes import *  # noqa: F401,F403

ROOT = pathlib.Path(__file__).resolve().parents[2]
SID = 'how-we-move'
STORY = ROOT / f'stories/{SID}.json'
FPS = 30
TOTAL = 35.1   # fitted to the ElevenLabs take (34.83 s natural, beats at its own line starts)
T_EARTH, T_GAL = 15.45, 20.6   # cuts on the first word of b5 and b6 (take times 15.45, 20.57)
EARTH_KMS_NOW = 217                    # Earth's speed through the galaxy in early December
TITLE = 'How We REALLY Move Through Space'
TOPIC = ("The vortex picture of the solar system is half right: Earth does not trail behind the Sun; it circles it in a plane "
         "about 60 degrees from the direction of travel. Earth's speed through the galaxy peaks near June 2 (~247 km/s) and "
         "is lowest near December 2 (~217 km/s). One lap of the galaxy takes ~225 million years.")
BEATS = [  # (id, start seconds, intent, line); checked with the gahanarka-script-writing checklist (6 Dec 2026)
    ('b1', 0.0, 'hook', "You've seen this. It gets Earth wrong."),
    ('b2', 2.63, 'payoff', "Earth doesn't trail the Sun. It laps it. Guess when it's slowest."),
    ('b3', 7.22, 'payoff', "In June, it's fastest: 247 kilometres a second."),
    ('b4', 12.39, 'payoff', 'And this week? Its slowest of the year.'),
    ('b5', 15.46, 'payoff', "Even at its slowest, you've moved thousands of kilometres since pressing play."),
    ('b6', 20.58, 'payoff', 'But zoom out: one lap of the galaxy takes 225 million years.'),
    ('b7', 27.43, 'payoff', 'Last time we were here, dinosaurs had only just appeared.'),
    ('b8', 31.54, 'closing', 'You have never been in the same place twice.'),
]


def phrases(text, limit=22):
    out, cur = [], ''
    for w in text.split():
        if cur and len(cur) + 1 + len(w) > limit: out.append(cur); cur = w
        else: cur = (cur + ' ' + w).strip()
        if re.search(r'[.!?…:,]$', cur): out.append(cur); cur = ''
    return out + ([cur] if cur else [])


def write_story():
    beats = []
    for bid, start, intent, text in BEATS:
        ph = phrases(text)
        beats.append({'id': bid, 'sceneId': f'hwm-{bid}', 'intent': intent, 'narration': ' '.join(ph), 'phrases': ph,
                      'phraseSpeakers': ['narrator'] * len(ph), 'startSeconds': start})
    story = {'schemaVersion': '1.0', 'id': SID, 'title': TITLE, 'topic': TOPIC, 'language': 'en-US',
             'targetAudience': 'English-speaking science-curious viewers aged 16-35', 'durationSeconds': round(TOTAL + .3, 3),
             'padToSeconds': TOTAL, 'storyboard': f'storyboards/{SID}.json', 'beats': beats}
    STORY.write_text(json.dumps(story, indent=1, ensure_ascii=False) + '\n')
    return story


if __name__ == '__main__' and '--script-only' in sys.argv:
    s = write_story()
    print('wrote', STORY.name, len(s['beats']), 'beats,', sum(len(b['narration'].split()) for b in s['beats']), 'words,',
          sum(len(b['narration']) for b in s['beats']), 'characters')
    sys.exit(0)

# ------------------------------------------------------------------ storyboard
HX = json.loads((ROOT / 'assets/footage/how-we-move/camera.json').read_text())['frames']
GL = json.loads((ROOT / 'assets/footage/how-we-move-galaxy/camera.json').read_text())['frames']
write_story()
ep = Episode(str(STORY), 'tall'); F = ep.F; W, H = F['W'], F['H']
ep.theme = 'photo-night'
ep.F['primary'] = 1.0
ep.deviation_tolerance = .3
GOLD, SKY, LIGHT = '#ffd25e', '#9fd4ff', '#eef1f8'
S = lambda sec: int(round(sec * FPS))
G = S(T_GAL)


def fade(a, b, inn=.25, out=.3, peak=1):
    if out <= .05: return track((0, 0), (S(a), 0), (S(a + inn), peak))   # stays to the end
    return track((0, 0), (S(a), 0), (S(a + inn), peak), (S(b - out), peak), (S(b), 0))


def hx_path(k, a, b, step=1):
    return [{'frame': r['f'], 'x': r[k][0], 'y': r[k][1]} for r in HX[S(a):S(b) + 1:step]]


def gl_path(k, a, b, step=2):
    return [{'frame': G + r['f'], 'x': r[k][0], 'y': r[k][1]} for r in GL[S(a - T_GAL):S(b - T_GAL) + 1:step]]


backdrop_layers = [
    {'id': 'helix', 'footage': {'dir': 'footage/how-we-move', 'prefix': 'f_', 'digits': 5, 'ext': 'jpg', 'count': len(HX), 'start': 0},
     'opacity': track((0, 1), (S(T_EARTH - .25), 1), (S(T_EARTH + .1), 0))},
    {'id': 'earth', 'footage': {'dir': 'footage/earth-spin', 'prefix': 'f_', 'digits': 5, 'ext': 'jpg', 'count': 180, 'start': S(T_EARTH - .25)},
     'opacity': track((0, 0), (S(T_EARTH - .25), 0), (S(T_EARTH + .1), 1), (S(T_GAL - .2), 1), (S(T_GAL), 0))},
    {'id': 'galaxy', 'footage': {'dir': 'footage/how-we-move-galaxy', 'prefix': 'f_', 'digits': 5, 'ext': 'jpg', 'count': len(GL), 'start': G},
     'opacity': track((0, 0), (G - 6, 0), (G, 1))},
    {'id': 'loop', 'footage': {'dir': 'footage/how-we-move', 'prefix': 'f_', 'digits': 5, 'ext': 'jpg', 'count': 1, 'start': 0},
     'opacity': track((0, 0), (S(34.95), 0), (S(35.37), 1))},
]
notes = []
TOP, SUB = 205, 268
# B1-B2: which picture is which (after 2 s: frame 0 carries only the caption).
notes.append({'id': 'myth', 'text': 'THE MYTH', 'x': W / 2, 'y': TOP, 'size': 52, 'anchor': 'middle', 'variant': 'plain',
              'color': '#ff7a6b', 'pop': True, 'opacity': fade(2.0, 3.4, .2, .25, .95)})
notes.append({'id': 'real', 'text': 'THE REAL SHAPE', 'x': W / 2, 'y': TOP, 'size': 48, 'anchor': 'middle', 'variant': 'plain',
              'color': GOLD, 'pop': True, 'opacity': fade(4.4, 7.0, .25, .25)})
notes.append({'id': 'tilt', 'text': 'orbit tilted ~60° to our path', 'x': W / 2, 'y': SUB, 'size': 32, 'anchor': 'middle', 'variant': 'plain',
              'color': LIGHT, 'pop': False, 'opacity': fade(4.8, 7.0, .3, .25, .8)})
# B3-B4: Earth's speed through the galaxy (progress device) and the month at Earth.
texts, last = [], None
for r in HX[S(7.0):S(T_EARTH) + 1]:
    t = f"Earth: {round(r['earthKms']):,} km/s"
    if t != last: texts.append({'frame': r['f'], 'text': t}); last = t
notes.append({'id': 'speed', 'text': texts[0]['text'], 'texts': texts, 'x': W / 2, 'y': TOP, 'size': 52, 'anchor': 'middle', 'variant': 'plain',
              'color': GOLD, 'pop': False, 'opacity': fade(7.1, T_EARTH, .3, .3)})
notes.append({'id': 'speedsub', 'text': 'through the galaxy', 'x': W / 2, 'y': SUB, 'size': 32, 'anchor': 'middle', 'variant': 'plain',
              'color': LIGHT, 'pop': False, 'opacity': fade(7.3, T_EARTH, .3, .3, .8)})
mtexts, last = [], None
for r in HX[S(7.4):S(T_EARTH) + 1]:
    t = date.fromisoformat(r['date']).strftime('%B').upper()
    if t != last: mtexts.append({'frame': r['f'], 'text': t}); last = t
notes.append({'id': 'month', 'text': mtexts[0]['text'], 'texts': mtexts, 'x': 540, 'y': 900, 'variant': 'ring', 'size': 36, 'color': SKY,
              'pop': False, 'path': hx_path('earth', 7.4, T_EARTH), 'ring': {'radius': 26, 'width': 3}, 'anchor': 'start', 'opacity': fade(7.6, T_EARTH - .1, .3, .3)})
notes.append({'id': 'level', 'text': 'level of the Sun', 'x': 178, 'y': 612, 'size': 28, 'anchor': 'start', 'variant': 'plain',
              'color': '#ffe2b0', 'pop': False, 'opacity': fade(7.6, 15.1, .4, .4, .75)})
notes.append({'id': 'squeeze', 'text': 'Paths computed from real orbits · loops squeezed for clarity', 'x': W / 2, 'y': 1530, 'size': 26,
              'anchor': 'middle', 'variant': 'plain', 'color': LIGHT, 'pop': False, 'opacity': fade(4.0, T_EARTH, .4, .3, .55)})
# B5: how far you have moved since pressing play (at Earth's December speed).
dtexts, last = [], None
for fr in range(S(T_EARTH), G + S(.4) + 1, 2):
    km = EARTH_KMS_NOW * fr / FPS
    t = f"{int(round(km, -1)):,} km"
    if t != last: dtexts.append({'frame': fr, 'text': t}); last = t
notes.append({'id': 'moved', 'text': dtexts[0]['text'], 'texts': dtexts, 'x': W / 2, 'y': TOP, 'size': 60, 'anchor': 'middle', 'variant': 'plain',
              'color': GOLD, 'pop': False, 'opacity': fade(T_EARTH + .1, T_GAL + .3, .25, .3)})
notes.append({'id': 'movedsub', 'text': 'travelled since you pressed play', 'x': W / 2, 'y': SUB + 8, 'size': 32, 'anchor': 'middle', 'variant': 'plain',
              'color': LIGHT, 'pop': False, 'opacity': fade(T_EARTH + .3, T_GAL + .3, .3, .3, .85)})
notes.append({'id': 'credit0', 'text': 'Earth: Gaia Sky · ESA/Gaia DR4 stars', 'x': W / 2, 'y': 1530, 'size': 26, 'anchor': 'middle',
              'variant': 'plain', 'color': LIGHT, 'pop': False, 'opacity': fade(T_EARTH + .4, T_GAL - .1, .4, .3, .55)})
# B6-B8: the galaxy. "You are here" on the Sun; the lap counter while the gold line goes round.
# "US": a gold label riding the gold dot (on the Sun, then around the lap, then back). Short 27 used a "YOU ARE HERE"
# ring on the Sun; this marker is deliberately different (compliance checklist: every real-data Short looks new).
us_path = [{'frame': q['frame'], 'x': round(q['x'] + 26, 1), 'y': round(q['y'] + 12, 1)} for q in gl_path('head', 21.0, 33.2)]
notes.append({'id': 'us', 'text': 'US', 'x': us_path[0]['x'], 'y': us_path[0]['y'], 'size': 40, 'anchor': 'start', 'variant': 'plain',
              'color': GOLD, 'pop': True, 'path': us_path, 'opacity': fade(21.2, 33.1, .3, .4)})
ltexts, last = [], None
for r in GL[S(24.5 - T_GAL):S(TOTAL + .2 - T_GAL) + 1:2]:
    t = f"{int(225 * r['lap'])} million years"
    if t != last: ltexts.append({'frame': G + r['f'], 'text': t}); last = t
notes.append({'id': 'lap', 'text': ltexts[0]['text'], 'texts': ltexts, 'x': W / 2, 'y': TOP, 'size': 54, 'anchor': 'middle', 'variant': 'plain',
              'color': GOLD, 'pop': False, 'opacity': fade(24.6, 33.6, .3, .5)})
# "dinosaurs" is spoken in b7, so it is shown too (checklist: every spoken noun on screen)
notes.append({'id': 'lapsub', 'text': 'one lap of the Milky Way', 'texts': [{'frame': S(24.8), 'text': 'one lap of the Milky Way'},
              {'frame': S(27.6), 'text': 'last time here: the first dinosaurs'}], 'x': W / 2, 'y': SUB, 'size': 34, 'anchor': 'middle', 'variant': 'plain',
              'color': LIGHT, 'pop': False, 'opacity': fade(24.8, 33.6, .3, .5, .9)})
notes.append({'id': 'credit', 'text': "Milky Way: artist's illustration · NASA/JPL-Caltech", 'x': W / 2, 'y': 1530, 'size': 26, 'anchor': 'middle',
              'variant': 'plain', 'color': LIGHT, 'pop': False, 'opacity': fade(21.6, 33.2, .5, .5, .55)})
for n in notes:
    if 'path' in n:
        if not n['path']: raise SystemExit(f"{n['id']}: empty path")
        n['x'], n['y'] = n['path'][0]['x'], n['path'][0]['y']
ep._backdrop = {'id': 'backdrop', 'width': W, 'height': H, 'layers': backdrop_layers, 'annotations': notes}

# Music: Singularity from 123.8 s, so its lift (track 144.4 s) lands on the galaxy cut (20.6 s); it drops out under the last line.
ep.music([('b1', 'assets/music/6-space-singularity.mp3', 123.8)], dropouts=[('b8', 0, 3.8)], gain_db=-7.5, target_lufs=-14, duck_ratio=3.0)
ep._audio['dropoutFloorDb'] = -30
ep._audio['musicCues'][0]['loop'] = False


def blank(bid):
    return explain([], [Prop(prop(f'hold-{bid}', 'bigword', .5, .5, .01, text='.', color='#000000', opacity=track((0, 0))), None)], [], camera_preset=None)


SOUNDS = {'b2': [('whoosh', S(.6), -22)], 'b5': [('whoosh', -6, -22)]}
for bid, *_ in BEATS:
    plan = blank(bid); plan['sounds'] = SOUNDS.get(bid, [])
    ep.scene(bid, plan)

if __name__ == '__main__':
    path, board = ep.write(None)
    board['backdrop'] = {'group': 'backdrop'}
    board['background'] = '#000000'
    for d in board.get('audio', {}).get('musicDropouts', []):   # beat starts sit on the take's word times (not whole frames)
        if 'frame' in d: d['frame'] = int(round(d['frame']))
    for sc in board['scenes']:
        bid = sc['id'].removeprefix('hwm-')
        sc['sounds'] = [{'sound': n, 'frame': max(0, f), 'gainDb': g} for n, f, g in SOUNDS.get(bid, [])]
    path.write_text(json.dumps(board, indent=2, ensure_ascii=False) + '\n')
    print('wrote', path.name, sum(s['durationFrames'] for s in board['scenes']), 'frames')
