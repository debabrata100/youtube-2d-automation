"""Short 30: "Our Galaxy Could End Like This (Part 2)" (12 Dec 2026). Script v4: Project doc
claude/next-short-part2-beyond-milky-way.md (fact check: Sawala et al. 2025; Wu et al. 2026, arXiv:2603.22863).

Picture: frame 0 night sky + Hubble 2025 M31 close-up (scripts/andromeda/photo_scenes.py) and the orbit scenes from a
simplified model (scripts/andromeda/orbit_model.py, orbit_stills.py); rendered to a footage sequence later.
This script writes the story and a first storyboard (placeholder picture) so narration can be planned.

Usage: python3 scripts/authoring/plan-andromeda.py            (story + storyboard)
"""
import json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from recipes import *  # noqa: F401,F403

ROOT = pathlib.Path(__file__).resolve().parents[2]
SID = 'andromeda-part2'
STORY = ROOT / f'stories/{SID}.json'
FPS = 30
TITLE = 'A Trillion Stars Are Falling Toward Us (Part 2)'
TOPIC = ("Andromeda falls toward the Milky Way at about 110 km/s; whether they merge depends on its sideways motion. Sawala et al. "
         "2025 (Nature Astronomy): ~50% chance of a merger within 10 billion years; Wu et al. 2026 (ApJL), with a smaller Gaia-based "
         "sideways speed: 90% in their main model, still inconclusive. Gaia DR4 (Dec 2026) is expected to help.")
# (id, estimated start s at ~12.5 characters/s, intent, line). Starts are refitted to the narration take's own times.
BEATS = [   # script v8 (12 Dec 2026): Project doc claude/next-short-part2-beyond-milky-way.md
    ('b1', 0.0, 'hook', "A trillion stars are falling toward us right now."),
    ('b2', 2.68, 'payoff', "Our neighbour galaxy, Andromeda. Will it hit? One tiny sideways drift decides."),
    ('b3', 8.81, 'payoff', "Drift fast, we miss. Drift slow, we crash. Guess which."),
    ('b4', 13.76, 'payoff', "Last year, astronomers measured a fast drift. Coin flip."),
    ('b5', 18.12, 'payoff', "This year? Slower. Ninety percent crash."),
    ('b6', 21.57, 'closing', "In five billion years... this could be your night sky."),
]
PHRASES = {}
TOTAL = 25.8   # take andromeda-eleven-v8 (f9fZ5PmjvSLpWPhYqJtg): 25.73 s; beat starts = the take's own line starts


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
        ph = PHRASES.get(bid) or phrases(text)
        beats.append({'id': bid, 'sceneId': f'and-{bid}', 'intent': intent, 'narration': ' '.join(ph), 'phrases': ph,
                      'phraseSpeakers': ['narrator'] * len(ph), 'startSeconds': start})
    story = {'schemaVersion': '1.0', 'id': SID, 'title': TITLE, 'topic': TOPIC, 'language': 'en-US',
             'targetAudience': 'Curious adults 25-44, English-speaking, many in India', 'durationSeconds': round(TOTAL + .3, 3),
             'padToSeconds': TOTAL, 'storyboard': f'storyboards/{SID}.json', 'beats': beats}
    STORY.write_text(json.dumps(story, indent=1, ensure_ascii=False) + '\n')
    return story


write_story()
ep = Episode(str(STORY), 'tall'); F = ep.F; W, H = F['W'], F['H']
ep.theme = 'photo-night'
ep.F['primary'] = 1.0
ep.deviation_tolerance = .3
ep._backdrop = {'id': 'backdrop', 'width': W, 'height': H, 'layers': [{'id': 'picture', 'footage': {'dir': 'footage/andromeda-part2', 'prefix': 'f_', 'digits': 5, 'ext': 'jpg', 'count': int(TOTAL * FPS), 'start': 0}, 'opacity': track((0, 1))}], 'annotations': []}


def blank(bid):
    return explain([], [Prop(prop(f'hold-{bid}', 'bigword', .5, .5, .01, text='.', color='#000000', opacity=track((0, 0))), None)], [], camera_preset=None)


# Music: 'Singularity' from 2:16 (alive at 0 s, peaks at the 90% twist, ends at its start level so the loop is seamless); near-silence for 0.5 s just before 'Ninety'.
ep.music([('b1', 'assets/music/6-space-singularity.mp3', 136.0)], dropouts=[('b5', 1.42, 0.5)], gain_db=-8.0, target_lufs=-14, duck_ratio=3.0)
ep._audio['dropoutFloorDb'] = -24
ep._audio['musicEndFadeSeconds'] = 0.2   # loop: no audible restart
ep._audio['musicCues'][0]['loop'] = False
SOUNDS = {'b2': [('whoosh', 67, -22)]}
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
        bid = sc['id'].removeprefix('and-')
        sc['sounds'] = [{'sound': n, 'frame': max(0, int(f)), 'gainDb': g} for n, f, g in SOUNDS.get(bid, [])]
    for sc in board['scenes']:
        for k in ('durationFrames', 'animationDurationFrames'):
            if k in sc: sc[k] = int(round(sc[k]))
    path.write_text(json.dumps(board, indent=2, ensure_ascii=False) + '\n')
    s = json.loads(STORY.read_text())
    print('wrote', STORY.name, 'and', path.name, len(s['beats']), 'beats,', sum(len(b['narration']) for b in s['beats']) + len(s['beats']) - 1, 'characters')
