"""M4.5 toon character test: the four crew in the new solid, cel-shaded style, several poses and faces. 1920x1080, silent."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import comedy as C
C.FEET, C.FIG_H, C.SWAY = .86, .5, False
from comedy import track, fig, add_scene  # noqa: E402

PIP = dict(outfit='astronaut', seed=21, suit='#7fcf8a', visor='#d9f7df', build={'head': 1.12, 'torso': .92, 'arms': .95, 'legs': .85}, features=['glasses'], stripe='#2f8f4a')
NOVA = dict(outfit='astronaut', seed=31, suit='#b48cf2', visor='#efe4ff', build={'head': 1, 'torso': .96, 'arms': 1, 'legs': 1.05}, features=['brows'], stripe='#6d3fc4', skin='#f6dcc8')
POSES = ['stand', 'laugh', 'wave', 'dive', 'scared', 'chest-out', 'sit-read', 'panic']
FACES = ['neutral', 'grin', 'happy', 'shocked', 'scared', 'smug', 'sad', 'scream']

def crew(who, x, i):
    base = 'rook' if who == 'rook' else 'arka'
    l = fig(who, base, [(0, POSES[i % 8]), *[(30 * k, POSES[(i + k) % 8], 1) for k in range(1, 8)]], [(0, FACES[i % 8]), *[(30 * k, FACES[(i + k) % 8]) for k in range(1, 8)]], x=x)
    k = l['kit']
    if who in ('pip', 'nova'):
        for f in ('suitStyle', 'helmetStyle', 'features', 'stripe', 'skin', 'build'): k.pop(f, None)
        k.update(PIP if who == 'pip' else NOVA)
    k['render'] = 'toon'; k['rim'] = '#ffb35c'
    if who in ('arka', 'nova'): k['facing'] = 'left'
    return l

layers = [{'id': 'stars', 'kit': {'type': 'sky', 'horizon': 1.0, 'stars': 160, 'seed': 9}}] + [crew(w, x, i) for i, (w, x) in enumerate([('pip', .14), ('rook', .38), ('arka', .62), ('nova', .86)])]
add_scene('toon', 240, layers)
C.write_board('toon-test', 'Toon test')
