"""Short 29: "Our Saptarishi Is Falling Apart" (6 Dec 2026). Script V5 (91/100): Claude Doc "Short 29 · Our Saptarishi Is
Falling Apart - Script V5"; facts in docs/research and the doc's fact-check table.

Picture: one footage sequence, assets/footage/saptarishi (scripts/gaiasky/flight-saptarishi.py -> composite-saptarishi.py),
real Gaia Sky sky with Hipparcos star motions; glows, lines and star labels are baked in by the compositor.
This script writes the story, the storyboard (keyword captions + year counter + credits + music) and timing.json, which
the compositor uses so the picture cuts land on the narration.

Usage: python3 scripts/authoring/plan-saptarishi.py --script-only     (story only, for narration)
       python3 scripts/authoring/plan-saptarishi.py --timing-only     (writes assets/footage/saptarishi-timing.json)
       python3 scripts/authoring/plan-saptarishi.py                   (needs assets/footage/saptarishi/stars.json)
Render with --caption-style config/caption-styles/shorts-low.json.
"""
import json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from recipes import *  # noqa: F401,F403

ROOT = pathlib.Path(__file__).resolve().parents[2]
SID = 'saptarishi'
STORY = ROOT / f'stories/{SID}.json'
FPS = 30
TITLE = 'Our Saptarishi Is Falling Apart'
TOPIC = ("The Saptarishi (Big Dipper) changes shape over tens of thousands of years: Dubhe (Kratu) and Alkaid (Marichi) are not "
         "members of the Ursa Major Moving Group, while the other five travel together. Mizar (Vashishtha) and Alcor (Arundhati), "
         "the pair shown to newlyweds at Hindu weddings, stay side by side. Star motions: Hipparcos (van Leeuwen 2007).")
# (id, start seconds, intent, line). Starts are refitted to the narration take's own word times.
BEATS = [
    ('b1', 0.0, 'hook', "Our Saptarishi is falling apart. Two stars stay side by side. Guess which."),
    ('b2', 6.30, 'payoff', "First, two outsiders: Kratu and Marichi are farther away, on their own path."),
    ('b3', 12.31, 'payoff', "The other five were born together, before the dinosaurs."),
    ('b4', 15.84, 'payoff', "Run time back: our ancestors saw a different shape. Run it forward: the outsiders pull it apart."),
    ('b5', 22.95, 'payoff', "But look at Vashishtha. The faint star beside him is shown to newlyweds at Hindu weddings."),
    ('b6', 29.43, 'closing', "A hundred thousand years on, still side by side: Vashishtha and Arundhati."),
]
# word anchors inside lines (seconds after the beat start, refitted from the take): "Two stars", "Kratu", "five", "forward", "Arundhati"
TOTAL = 37.0   # ElevenLabs take sap-eleven-1: 35.57 s natural; beats at its own line starts
ANCHORS = {'two': 2.53, 'kratu': 1.92, 'forward': 3.89, 'arundhati': 4.87}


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
        beats.append({'id': bid, 'sceneId': f'sap-{bid}', 'intent': intent, 'narration': ' '.join(ph), 'phrases': ph,
                      'phraseSpeakers': ['narrator'] * len(ph), 'startSeconds': start})
    story = {'schemaVersion': '1.0', 'id': SID, 'title': TITLE, 'topic': TOPIC, 'language': 'en-US',
             'targetAudience': 'Curious adults 25-44, English-speaking, many in India', 'durationSeconds': round(TOTAL + .3, 3),
             'padToSeconds': TOTAL, 'storyboard': f'storyboards/{SID}.json', 'beats': beats}
    STORY.write_text(json.dumps(story, indent=1, ensure_ascii=False) + '\n')
    return story


B = {bid: start for bid, start, *_ in BEATS}
# picture cuts in story seconds (read by composite-saptarishi.py)
TIMING = {
    'A0': 0.0, 'B0': B['b1'] + ANCHORS['two'] - .15, 'C0': B['b2'], 'D0': B['b4'], 'E0': B['b5'],
    'F0': B['b6'], 'END': TOTAL,
    'lab_out': B['b2'] + ANCHORS['kratu'] - .1, 'group': B['b3'], 'lab_future': B['b4'] + ANCHORS['forward'],
    'vash': B['b5'] + .9, 'arun': B['b6'] + ANCHORS['arundhati'] - .1,
}
TIMING = {k: round(v, 3) for k, v in TIMING.items()}

if __name__ == '__main__' and '--script-only' in sys.argv:
    s = write_story()
    print('wrote', STORY.name, len(s['beats']), 'beats,', sum(len(b['narration'].split()) for b in s['beats']), 'words,',
          sum(len(b['narration']) for b in s['beats']) + len(s['beats']) - 1, 'characters')
    sys.exit(0)
if __name__ == '__main__' and '--timing-only' in sys.argv:
    (ROOT / 'assets/footage/saptarishi-timing.json').write_text(json.dumps(TIMING, indent=1) + '\n')
    print(json.dumps(TIMING)); sys.exit(0)

# ------------------------------------------------------------------ storyboard
SJ = json.loads((ROOT / 'assets/footage/saptarishi-comp/stars.json').read_text())
if abs(SJ['timing']['END'] - TIMING['END']) > .01 or SJ['timing'].get('D0') != TIMING['D0']:
    raise SystemExit('footage was composited with different timing: re-run composite-saptarishi.py with --timing')
FR = SJ['frames']
write_story()
ep = Episode(str(STORY), 'tall'); F = ep.F; W, H = F['W'], F['H']
ep.theme = 'photo-night'
ep.F['primary'] = 1.0
ep.deviation_tolerance = .3
GOLD, LIGHT = '#ffd25e', '#eef1f8'
S = lambda sec: int(round(sec * FPS))
T = TIMING


def fade(a, b, inn=.25, out=.3, peak=1):
    if b >= TOTAL - .05: return track((0, 0), (S(a), 0), (S(a + inn), peak)) if a > 0 else track((0, peak))
    if a <= 0: return track((0, peak), (S(b - out), peak), (S(b), 0))
    return track((0, 0), (S(a), 0), (S(a + inn), peak), (S(b - out), peak), (S(b), 0))


backdrop_layers = [
    {'id': 'sky', 'footage': {'dir': 'footage/saptarishi-comp', 'prefix': 'f_', 'digits': 5, 'ext': 'jpg', 'count': len(FR), 'start': 0},
     'opacity': track((0, 1))},
]
TOP, SUB = 205, 282
notes = []
def caption(i, text, a, b, color=GOLD, size=60, y=TOP):
    notes.append({'id': i, 'text': text, 'x': W / 2, 'y': y, 'size': size, 'anchor': 'middle', 'variant': 'plain', 'color': color,
                  'pop': a > 0, 'opacity': fade(a, b, .2, .25)})
caption('name', 'SAPTARISHI · BIG DIPPER', 0, 1.5, color='#ffffff', size=56)
caption('myth', 'FIXED FOREVER?', 1.5, T['B0'] + .55, size=60)
caption('which', 'WHICH TWO?', T['B0'] + .55, T['C0'] + .6, size=64)
caption('out', 'TWO OUTSIDERS', T['lab_out'], T['group'], size=58)
caption('born', 'BORN TOGETHER', T['group'] + .2, T['D0'], size=58)
caption('ances', 'OUR ANCESTORS SAW THIS', T['D0'] + 2.4, T['lab_future'], size=54)
caption('apart', 'TORN APART', T['lab_future'] + .2, T['E0'], size=60)
caption('pair', 'STILL SIDE BY SIDE', T['F0'] + .3, TOTAL - .9, size=58)
# year counter: the progress device, on screen from frame 0
def year_text(y):
    d = y - 2026
    if abs(d) < 150: return 'TODAY'
    n = f"{round(abs(d), -3):,.0f}" if abs(d) >= 1000 else f"{round(abs(d), -2):,.0f}"
    return f"{n} YEARS AGO" if d < 0 else f"{n} YEARS FROM NOW"
texts, last = [], None
for r in FR[::2]:
    t = year_text(r['year'])
    if t != last: texts.append({'frame': r['f'], 'text': t}); last = t
notes.append({'id': 'year', 'text': texts[0]['text'], 'texts': texts, 'x': W / 2, 'y': SUB, 'size': 36, 'anchor': 'middle', 'variant': 'plain',
              'color': LIGHT, 'pop': False, 'opacity': track((0, .85))})
notes.append({'id': 'credit', 'text': 'Star motions: ESA Hipparcos · sky: Gaia Sky', 'x': W / 2, 'y': 1700, 'size': 24, 'anchor': 'middle',
              'variant': 'plain', 'color': LIGHT, 'pop': False, 'opacity': fade(T['C0'] + 1.0, T['D0'] - .2, .4, .4, .55)})
ep._backdrop = {'id': 'backdrop', 'width': W, 'height': H, 'layers': backdrop_layers, 'annotations': notes}

# Music: calm and respectful (Event Horizon), drops out under the last line so the payoff lands in near-silence.
ep.music([('b1', 'assets/music/6-space-event-horizon.mp3', 0.0)], dropouts=[('b6', 0, min(4.0, TOTAL - B['b6']))], gain_db=-8.0, target_lufs=-14, duck_ratio=3.0)
ep._audio['dropoutFloorDb'] = -26
ep._audio['musicCues'][0]['loop'] = False


def blank(bid):
    return explain([], [Prop(prop(f'hold-{bid}', 'bigword', .5, .5, .01, text='.', color='#000000', opacity=track((0, 0))), None)], [], camera_preset=None)


SOUNDS = {'b2': [('whoosh', S(.1), -22)], 'b4': [('whoosh', S(.1), -24)]}
for bid, *_ in BEATS:
    plan = blank(bid); plan['sounds'] = SOUNDS.get(bid, [])
    ep.scene(bid, plan)

if __name__ == '__main__':
    path, board = ep.write(None)
    board['backdrop'] = {'group': 'backdrop'}
    board['background'] = '#000000'
    for d in board.get('audio', {}).get('musicDropouts', []):
        if 'frame' in d: d['frame'] = int(round(d['frame']))
    for sc in board['scenes']:
        bid = sc['id'].removeprefix('sap-')
        sc['sounds'] = [{'sound': n, 'frame': max(0, f), 'gainDb': g} for n, f, g in SOUNDS.get(bid, [])]
    for sc in board['scenes']:
        for k in ('durationFrames', 'animationDurationFrames'):
            if k in sc: sc[k] = int(round(sc[k]))
    path.write_text(json.dumps(board, indent=2, ensure_ascii=False) + '\n')
    print('wrote', path.name, sum(s['durationFrames'] for s in board['scenes']), 'frames')
