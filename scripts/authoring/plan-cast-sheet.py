"""M4.6 cast sheet: the redesigned crew side by side, lit from above, in four poses (one every 30 frames). 1920x1080."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import comedy as C
C.FEET, C.FIG_H, C.SWAY = .9, .62, False
from comedy import fig, add_scene  # noqa: E402
from cast import dress  # noqa: E402

POSES = ['stand', 'scared', 'laugh-belly', 'laugh-point-fwd']
FACES = ['neutral', 'shocked', 'laugh', 'grin']

def member(who, x, facing):
    l = fig(who, 'rook' if who == 'rook' else 'arka', [(0, POSES[0])] + [(30 * k, POSES[k], 1) for k in range(1, 4)],
            [(30 * k, FACES[k]) for k in range(4)], x=x)
    k = dress(l['kit'], who, C.FIG_H)
    k['laugh'] = [{'frame': 59, 'value': 0}, {'frame': 60, 'value': .8}, {'frame': 89, 'value': .8}, {'frame': 90, 'value': 0}]
    k['shadow'] = [{'frame': 0, 'value': 1}]
    if facing == 'left': k['facing'] = 'left'
    else: k.pop('facing', None)
    return l

layers = [{'id': 'stars', 'kit': {'type': 'sky', 'horizon': 1.0, 'stars': 160, 'seed': 9}}] + \
    [member(w, x, f) for w, x, f in [('pip', .14, 'right'), ('rook', .38, 'right'), ('arka', .62, 'left'), ('nova', .86, 'left')]]
add_scene('cast', 120, layers)
C.write_board('cast-sheet', 'Cast sheet M4.6')
