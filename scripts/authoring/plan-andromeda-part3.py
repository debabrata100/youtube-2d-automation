"""Short 31: "Every Star You See Is Ours. Except This" (Part 3, find Andromeda; 16 Dec 2026). Script v3: Project doc
claude/next-short-part3-find-andromeda.md (fact table there). Picture: real-sky footage from scripts/andromeda/render_part3.py
(Yale Bright Star Catalogue + Gaia EDR3 map, Kolkata 19:30 IST 16 Dec 2026, Hubble 2025 M31 at true place and size).

Usage: python3 scripts/authoring/plan-andromeda-part3.py            (story + storyboard)
"""
import json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from recipes import *  # noqa: F401,F403

ROOT = pathlib.Path(__file__).resolve().parents[2]
SID = 'andromeda-part3'
STORY = ROOT / f'stories/{SID}.json'
FPS = 30
TITLE = 'Every Star You See Is Ours. Except This (Part 3)'
TOPIC = ("Every naked-eye star is in the Milky Way; Andromeda (M31), 2.5 million light-years away, is a naked-eye galaxy of about a "
         "trillion stars, six full Moons wide in the sky though the eye sees only its core. Find it from a dark spot via Cassiopeia's "
         "deeper V. It approaches the Milky Way at about 110 km/s (~9.5 million km a day).")
# (id, estimated start s at ~12.5 characters/s, intent, line). Starts are refitted to the narration take's own times.
BEATS = [   # script v3; starts = paid take andromeda-part3-eleven-1 (a55DT6s4BAjuPtedE62r), re-cut with a 0.9 s guess pause -> jobs/andromeda-part3-take-a
    ('b1', 0.0, 'hook', "Every star you see is in our galaxy."),
    ('b2', 3.27, 'payoff', "Except this smudge: another galaxy of a trillion stars."),
    ('b3', 8.01, 'payoff', "Guess: smaller than the Moon, or bigger?"),
    ('b4', 11.37, 'payoff', "Six Moons wide. Your eyes only catch its heart."),
    ('b5', 15.23, 'payoff', "This week, from a dark spot, look north for a zigzag."),
    ('b6', 19.27, 'payoff', "Its deeper V points the way."),
    ('b7', 21.87, 'payoff', "Each night you look, it's ten million kilometres closer."),
    ('b8', 25.91, 'closing', "The light you'll see left before humans like us existed."),
]
PHRASES = {}
TOTAL = 29.7   # take-a: voice ends 29.52 s; story 30.0 s = 900 frames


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
ep._backdrop = {'id': 'backdrop', 'width': W, 'height': H, 'layers': [{'id': 'picture', 'footage': {'dir': 'footage/andromeda-part3', 'prefix': 'f_', 'digits': 5, 'ext': 'jpg', 'count': int(round((TOTAL + .3) * FPS)), 'start': 0}, 'opacity': track((0, 1))}], 'annotations': []}


def blank(bid):
    return explain([], [Prop(prop(f'hold-{bid}', 'bigword', .5, .5, .01, text='.', color='#000000', opacity=track((0, 0))), None)], [], camera_preset=None)


MUSIC = ('assets/music/6-space-event-horizon.mp3', 30.0 - 6.29)   # its lift (30.0 s) lands on 'trillion'; 2nd lift on the light line
ep.music([('b1', MUSIC[0], MUSIC[1])], dropouts=[('b3', 2.62, 0.7)], gain_db=-8.0, target_lufs=-14, duck_ratio=3.0)
ep._audio['dropoutFloorDb'] = -24
ep._audio['musicEndFadeSeconds'] = 0.2   # loop: no audible restart
ep._audio['musicCues'][0]['loop'] = False
SOUNDS = {'b2': [('whoosh', 45, -22)]}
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
