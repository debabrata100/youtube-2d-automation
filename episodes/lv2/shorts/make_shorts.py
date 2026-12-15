"""Specs for the three Shorts cut from long video 2 (run from the repo root): sleep.json, step.json, map.json.

Narration: pieces of the long video's take (free; no new paid request). Music: the long video's own cues, each
started at the point of the track that played under the same words in the long video, so the Shorts sound like it.
"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from longform.timeline import Timeline

LS = json.load(open(os.path.join(ROOT, 'episodes/lv2/spec.json')))
LT = json.load(open(os.path.join(ROOT, 'episodes/lv2/timing.json')))
lat = Timeline(LT, LS['lines']).at
CUES = {q['track']: q for q in LS['sound']['music']['cues'] if q['track'] != 'lark'}
TR = LS['sound']['tracks']


def music_at(track, lv2_anchor):
    """Where in `track` the long video was at `lv2_anchor`."""
    q = CUES[track]; return round(q['anchor'][0] + (lat(lv2_anchor) - lat(q['anchor'][1])), 2)


def base(title, plugins_fn_prefix):
    return dict(title=title, layout='short', canvas=dict(w=1080, h=1920, fps=30),
                assets=['assets/footage/lv2', 'assets/footage/lv1', 'assets/nasa/lv2'],
                plugins='episodes/lv2/shorts/plugins.py', text=dict(adaptive=True))


DUCK = dict(bed_db=-12, floor=0.25, knee=0.02, power=1.3, window=0.3, mid_dip_db=-6)
POINTER = dict(text='FULL VIDEO', seconds=2.0)
CAP = dict(y=1330, size=104)
STAR = 'Star background: ESA/Gaia/DPAC (CC BY-SA 3.0 IGO)'

# ------------------------------------------------------------------ A: sleep
A = base('Sleep One Night, Lose 56 Years', 'a_')
A['source'] = dict(spec='episodes/lv2/spec.json', segments=[[39, None, 0.35], [40, None, 0.6], [41, None, 0.5],
                                                            [37, 'With a black hole@-0.1', 0.45], [60, None, 1.6]])
A['shots'] = [
    dict(type='plugin', fn='a_bh', to='L1-0.1', **{'from': 0}),
    dict(type='plugin', fn='a_56', to='L2-0.1'),
    dict(type='plugin', fn='a_friends', to='L3-0.1', label='STOCK FOOTAGE', credit='Pexels'),
    dict(type='plugin', fn='a_thorne', to='L4-0.1', label='OUR RENDER · THE LIMIT PHYSICS ALLOWS'),
    dict(type='plugin', fn='a_end', to='total'),
]
A['devices'] = dict(overlays=[dict(fn='a_clocks')], captions=dict(keys=['asleep', 'wake', 'fifty-six', 'years', 'eighties', 'museum', 'gone', 'seven', 'still', 'go?'], **CAP),
    callouts=[
        dict(**{'from': 'W2:eighties-0.2', 'to': 'W2:phone-0.15', 'in': ['W2:eighties-0.2', 'W2:eighties+0.1']}, text='YOUR FRIENDS: IN THEIR 80s', x='50%', y=470, style=dict(name='bebas', size=78, weight=None, color=[255, 214, 150])),
        dict(**{'from': 'W2:museum-0.2', 'to': 'W2:Most-0.15', 'in': ['W2:museum-0.2', 'W2:museum+0.1']}, text='YOUR PHONE: A MUSEUM PIECE', x='50%', y=470, style=dict(name='bebas', size=78, weight=None, color=[255, 214, 150])),
        dict(**{'from': 'W3:one hour-0.2', 'to': 'L4-0.2', 'in': ['W3:one hour-0.2', 'W3:one hour+0.1']}, text='1 HOUR = 7 YEARS', x='50%', y=470, style=dict(name='bebas', size=130, weight=None, color=[255, 255, 255])),
        dict(**{'from': 'W3:one hour', 'to': 'L4-0.2', 'in': ['W3:one hour+0.2', 'W3:one hour+0.5']}, text="KIP THORNE'S CALCULATION · NO SUCH BLACK HOLE FOUND YET", x='50%', y=620, style=dict(size=28, weight=600, track=0.04)),
    ], pointer=POINTER)
A['audit'] = {'0': {'Eight hours': 'overlay:a_clocks'}, '1': {'fifty-six years': 'a_56'}, '2': {'twenty-five': 'skip: spoken only (your age when you left)', 'eighties': 'callout:YOUR FRIENDS'},
              '3': {'one hour': 'callout:1 HOUR', 'seven years': 'callout:1 HOUR'}, '4': {'fifty-six years': 'overlay:a_clocks'}}
A['sound'] = dict(cues=[
    dict(track=TR['haunt'], track_at=music_at('haunt', 'L39-0.04'), **{'from': 0.0}, to='L2-0.3', gain=-2, fade_out=0.6),
    dict(track=TR['stb'], track_at=music_at('stb', 'L41-0.6'), **{'from': 'L2-0.6'}, to='total', gain=-3, fade_in=0.6)],
    duck=DUCK, end_soften=[0.6, 0.5], plugin='a_sound')
A['notes'] = dict(hook='You fall asleep near a black hole. Eight hours later, you wake up: 56 years have passed on Earth.',
                  credits=['Black hole: our render (real light bending)', 'Stock footage: Pexels',
                           'Music: "Haunted Forest" and "Spacetime Blues" (YouTube Audio Library)', 'Science: Kip Thorne, "The Science of Interstellar" (2014)'])

# ------------------------------------------------------------------ B: step
B = base('One Step Here = 10,000 Years on Earth', 'b_')
B['source'] = dict(spec='episodes/lv2/spec.json', segments=[[0, None, 0.4], [46, None, 0.35], [49, None, 0.45], [50, None, 0.2],
                                                            [51, None, 0.3], [52, None, 0.4], [53, None, 1.6, 'Give']])
B['shots'] = [
    dict(type='plugin', fn='b_step', to='L1-0.1', label='ILLUSTRATION', **{'from': 0}),
    dict(type='plugin', fn='b_hit', to='L2-0.1', label='ILLUSTRATION · REAL STAR POSITIONS', uses=[STAR, 'Stars: Yale Bright Star Catalogue']),
    dict(type='plugin', fn='b_nines', to='L3-0.1'),
    dict(type='plugin', fn='b_ride', to='L5-0.1'),
    dict(type='plugin', fn='b_second', to='L6-0.1'),
    dict(type='plugin', fn='b_end', to='total', label='ILLUSTRATION'),
]
B['devices'] = dict(overlays=[dict(fn='b_clocks')], captions=dict(keys=['step', 'thousand', 'years', '1991', 'particle', 'cricket', 'five', 'billion', 'ride', 'blue', 'dark.', 'blazing', 'second', 'history.'], **CAP),
                    pointer=POINTER)
B['audit'] = {'0': {'ten thousand years': 'overlay:b_clocks'}, '1': {'1991': 'b_hit', 'ninety kilometres an hour': 'b_hit'},
              '2': {'five parts in a million billion billion': 'b_nines'}, '5': {'One second': 'b_second'},
              '6': {'ten thousand years': 'overlay:b_clocks', 'Twice as long': 'b_end'}}
B['sound'] = dict(cues=[
    dict(track=TR['lark'], track_at=0.45, **{'from': 0.0}, to='L1-0.3', gain=-5, fade_out=0.5),
    dict(track=TR['cmd'], anchor=[118.0, 'L4'], **{'from': 'L1-0.6'}, to='total', gain=0, fade_in=0.6)],
    duck=DUCK, end_soften=[0.6, 0.5], plugin='b_sound')
B['notes'] = dict(hook='Take one step here, and about ten thousand years pass on Earth.',
                  credits=['Footstep, particle and star ride: our illustrations and render (real star positions)', STAR,
                           'Stars: Yale Bright Star Catalogue (Hoffleit & Warren)', 'Music: "Lark in the Dark" and "Commander Impulse" (YouTube Audio Library)',
                           'Science: Bird et al. 1995 (Fly\'s Eye, the "Oh-My-God" particle)'])

# ------------------------------------------------------------------ C: map
C = base('Your Map Would Be 11 km Off by Tonight', 'c_')
C['source'] = dict(spec='episodes/lv2/spec.json', segments=[[9, None, 0.4], [8, None, 0.4], [10, None, 0.45],
                                                            [6, 'your head@-0.1', 0.4], [57, None, 1.6]])
C['shots'] = [
    dict(type='plugin', fn='c_map', to='L1-0.1', label='ILLUSTRATION · NOT A REAL PLACE', **{'from': 0}),
    dict(type='plugin', fn='c_phone', to='W1:GPS-0.1', label='REAL FOOTAGE', credit='Filmed for Gahanarka'),
    dict(type='plugin', fn='c_gps', to='L2-0.1', uses=[STAR]),
    dict(type='plugin', fn='c_nts2', to='L3-0.1', label='REAL PHOTO', credit='U.S. Navy (NRL), public domain'),
    dict(type='plugin', fn='c_head', to='L4-0.1', label='STOCK FOOTAGE · ILLUSTRATION', credit='Pexels'),
    dict(type='plugin', fn='c_core', to='total', uses=[STAR]),
]
C['devices'] = dict(captions=dict(keys=['eleven', 'kilometres.', 'phone', 'GPS', 'thirty-eight', '1977', 'switched', 'Einstein', 'head', 'feet.', 'younger', 'centre'], **CAP),
                    pointer=POINTER)
C['audit'] = {'0': {'one day': 'c_map', 'eleven kilometres': 'c_map'}, '1': {'twenty thousand kilometres': 'c_gps', 'thirty-eight millionths': 'c_gps'},
              '2': {'1977': 'c_nts2', 'twenty days': 'c_nts2'}, '4': {'two and a half years': 'c_core'}}
C['sound'] = dict(cues=[
    dict(track=TR['fifth'], track_at=music_at('fifth', 'L9-0.04'), **{'from': 0.0}, to='L4-0.4', gain=-3, fade_out=0.6),
    dict(track=TR['rip'], track_at=music_at('rip', 'L57-0.6'), **{'from': 'L4-0.6'}, to='total', gain=0, fade_in=0.6)],
    duck=DUCK, end_soften=[0.6, 0.5])
C['notes'] = dict(hook='Left alone for one day, the dot on your map would drift about eleven kilometres.',
                  credits=['Phone shot: Filmed for Gahanarka', 'NTS-2 photo: U.S. Navy (NRL), public domain', 'Earth: NASA', 'Stock footage: Pexels', STAR,
                           'Music: "Fifth Quadrant" and "Ripples in Time" (YouTube Audio Library)',
                           'Science: Ashby 2003 (GPS relativity; NTS-2, 1977); Uggerhøj et al. 2016 (Earth\'s young core)'])

for name, S in (('sleep', A), ('step', B), ('map', C)):
    json.dump(S, open(os.path.join(HERE, name + '.json'), 'w'), indent=1, ensure_ascii=False)
    print('wrote', name)
