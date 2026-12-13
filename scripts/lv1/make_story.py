"""Story + storyboard JSON for the long video's paid narration (narration:synthesize needs both). The picture is
built by scripts/lv1/cut.py, so the storyboard here is a minimal timing shell: one scene per narration line."""
import json, copy, re, sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'lv1')); from full_lines import LINES
T = json.load(open(sys.argv[1])); TL = {x['i']: x for x in T['lines']}
base_s = json.load(open(os.path.join(ROOT, 'stories/andromeda-part3.json')))
base_b = json.load(open(os.path.join(ROOT, 'storyboards/andromeda-part3.json')))
DUR = 300.0
def phrases(text):
    w = text.split(); out = []; cur = []
    for x in w:
        cur.append(x)
        if len(cur) >= 5 or re.search(r'[.,:?!]$', x): out.append(' '.join(cur)); cur = []
    if cur: out.append(' '.join(cur))
    return out
beats, scenes, groups = [], [], [base_b['groups'][0]]
groups[0] = copy.deepcopy(groups[0]); groups[0]['width'], groups[0]['height'] = 1920, 1080
groups[0]['layers'] = [copy.deepcopy(base_b['groups'][1]['layers'][0])]; groups[0]['layers'][0]['id'] = 'hold-backdrop'
frames_used = 0
for i, (sec, text, pause, mark) in enumerate(LINES):
    bid, sid = f'b{i + 1}', f'lv1-b{i + 1}'
    ph = phrases(text)
    beats.append(dict(id=bid, sceneId=sid, intent='hook' if i == 0 else ('closing' if i == len(LINES) - 1 else 'payoff'),
                      narration=text, phrases=ph, phraseSpeakers=['narrator'] * len(ph), startSeconds=round(TL[i]['start'] - TL[0]['start'], 2)))
    nxt = TL[i + 1]['start'] - TL[0]['start'] if i + 1 < len(LINES) else DUR
    f = int(round(nxt * 30)) - frames_used; frames_used += f
    sc = copy.deepcopy(base_b['scenes'][1]); sc.update(id=sid, durationFrames=f, animationDurationFrames=f, seed=8000 + i)
    sc['caption'] = dict(text=sid, preset='body'); sc['config'] = dict(primary=dict(asset=f'g-{bid}', x=.5, y=.5, size=1.0))
    sc['narrationCue'] = dict(beatId=bid, phraseIndex=0, edge='start'); sc['sounds'] = []
    scenes.append(sc)
    g = copy.deepcopy(base_b['groups'][1]); g['id'] = f'g-{bid}'; g['width'], g['height'] = 1920, 1080; g['layers'][0]['id'] = f'hold-{bid}'
    groups.append(g)
story = dict(base_s, id='lv1-galactic-centre', title='What If Earth Moved to the Center of the Milky Way?',
             topic='Long video 1: moving Earth step by step from the quiet suburbs (27,000 ly) to the galactic centre; script v2.1 (fact-checked).',
             durationSeconds=DUR, padToSeconds=DUR - 0.3, storyboard='storyboards/lv1-galactic-centre.json', beats=beats)
board = dict(base_b, projectId='lv1-galactic-centre', title=story['title'], format=dict(width=1920, height=1080, fps=30), assets=[],
             groups=groups, scenes=scenes)
board['audio'] = dict(base_b['audio'], musicCues=[dict(source='assets/music/6-space-event-horizon.mp3', scene='lv1-b1', offsetSeconds=4.5, loop=False)], musicDropouts=[])
json.dump(story, open(os.path.join(ROOT, 'stories/lv1-galactic-centre.json'), 'w'), indent=1)
json.dump(board, open(os.path.join(ROOT, 'storyboards/lv1-galactic-centre.json'), 'w'), indent=1)
print('beats', len(beats), 'characters', len(' '.join(b['narration'] for b in beats)), 'frames', frames_used)
