"""M4.4 comedy pilot "Zero-G Breakfast" (27 Nov 2026): Captain Rook shows Arka a "real astronaut breakfast" and space ruins it.

Silent: no narration. Mumble voices, speech bubbles, three science captions and our own synthesised sounds.
Scenes: cold open, title, gag 1 (cereal and milk), gag 2 (push-ups), gag 3 (wrench), ending.
Frames are scene-local at 30 fps. Held props follow hands computed by figure-points.ts (same skeleton as the renderer).
Usage: python3 scripts/authoring/plan-pilot.py
"""
import json, math, pathlib, subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
SID = 'zero-g-breakfast'
W, H, FPS = 1920, 1080, 30
S = lambda sec: round(sec * FPS)

ARKA_KIT = dict(outfit='astronaut', seed=11, suit='#e8b84a', visor='#ffe6a3')
ROOK_KIT = dict(outfit='astronaut', seed=7, suit='#e6eaf1', visor='#3b4a73', build={'head': .9, 'torso': 1.08, 'arms': 1.12, 'legs': 1.18},
                suitStyle='boxy', helmetStyle='visor', features=['brows', 'mustache'], stripe='#d6453b', skin='#f1d3b8')
FIG_H = .42
ROOK_X, ARKA_X, FEET = .31, .69, .82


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
    if 'rotate' not in layer:  # weightless sway about the body centre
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


# ---------------------------------------------------------------------------------------------------------- cold open
def cold_open():
    D = S(8)
    p = hands([(ROOK_X, FEET, 'reach', 'rook'), (ROOK_X, FEET, 'chest-out', 'rook'), (ARKA_X, FEET, 'stand', 'arka')])
    reach, chest, arka = p
    # A ball of milk drifts left to right past the camera; Rook's glove swipes at it and misses.
    ball = gag('ball', 'milk-ball', .27, .52, .1, tx=track((0, 0), (S(4), 520, 'linear'), (D, 1200, 'linear')), ty=track((0, 0), (S(2), -20, 'smoothstep'), (S(4), 10, 'smoothstep'), (D, -40)), seed=4)
    rook = fig('rook', 'rook', [(0, 'stand'), (S(1.3), 'reach', 5, 'ease-out-back'), (S(2.1), 'stand', 10), (S(3.1), 'chest-out', 8, 'ease-out-back')],
               [(0, 'neutral'), (S(1.3), 'grin'), (S(2.1), 'shocked'), (S(3.1), 'smug')],
               talk=[(S(3.4), S(5.6), 'watch a real astronaut eat breakfast')], extra_layer={'y': bob(D, 11, 70)})
    arka_l = fig('arka', 'arka', [(0, 'stand'), (S(4.4), 'think', 10)], [(0, 'neutral'), (S(4.6), 'smug')], extra_layer={'y': bob(D, 13, 80, 1.3)})
    bubble = gag('bubble', 'bubble', ROOK_X + .14, .3, .044, text='Watch a REAL astronaut eat breakfast.', tail='left', **pop(S(3.4), S(7.4), (W * (ROOK_X + .14), H * .3)))
    shots = [shot(0, 2.3, W * .32, H * .44), shot(S(1.0), 2.3, W * .4, H * .44, cut=False, ease='linear'), shot(S(2.6), *WIDE)]
    add_scene('cold', D, iss() + [rook, arka_l, ball, bubble, VIGNETTE], shots, sounds=[('whoosh', S(1.3), -14), ('sting', S(2.6), -8), ('rook-talk', S(3.4), -4)])


# ---------------------------------------------------------------------------------------------------------- title
def title():
    D = S(3)
    layers = iss(5) + [{'id': 'dim', 'kit': {'type': 'light', 'kind': 'vignette', 'radius': .2, 'color': '#05070f', 'intensity': .8}, 'screen': True},
                       {'id': 'title', 'kit': {'type': 'prop', 'item': 'bigword', 'x': .5, 'y': .47, 'size': .17, 'text': 'ZERO-G BREAKFAST', 'color': '#ffd25e'},
                        'screen': True, **pop(4, None, (W / 2, H * .47))},
                       {'id': 'sub', 'kit': {'type': 'prop', 'item': 'caption', 'x': .5, 'y': .62, 'size': .2, 'text': 'starring Arka and Captain Rook', 'color': '#ffffff'},
                        'screen': True, 'opacity': show(S(.9))}]
    layers[0]['blur'] = track((0, 8)); layers[1]['blur'] = track((0, 8))
    add_scene('title', D, layers, sounds=[('ding', 4, -8)])


# ---------------------------------------------------------------------------------------------------------- gag 1
def gag1():
    D = S(39)
    T = dict(present=S(.3), thumbs=S(2.2), pour=S(4), swipe=S(6.5), drop=S(11), pouch=S(12), squeeze=S(13.5), drift=S(15), arrive=S(23.5),
             straw=S(24.5), sip=S(25.6), sipped=S(27.6), react=S(28.3), wide=S(31))
    swipes = [T['swipe'] + i * 14 for i in range(8)]
    sw_poses = ['reach' if i % 2 == 0 else 'point-right' for i in range(8)]
    q = [(ROOK_X, FEET, 'present', 'rook'), (ROOK_X, FEET, 'pour', 'rook')] + [(ROOK_X, FEET, sp, 'rook') for sp in sw_poses] + \
        [(ROOK_X, FEET, 'present', 'rook'), (ARKA_X, FEET, 'sip', 'arka'), (ROOK_X, FEET, 'hands-on-hips', 'rook')]
    pts = hands(q)
    present, pour, sw, squeeze, sip = pts[0], pts[1], pts[2:10], pts[10], pts[11]
    rook_poses = [(0, 'chest-out'), (T['present'], 'present', 8, 'ease-out-back'), (T['pour'], 'pour', 8, 'ease-out-back')]
    rook_poses += [(f, sp, 7, 'smoothstep') for f, sp in zip(swipes, sw_poses)]
    rook_poses += [(T['drop'], 'stand', 10), (T['pouch'], 'present', 8, 'ease-out-back'), (T['drift'], 'chest-out', 12),
                   (T['react'], 'scared', 4, 'ease-out-back'), (T['wide'], 'hands-on-hips', 10)]
    rook = fig('rook', 'rook', rook_poses,
               [(0, 'smug'), (T['pour'], 'grin'), (T['swipe'], 'puffed'), (T['drop'], 'angry'), (T['pouch'], 'smug'), (T['react'], 'shocked'), (T['wide'], 'angry')],
               talk=[(T['react'] + 4, T['react'] + 30, 'hmm'), (T['wide'] + 20, T['wide'] + 60, 'grr grr')], extra_layer={'y': bob(D, 11, 70)})
    arka = fig('arka', 'arka', [(0, 'stand'), (T['thumbs'], 'thumbs-up', 8, 'ease-out-back'), (T['thumbs'] + 50, 'stand', 12), (T['straw'], 'sip', 8, 'smoothstep'),
                                (T['sipped'] + 6, 'stand', 12), (T['wide'] + 30, 'thumbs-up', 8, 'ease-out-back')],
               [(0, 'neutral'), (T['thumbs'], 'happy'), (T['arrive'] - 20, 'neutral'), (T['sip'], 'puffed'), (T['sipped'], 'grin'), (T['wide'], 'happy')],
               talk=[(T['sipped'] + 4, T['sipped'] + 24, 'ah')], extra_layer={'y': bob(D, 13, 80, 1.3)})
    # Cereal box: held out, tipped over the bowl, then let go to float away tumbling.
    BX = (.4, .55)
    box = gag('box', 'cereal-box', *BX, .16, text="ROOK-O's",
              tx=track((0, present['handR']['x'] + 30 - BX[0] * W), (T['pour'], present['handR']['x'] + 30 - BX[0] * W), (T['pour'] + 10, pour['handR']['x'] - BX[0] * W, 'smoothstep'),
                      (T['drop'], pour['handR']['x'] - BX[0] * W), (D, pour['handR']['x'] - BX[0] * W + 160, 'linear')),
              ty=track((0, present['handR']['y'] - 40 - BX[1] * H), (T['pour'], present['handR']['y'] - 40 - BX[1] * H), (T['pour'] + 10, pour['handR']['y'] - 50 - BX[1] * H, 'smoothstep'),
                      (T['drop'], pour['handR']['y'] - 50 - BX[1] * H), (D, pour['handR']['y'] - 50 - BX[1] * H - 200, 'linear')),
              rotate=track((0, 0), (T['pour'], 0), (T['pour'] + 10, 150, 'ease-out-back'), (T['swipe'], 150), (T['drop'], 150), (D, 150 + 140, 'linear')),
              anchor={'x': BX[0] * W, 'y': BX[1] * H})
    # Flakes leave the box top and spread into a slowly rising cloud; the bowl never catches one.
    FX = (.42, .36)
    flakes = gag('flakes', 'flakes', *FX, .5, count=26, seed=9, level=[(0, 0), (T['pour'] + 6, 0), (T['swipe'] + 60, .7), (D, 1)],
                 opacity=show(T['pour'] + 6), ty=track((0, 0), (T['pour'], 0), (D, -200, 'linear')), tx=track((0, 0), (T['pour'], 0), (D, 120, 'linear')))
    # Bowl: in the left hand at first (tucked by the hip), then swiping with the right hand.
    BW = (.3, .6)
    bowl_frames = [0, T['pour'], T['swipe'] - 1] + swipes + [T['drop']]
    bowl_pts = [present['handL'], pour['handL'], pour['handL']] + [p['handR'] for p in sw] + [sw[-1]['handR']]
    bowl = gag('bowl', 'bowl', *BW, .085, **follow(bowl_pts, bowl_frames, BW, (0, 10)),
               rotate=track((0, 0), *[(f, -25 if i % 2 == 0 else 20, 'smoothstep') for i, f in enumerate(swipes)], (T['drop'], 0)), anchor={'x': BW[0] * W, 'y': BW[1] * H},
               opacity=show(T['pour'] - 4, T['pouch']))
    # Milk pouch in the right hand; squeezing makes a ball that drifts across to Arka.
    PX = (.4, .6)
    px0, py0 = squeeze['handR']['x'] + 10 - PX[0] * W, squeeze['handR']['y'] - 30 - PX[1] * H
    pouch = gag('pouch', 'milk-pouch', *PX, .1, tx=track((0, px0), (T['drift'], px0), (D, px0 - 140, 'linear')), ty=track((0, py0), (T['drift'], py0), (D, py0 - 330, 'linear')),
                rotate=track((0, 70), (T['drift'], 70), (D, 70 - 300, 'linear')), anchor={'x': PX[0] * W, 'y': PX[1] * H}, opacity=show(T['pouch']),
                scale=track((0, 1), (T['squeeze'], 1), (T['squeeze'] + 6, .82, 'smoothstep'), (T['squeeze'] + 30, .82), (T['squeeze'] + 40, 1, 'ease-out-back')))
    mouth = {'x': sip['head']['x'] - 40, 'y': sip['head']['y'] + 30}
    MX = (.5, .5)
    start = {'x': squeeze['handR']['x'] + 80, 'y': squeeze['handR']['y'] - 30}
    milk = gag('milk', 'milk-ball', *MX, .11, seed=5, level=[(0, 0), (T['squeeze'], 0), (T['squeeze'] + 40, 1), (T['sip'], 1), (T['sipped'], 0)],
               tx=track((0, start['x'] - MX[0] * W), (T['drift'], start['x'] + 40 - MX[0] * W, 'smoothstep'), (T['arrive'], mouth['x'] - 75 - MX[0] * W, 'smoothstep')),
               ty=track((0, start['y'] - MX[1] * H), (T['drift'], start['y'] - 20 - MX[1] * H, 'smoothstep'), (S(19), start['y'] - 90 - MX[1] * H, 'smoothstep'), (T['arrive'], mouth['y'] - MX[1] * H, 'smoothstep')))
    SX = (.5, .5)
    straw = gag('straw', 'straw', *SX, .09, rotation=180, tx=track((0, mouth['x'] + 10 - SX[0] * W)), ty=track((0, mouth['y'] - SX[1] * H)),
                opacity=show(T['straw'], T['sipped'] + 12))
    cap = caption('cap1', 'In space, liquids float as balls (surface tension).', T['wide'] + 15, D - 10)
    shots = [shot(0, *WIDE), shot(T['pour'] - 8, 1.35, W * .38, H * .45), shot(T['swipe'] + 100, *WIDE),
             shot(T['squeeze'] - 10, 1.4, W * .45, H * .5), shot(T['drift'] + 20, 1.15, W * .55, H * .48, cut=False, ease='smoothstep'),
             shot(T['straw'] - 10, 2.2, sip['head']['x'] - 60, sip['head']['y'] + 40), shot(T['react'], 2.3, W * ROOK_X + 20, H * .5),
             shot(T['wide'], *WIDE)]
    sounds = [('slide-up', T['pour'] + 6, -10), ('pop', T['squeeze'] + 8, -10), ('slurp', T['sip'], -6), ('meme-boom', T['sipped'] + 2, -6), ('arka-ah', T['sipped'] + 4, -6), ('rook-hmm', T['react'] + 4, -4), ('rook-grr', T['wide'] + 20, -6), ('ding', T['wide'] + 15, -16)]
    add_scene('gag1', D, iss() + [flakes, rook, arka, box, bowl, pouch, milk, straw, VIGNETTE], shots, sounds, [cap])


cold_open(); title(); gag1()

board = {'schemaVersion': '2.1', 'projectId': SID, 'title': 'Zero-G Breakfast', 'themeId': 'clean-night', 'format': {'width': W, 'height': H, 'fps': FPS},
         'styleId': 'cinematic-illustrated', 'hideSceneCaptions': True, 'background': '@sky.top', 'accent': '@text.accent', 'assets': [], 'backdrop': {'group': 'backdrop'},
         'audio': {'music': 'none', 'targetLufs': -14},
         'groups': [{'id': 'backdrop', 'width': W, 'height': H, 'layers': [{'id': 'page', 'kit': {'type': 'sky', 'horizon': .9, 'stars': 0, 'seed': 1}}]}] + [g for _, _, g, _ in scenes],
         'scenes': [{'id': sid, 'template': 'hero-reveal', 'durationFrames': dur, 'animationDurationFrames': dur, 'caption': {'text': sid, 'preset': 'body'},
                     'camera': {'preset': 'static', 'boundaryMode': 'backdrop'}, 'motion': {'preset': 'still'}, 'seed': 7000 + i, 'transitionFrames': 0, 'environmentDim': 0,
                     'config': {'primary': {'asset': g['id'], 'x': .5, 'y': .5, 'size': 1.0}},
                     'sounds': [{'sound': s, 'frame': f, 'gainDb': db} for s, f, db in snd]} for i, (sid, dur, g, snd) in enumerate(scenes)]}
out = ROOT / f'storyboards/{SID}.json'
out.write_text(json.dumps(board, indent=1, ensure_ascii=False) + '\n')
print('wrote', out.name, sum(d for _, d, _, _ in scenes), 'frames', [(s, d) for s, d, _, _ in scenes])
