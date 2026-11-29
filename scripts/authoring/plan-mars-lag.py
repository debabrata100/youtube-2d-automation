"""Comedy pilot "Mars Has Lag" (27 Nov 2026): on Mars every message to Earth takes 20 minutes, and Captain Rook picks the
wrong day to lose his temper with Mission Control. Script: the "Mars Has Lag — Pilot Script" doc.

Built so far: scene 1 (cold open, "the first selfie") and the title card.
Usage: python3 scripts/authoring/plan-mars-lag.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import comedy as C
from comedy import S, W, H, track, hands, fig, gag, show, pop, shot, add_scene

C.SWAY = False          # Mars has gravity: no weightless sway
C.FEET = .87
SID = 'mars-has-lag'
ROOK_X, ARKA_X, FEET = .36, .63, .87
CHAT = dict(x=.685, y=.07, size=.3)


def mars(seed=4, blur=0):
    layers = [{'id': 'set', 'kit': {'type': 'set', 'kind': 'mars', 'seed': seed}, 'depth': .8},
              gag('lander', 'lander', .13, .8, .62, ink='#3a2a2a'),
              {'id': 'sun', 'kit': {'type': 'light', 'kind': 'pool', 'x': .25, 'y': .15, 'radius': .7, 'color': '#ffe0c0', 'intensity': .18}}]
    layers[1]['depth'] = .9
    if blur:
        for l in layers: l['blur'] = track((0, blur))
    return layers


def timecard(cid, text, a, b):
    return gag(cid, 'timecard', .4, .12, .04, text=text, screen=True, opacity=show(a, b, 3))


GRADE = {'id': 'grade', 'kit': {'type': 'light', 'kind': 'vignette', 'radius': .6, 'color': '#2a0e05', 'intensity': .45}, 'screen': True}


# ------------------------------------------------------------------------------------------------ 1. cold open: the first selfie
def cold_open():
    D = S(22)
    T = dict(raise_=0, plant=24, admire=34, selfie=62, snap=84, send=100, wait_end=176, skip1=180, delivered=204, skip2=272, reply=336,
             read=366, look=420, feet=432, back=486, step=500, stepped=600)
    P = {p: q for p, q in zip(['reach', 'throw', 'selfie', 'selfie-tired', 'type'],
                              hands([(ROOK_X, FEET, p, 'rook') for p in ['reach', 'throw', 'selfie', 'selfie-tired', 'type']]))}
    rook = fig('rook', 'rook', [(0, 'reach'), (T['plant'] - 6, 'throw', 6, 'ease-out-back'), (T['admire'], 'chest-out', 10, 'smoothstep'),
                                (T['selfie'], 'selfie', 10, 'ease-out-back'), (T['skip1'], 'selfie-tired', 1), (T['skip2'], 'slump', 1),
                                (T['read'], 'type', 10, 'smoothstep'), (T['look'], 'look-down', 12, 'smoothstep'), (T['step'], 'walk', 8), (T['stepped'], 'look-down', 10)],
               [(0, 'grin'), (T['admire'], 'smug'), (T['selfie'], 'grin'), (150, 'neutral'), (T['skip1'], 'pain'), (T['skip2'], 'sad'),
                (T['read'], 'neutral'), (T['look'] + 8, 'shocked'), (T['stepped'], 'neutral')],
               x=ROOK_X)
    # Shaking arm in the first time jump (held the selfie pose for 20 minutes), then the slow step off the panel.
    cx, cy = ROOK_X * W, (FEET - C.FIG_H * .5) * H
    rook['rotate'] = track((0, 0), *[(f, (1.4 if (f // 3) % 2 else -1.4)) for f in range(T['skip1'], T['skip2'], 3)], (T['skip2'], 0))
    rook['anchor'] = {'x': cx, 'y': cy}
    rook['x'] = track((0, 0), (T['step'], 0), (T['stepped'], -190, 'smoothstep'))
    arka = fig('arka', 'arka', [(0, 'sit-read')], [(0, 'neutral'), (T['look'] + 20, 'neutral')], x=ARKA_X)
    rock = gag('rock', 'rock', ARKA_X, FEET + .004, .2, seed=6)
    panel = gag('panel', 'solar-panel', ROOK_X - .005, FEET + .012, .34)
    tablet = gag('tablet', 'tablet', ARKA_X - .045, FEET - .2, .07, rotation=-25)
    # Flag: held up by the pole, swung down and planted in front of Rook with a thud and a puff of dust.
    FX = (.45, FEET + .004)
    held = P['reach']['handR']
    flag = gag('flag', 'flag', *FX, .3, text='ROOK',
               tx=track((0, held['x'] - FX[0] * W), (T['plant'] - 6, held['x'] - FX[0] * W), (T['plant'], 0, 'ease-in-back')),
               ty=track((0, held['y'] + 170 - FX[1] * H), (T['plant'] - 6, held['y'] + 150 - FX[1] * H), (T['plant'], 0, 'ease-in-back')))
    dust = gag('dust', 'dust', *FX, .12, count=10, seed=3, level=[(0, 0), (T['plant'], .02), (T['plant'] + 30, 1)])
    # Phone: in the right hand for the selfie, then held in front for reading.
    PX = (.5, .5)
    sel, tired, typ = P['selfie']['handR'], P['selfie-tired']['handR'], P['type']['handR']
    phone = gag('phone', 'phone', *PX, .05,
                tx=track((0, sel['x'] - PX[0] * W), (T['skip1'] - 1, sel['x'] - PX[0] * W), (T['skip1'], tired['x'] - PX[0] * W), (T['skip2'], tired['x'] - PX[0] * W),
                         (T['read'], typ['x'] - PX[0] * W, 'smoothstep'), (T['step'], typ['x'] - PX[0] * W), (T['stepped'], typ['x'] - 190 - PX[0] * W, 'smoothstep')),
                ty=track((0, sel['y'] - PX[1] * H), (T['skip1'] - 1, sel['y'] - PX[1] * H), (T['skip1'], tired['y'] - PX[1] * H), (T['skip2'], tired['y'] - PX[1] * H),
                         (T['read'], typ['y'] - 10 - PX[1] * H, 'smoothstep')),
                opacity=track((0, 0), (T['selfie'] - 1, 0), (T['selfie'] + 4, 1), (T['skip2'] - 1, 1), (T['skip2'], 0), (T['read'] - 6, 0), (T['read'], 1)))
    flash = gag('flash', 'flash', 0, 0, .1, screen=True, opacity=track((0, 0), (T['snap'], 0), (T['snap'] + 2, .85), (T['snap'] + 8, 0)))
    chat = gag('chat', 'chat', **CHAT, screen=True, opacity=show(T['send'] - 6), messages=[
        {'frame': T['send'], 'from': 'rook', 'photo': True, 'text': 'First selfie on Mars 😎 History.',
         'progress': [{'frame': T['send'], 'value': 0}, {'frame': T['wait_end'], 'value': .04}, {'frame': T['skip1'], 'value': .9}, {'frame': T['delivered'], 'value': 1}]},
        {'frame': T['skip2'] + 8, 'from': 'system', 'text': '40 minutes since sent'},
        {'frame': T['reply'], 'from': 'houston', 'note': 'sent 20 min ago', 'text': "Looks great! Small thing: you're standing on the solar panel 🙂"}])
    layers = mars() + [panel, flag, dust, rock, rook, arka, tablet, phone, GRADE, flash, chat,
                       timecard('t1', '20 minutes later', T['skip1'], T['skip1'] + 70), timecard('t2', '20 more minutes later', T['skip2'], T['skip2'] + 70)]
    foot = (ROOK_X * W, FEET * H - 20)
    shots = [shot(0, 1.0, W / 2, H / 2), shot(T['selfie'] - 4, 1.35, ROOK_X * W + 60, H * .58), shot(T['skip1'], 1.0, W / 2, H / 2),
             shot(T['reply'] + 20, 1.25, ROOK_X * W + 40, H * .6), shot(T['feet'], 3.0, *foot), shot(T['back'], 1.0, W / 2, H / 2)]
    sounds = [('thud', T['plant'], -6), ('rook-heh', T['admire'] + 4, -6), ('shutter', T['snap'], -8), ('send', T['send'], -10), ('wind', T['wait_end'] - 40, -20),
              ('ding', T['delivered'], -12), ('ping', T['reply'], -8), ('rook-hmm', T['look'] + 10, -6), ('crickets', T['back'] + 20, -12)]
    add_scene('cold', D, layers, shots, sounds)


# ------------------------------------------------------------------------------------------------ 2. title
def title():
    D = S(3)
    layers = mars(blur=8) + [{'id': 'dim', 'kit': {'type': 'light', 'kind': 'vignette', 'radius': .2, 'color': '#1a0802', 'intensity': .8}, 'screen': True},
                             {'id': 'title', 'kit': {'type': 'prop', 'item': 'bigword', 'x': .5, 'y': .47, 'size': .17, 'text': 'MARS HAS LAG', 'color': '#ffd25e'},
                              'screen': True, **pop(4, None, (W / 2, H * .47))},
                             {'id': 'sub', 'kit': {'type': 'prop', 'item': 'caption', 'x': .5, 'y': .62, 'size': .2, 'text': 'starring Arka and Captain Rook', 'color': '#ffffff'},
                              'screen': True, 'opacity': show(S(.9))}]
    add_scene('title', D, layers, sounds=[('meme-boom', 4, -10)])


cold_open(); title()
C.write_board(SID, 'Mars Has Lag')
