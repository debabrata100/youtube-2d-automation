"""Laugh acting test: the new natural laugh poses held, with the `laugh` shake track and the laughing face. 1920x1080, silent.
Every 20 frames the crew switch to the next pose; frame 20k+3 and 20k+7 show the shake's two extremes."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import comedy as C
C.FEET, C.FIG_H, C.SWAY = .86, .5, False
from comedy import fig, add_scene  # noqa: E402

PIP = dict(outfit='astronaut', seed=21, suit='#7fcf8a', visor='#d9f7df', build={'head': 1.12, 'torso': .92, 'arms': .95, 'legs': .85}, features=['glasses'], stripe='#2f8f4a')
NOVA = dict(outfit='astronaut', seed=31, suit='#b48cf2', visor='#efe4ff', build={'head': 1, 'torso': .96, 'arms': 1, 'legs': 1.05}, features=['brows'], stripe='#6d3fc4', skin='#f6dcc8')
POSES = ['laugh-belly', 'laugh-double', 'laugh-back', 'laugh-slap', 'laugh-slap-up', 'laugh-point-back', 'laugh-point-fwd', 'laugh-lean']

def crew(who, x):
    base = 'rook' if who == 'rook' else 'arka'
    l = fig(who, base, [(0, POSES[0])] + [(20 * k, POSES[k], 1) for k in range(1, len(POSES))], [(0, 'laugh')], x=x)
    k = l['kit']
    if who in ('pip', 'nova'):
        for f in ('suitStyle', 'helmetStyle', 'features', 'stripe', 'skin', 'build'): k.pop(f, None)
        k.update(PIP if who == 'pip' else NOVA)
    k['render'] = 'toon'; k['rim'] = '#ffb35c'; k['laugh'] = [{'frame': 0, 'value': 1}]
    if who in ('arka', 'nova'): k['facing'] = 'left'
    else: k.pop('facing', None)
    return l

layers = [{'id': 'stars', 'kit': {'type': 'sky', 'horizon': 1.0, 'stars': 160, 'seed': 9}}] + [crew(w, x) for w, x in [('pip', .14), ('rook', .38), ('arka', .62), ('nova', .86)]]
add_scene('laugh', 140, layers)
C.write_board('laugh-test', 'Laugh test')
