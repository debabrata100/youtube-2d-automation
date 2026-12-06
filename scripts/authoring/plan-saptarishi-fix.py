"""Short 29 pronunciation patch: the closing words with "Arundhati" spelled as it sounds, three variants in one tiny request (the third in Devanagari).
The better variant is cut in over the end of the main take (sap-eleven-1); captions keep the correct spelling.
Usage: python3 scripts/authoring/plan-saptarishi-fix.py
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from recipes import *  # noqa: F401,F403
ROOT = pathlib.Path(__file__).resolve().parents[2]
SID = 'saptarishi-fix'
STORY = ROOT / f'stories/{SID}.json'
BEATS = [('v1', 0.0, 'hook', 'Still side by side: Vashishtha and Aroondhuti.'),
         ('v2', 4.0, 'payoff', 'Still side by side: Vashishtha and Uh-roon-dhuh-tee.'),
         ('v3', 8.0, 'closing', 'Still side by side: Vashishtha and अरुंधती.')]
TOTAL = 12.0
beats = [{'id': b, 'sceneId': f'fix-{b}', 'intent': i, 'narration': t, 'phrases': [t], 'phraseSpeakers': ['narrator'], 'startSeconds': s}
         for b, s, i, t in BEATS]
STORY.write_text(json.dumps({'schemaVersion': '1.0', 'id': SID, 'title': 'Saptarishi pronunciation patch', 'topic': 'Pronunciation patch for Short 29',
                             'language': 'en-US', 'targetAudience': 'internal', 'durationSeconds': TOTAL + .3, 'padToSeconds': TOTAL,
                             'storyboard': f'storyboards/{SID}.json', 'beats': beats}, indent=1, ensure_ascii=False) + '\n')
ep = Episode(str(STORY), 'tall'); ep.theme = 'photo-night'
for b, *_ in BEATS:
    ep.scene(b, explain([], [Prop(prop(f'hold-{b}', 'bigword', .5, .5, .01, text='.', color='#000000', opacity=track((0, 0))), None)], [], camera_preset=None))
path, board = ep.write(None); board['background'] = '#000000'
for sc in board['scenes']:
    for k in ('durationFrames', 'animationDurationFrames'):
        if k in sc: sc[k] = int(round(sc[k]))
board.pop('backdrop', None)
path.write_text(json.dumps(board, indent=2) + '\n')
print('wrote', STORY.name, path.name, sum(len(b['narration']) for b in beats) + 1, 'characters')
