"""Shared helpers for the comedy films (M4.4): tracks, figures with weightless sway, held props, shots, scenes.
Frames are scene-local at 30 fps. Held props follow hands computed by figure-points.ts (the renderer's own skeleton)."""
import json, math, pathlib, subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
W, H, FPS = 1920, 1080, 30
S = lambda sec: round(sec * FPS)

ARKA_KIT = dict(outfit='astronaut', seed=11, suit='#e8b84a', visor='#ffe6a3')
ROOK_KIT = dict(outfit='astronaut', seed=7, suit='#e6eaf1', visor='#3b4a73', build={'head': .9, 'torso': 1.08, 'arms': 1.12, 'legs': 1.18},
                suitStyle='boxy', helmetStyle='visor', features=['brows', 'mustache'], stripe='#d6453b', skin='#f1d3b8')
FIG_H = .42
ROOK_X, ARKA_X, FEET = .31, .69, .82
SWAY = True  # zero-g sway; set False for planets with gravity

def track(*keys):
    out = []
    for k in keys:
        d = {'frame': int(k[0]), 'value': round(k[1], 3)}
        if len(k) > 2: d['ease'] = k[2]
        out.append(d)
    return out


def hands(queries):
    """Batch skeleton lookups: [(x, y, pose, who)] -> [{head, handL, handR, hip}] in group pixels."""
    q = [{'x': x, 'y': y, 'height': FIG_H, 'pose': pose, 'W': W, 'H': H, **({'facing': 'left'} if who == 'arka' else {}),
          **({'build': ROOK_KIT['build']} if who == 'rook' else {})} for x, y, pose, who in queries]
    out = subprocess.run(['node', '--import', 'tsx', str(ROOT / 'scripts/authoring/figure-points.ts')], input=json.dumps(q), capture_output=True, text=True, cwd=ROOT, check=True)
    return json.loads(out.stdout)


def bob(dur, amp=12, period=70, phase=0):
    """Gentle zero-g hover: a slow up-and-down drift."""
    keys, f = [], 0
    while f <= dur:
        keys.append((f, amp * math.sin(phase + f / period * math.pi), 'smoothstep')); f += period
    return track(*keys)


def fig(fid, who, poses, faces, talk=(), x=None, extra_layer=None):
    base = ROOK_KIT if who == 'rook' else ARKA_KIT
    kit = {'type': 'figure', 'x': x if x is not None else (ROOK_X if who == 'rook' else ARKA_X), 'y': FEET, 'height': FIG_H, **base,
           'poses': [{'frame': p[0], 'pose': p[1], **({'blend': p[2]} if len(p) > 2 else {}), **({'ease': p[3]} if len(p) > 3 else {})} for p in poses],
           'faces': [{'frame': f, 'face': c} for f, c in faces]}
    if who == 'arka': kit['facing'] = 'left'
    if talk: kit['talk'] = [{'from': a, 'to': b, 'text': t} for a, b, t in talk]
    layer = {'id': fid, 'kit': kit, **(extra_layer or {})}
    if SWAY and 'rotate' not in layer:  # weightless sway about the body centre
        cx, cy = kit['x'] * W, (FEET - FIG_H * .5) * H
        dur = max(k['frame'] for k in layer.get('y', [{'frame': 600}]))
        ph = 0 if who == 'rook' else 2.1
        layer['rotate'] = track(*[(f, 2.2 * math.sin(ph + f / 95 * math.pi), 'smoothstep') for f in range(0, dur + 1, 95)])
        layer['anchor'] = {'x': cx, 'y': cy}
    return layer


def gag(gid, item, x, y, size, **kw):
    ren = {'tx': 'x', 'ty': 'y'}
    layer = {ren.get(k, k): kw.pop(k) for k in list(kw) if k in ('opacity', 'scale', 'anchor', 'tx', 'ty', 'rotate', 'blur', 'depth', 'screen')}
    if 'level' in kw: kw['level'] = [{'frame': int(f), 'value': v} for f, v in kw['level']]
    return {'id': gid, 'kit': {'type': 'gag', 'item': item, 'x': x, 'y': y, 'size': size, **kw}, **layer}


def show(a, b=None, fade=4):
    keys = [(0, 0)] if a > 0 else [(0, 1)]
    if a > 0: keys += [(max(1, a - 1), 0), (a + fade, 1)]
    if b is not None: keys += [(b - fade, 1), (b, 0)]
    return track(*keys)


def pop(a, b=None, at=(0, 0)):
    """Opacity and a springy scale-in about `at` (group px)."""
    return {'opacity': show(a, b, 2), 'anchor': {'x': at[0], 'y': at[1]}, 'scale': track((0, .4), (max(1, a - 1), .4), (a + 8, 1, 'ease-out-back'))}


def follow(points, key_frames, item_xy, offset=(0, 0)):
    """x/y tracks that move a prop drawn at item_xy (fractions) to sit at the given points on the given frames."""
    ix, iy = item_xy[0] * W, item_xy[1] * H
    return {'tx': track(*[(f, p['x'] + offset[0] - ix, 'smoothstep') for f, p in zip(key_frames, points)]),
            'ty': track(*[(f, p['y'] + offset[1] - iy, 'smoothstep') for f, p in zip(key_frames, points)])}


def caption(cid, text, at, until, y=.9):
    return {'id': cid, 'text': text, 'x': W / 2, 'y': H * y, 'size': 50, 'anchor': 'middle', 'variant': 'pill', 'pop': True, 'opacity': track((0, 0), (at - 1, 0), (at + 6, 1), (until - 6, 1), (until, 0))}


def iss(seed=3):
    return [{'id': 'set', 'kit': {'type': 'set', 'kind': 'iss', 'seed': seed}, 'depth': .85},
            {'id': 'lamp', 'kit': {'type': 'light', 'kind': 'pool', 'x': .5, 'y': .08, 'radius': .55, 'color': '#fff4dc', 'intensity': .25}}]


VIGNETTE = {'id': 'vignette', 'kit': {'type': 'light', 'kind': 'vignette', 'radius': .55, 'color': '#05070f', 'intensity': .55}, 'screen': True}
WIDE = (1.12, W / 2, H * .56)
scenes = []


def add_scene(sid, dur, layers, shots=None, sounds=(), annotations=()):
    g = {'id': f'g-{sid}', 'width': W, 'height': H, 'layers': layers}
    if shots: g['shots'] = shots
    if annotations: g['annotations'] = list(annotations)
    scenes.append((sid, dur, g, list(sounds)))


def shot(frame, zoom, x, y, cut=True, ease=None):
    d = {'frame': int(frame), 'zoom': zoom, 'x': round(x), 'y': round(y)}
    if cut: d['cut'] = True
    if ease: d['ease'] = ease
    return d




def write_board(sid, title, music=None):
    """Assemble the dialogue-free storyboard from the scenes added so far and write storyboards/<sid>.json."""
    audio = {'music': 'none', 'targetLufs': -14} if not music else music
    board = {'schemaVersion': '2.1', 'projectId': sid, 'title': title, 'themeId': 'clean-night', 'format': {'width': W, 'height': H, 'fps': FPS},
             'styleId': 'cinematic-illustrated', 'hideSceneCaptions': True, 'background': '@sky.top', 'accent': '@text.accent', 'assets': [], 'backdrop': {'group': 'backdrop'},
             'audio': audio,
             'groups': [{'id': 'backdrop', 'width': W, 'height': H, 'layers': [{'id': 'page', 'kit': {'type': 'sky', 'horizon': .9, 'stars': 0, 'seed': 1}}]}] + [g for _, _, g, _ in scenes],
             'scenes': [{'id': s, 'template': 'hero-reveal', 'durationFrames': d, 'animationDurationFrames': d, 'caption': {'text': s, 'preset': 'body'},
                         'camera': {'preset': 'static', 'boundaryMode': 'backdrop'}, 'motion': {'preset': 'still'}, 'seed': 7000 + i, 'transitionFrames': 0, 'environmentDim': 0,
                         'config': {'primary': {'asset': g['id'], 'x': .5, 'y': .5, 'size': 1.0}},
                         'sounds': [{'sound': n, 'frame': f, 'gainDb': db} for n, f, db in snd]} for i, (s, d, g, snd) in enumerate(scenes)]}
    out = ROOT / f'storyboards/{sid}.json'
    out.write_text(json.dumps(board, indent=1, ensure_ascii=False) + '\n')
    print('wrote', out.name, sum(d for _, d, _, _ in scenes), 'frames', [(s, d) for s, d, _, _ in scenes])
    return board
