"""Comedy Short "Black Hole" (27 Nov 2026), Debabrata's idea: four astronauts find a black hole. Pip presses the thruster
button on his chest, jets across, swings once round the hole on a real zoom-whirl orbit and lands back in the group;
everyone laughs. Captain Rook thrusts in to do it "properly", and, as seen from outside, slows, freezes at the horizon,
reddens and fades. Silence. Then everyone hits their thrusters and flees.

Vertical 1080x1920, about 35 s, no words, toon characters (M4.5). All action stays inside the Shorts safe area
(roughly x 6-86 %, y 8-76 %: the player's buttons and title cover the right edge and the bottom).
Usage: python3 scripts/authoring/plan-black-hole.py
"""
import math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import comedy as C

C.W, C.H = 1080, 1920
C.FEET, C.FIG_H = .74, .245
from comedy import S, track, fig, gag, show, shot, add_scene  # noqa: E402
from cast import dress  # noqa: E402
import motion as M  # noqa: E402

W, H = C.W, C.H
import os
# BH_VARIANT=lib builds the comparison cut (storyboards/black-hole-lib.json): the escape voiced with YouTube Audio Library
# effects (dramatic crying, ringing cartoon hit, slide whistles, falling whistle) instead of the Pixabay cartoon screams.
VARIANT = os.environ.get('BH_VARIANT', '')
SID = 'black-hole-lib' if VARIANT == 'lib' else 'black-hole'
BH = (.5, .26)
BHX, BHY = BH[0] * W, BH[1] * H
BH_SIZE = .9
R = .15 * BH_SIZE * min(W, H)          # shadow radius in px, matches the kit
SLOTS = {'pip': .14, 'rook': .35, 'arka': .56, 'nova': .77}
FACING = {'pip': 'right', 'rook': 'right', 'arka': 'left', 'nova': 'left'}


def body(who):
    """Centre of a figure's body in group px (the anchor for spins and scaling)."""
    return SLOTS[who] * W, (C.FEET - C.FIG_H * .5) * H


def crew(who, poses, faces, thrust=None, laugh=None, shadow=None):
    base = 'rook' if who == 'rook' else 'arka'
    layer = fig(who, base, poses, faces, x=SLOTS[who])
    kit = layer['kit']
    # M4.6 cast look (scripts/authoring/cast.py), lit by the black hole: the light comes from its direction for each slot.
    hx, hy = SLOTS[who] * W, (C.FEET - C.FIG_H * .8) * H
    dress(kit, who, C.FIG_H, light=round(math.degrees(math.atan2(BHX - hx, hy - BHY))), rim='#ffb35c')
    if shadow: kit['shadow'] = [{'frame': f, 'value': v} for f, v in shadow]
    if FACING[who] == 'left': kit['facing'] = 'left'
    else: kit.pop('facing', None)  # Pip uses Arka's base kit, which faces left
    if laugh: kit['laugh'] = [{'frame': f, 'value': v} for f, v in laugh]
    if thrust: kit['thrust'] = [{'frame': f, 'value': v} for f, v in thrust]
    return layer


# Laughing is acted, not flapped: each crewmate holds a few laugh poses for a second or more, and the `laugh` track
# (intensity 0..1) shakes the body in a "ha-ha" rhythm, opens the mouth in time and, near full, brings tears.
SLAP = lambda f: [(f, 'laugh-slap-up', 7), (f + 7, 'laugh-slap', 3, 'ease-out-cubic')]


def unwrap(angles):
    out = list(angles)
    for i in range(1, len(out)):
        while out[i] - out[i - 1] > 180: out[i] -= 360
        while out[i] - out[i - 1] < -180: out[i] += 360
    return out


def tracks_from(points, who, extra=None):
    """Layer x/y tracks carrying the body centre through (frame, x, y[, ease]) points; plus any extra tracks."""
    bx, by = body(who)
    out = {'x': track(*[(p[0], p[1] - bx, *(p[3:] or ['smoothstep'])) for p in points]),
           'y': track(*[(p[0], p[2] - by, *(p[3:] or ['smoothstep'])) for p in points]), 'anchor': {'x': bx, 'y': by}}
    for k, v in (extra or {}).items(): out[k] = track(*v)
    return out


def short():
    # Retimed (improvement pass): a quicker start, a 4.7 s orbit (was 6.3 s), a shorter stare and ending: about 29 s in all.
    # v3 story (30 Nov, Debabrata): Pip announces a SLINGSHOT and flies it; the crew goes "oooh!". Rook tries the same, misses
    # it and freezes at the edge: everyone laughs at him. When he turns red the laughter stops dead; silence; they flee.
    T = dict(amazed=0, shrug=56, press1=82, burn1=96, back=221)
    T.update(thumbs=T['back'] + 38, ooh=T['back'] + 6)
    T.update(knuckles=T['back'] + 58); T.update(press2=T['knuckles'] + 36); T.update(burn2=T['press2'] + 12)
    # Rook's fall is computed first: its freeze time sets the rest of the timeline.
    rx_, ry_ = body('rook')
    rs_disp = R * 1.15
    fall = M.horizon_fall((rx_, ry_), (BHX, BHY), rs_disp, 200, 60)
    fall = M.accel_warp([(x, y, r) for x, y, r in fall], 200, 18)
    freeze = next(i for i, (_, _, r) in enumerate(fall) if r < rs_disp * 1.01)
    T['freeze'] = T['burn2'] + freeze
    # After the freeze: the crew laughs at frozen Rook (3 s), he turns red, the laughter stops dead, a silent stare, the flee.
    T['laugh'] = T['freeze'] + 8; T['red'] = T['laugh'] + 90
    T.update(stop_pip=T['red'], stop_arka=T['red'] + 2, stop_nova=T['red'] + 4)
    T['rookcu'] = T['laugh'] + 58; T['stare'] = T['red'] + 16
    T['gone'] = T['red'] + 60
    T['press3'] = T['stare'] + 34; T['flee'] = T['press3'] + 10
    # 24 s cut (29 Nov, Debabrata): no dead air after the flee. Pip zips back with the sign as soon as he is off screen,
    # the question reads over the gag, and the camera pushes back into the opening shot so the Short loops.
    T['empty'] = T['flee'] + 73; T['gag'] = T['empty'] + 5; D = T['gag'] + 74   # the sign's question stays readable ~1.5 s

    # --- Pip: presses the chest button, thrusters fire (4/5 s of constant acceleration), then the orbit carries him: a real
    # zoom-whirl swing in the Paczynski-Wiita potential, fastest at the closest point, ending back where he started.
    bx, by = body('pip')
    best = None
    for k in range(0, 15):
        eps = .065 + k * .0025
        raw, turn = M.whirl((bx, by), (BHX, BHY), R * .81, eps, max_steps=200000, side=-1)
        if turn is None or abs(turn) < 250: continue
        rr = [math.hypot(x - BHX, y - BHY) for x, y, *_ in raw]; ip = rr.index(min(rr)); r0 = rr[0]
        ie = next((i for i in range(ip, len(rr)) if rr[i] >= r0 * .98), len(rr) - 1)
        miss = math.hypot(raw[ie][0] - bx, raw[ie][1] - by)
        if best is None or miss < best[0]: best = (miss, raw[:ie + 1], eps, min(rr))
    _, raw, eps, peri = best
    span = T['back'] - T['burn1']
    peri_frame = None
    fly = M.accel_warp(M.resample(raw, 400), span, 24)
    head = unwrap([h + 90 for _, _, h in fly])
    dd = [math.hypot(x - BHX, y - BHY) for x, y, _ in fly]; peri_frame = T['burn1'] + dd.index(min(dd))
    pip_pts = [(0, bx, by), (T['burn1'], bx, by)] + \
              [(T['burn1'] + i, x, y, 'linear') for i, (x, y, _) in enumerate(fly) if i and (i % 2 == 0 or i == span)]
    pip_rot = [(0, 0), (T['burn1'] - 6, 0), (T['burn1'] + 4, head[4], 'smoothstep')] + [(T['burn1'] + i, head[i], 'linear') for i in range(6, span, 2)] + \
              [(T['back'], head[-1], 'linear'), (T['back'] + 16, round(head[-1] / 360) * 360, 'ease-out-back')]
    pip_scale = [(0, 1), (T['burn1'], 1)] + [(T['burn1'] + i, .72 + .28 * min(1, max(0, (math.hypot(x - BHX, y - BHY) - peri) / (R * 3))), 'linear')
                                             for i, (x, y, _) in enumerate(fly) if i and i % 6 == 0 and i < span - 3] + [(T['back'], 1, 'smoothstep')]
    pip = crew('pip', [(0, 'hands-on-hips'), (18, 'point-right', 8, 'ease-out-back'), (T['shrug'], 'shrug', 8, 'ease-out-back'),
                       (T['press1'], 'press', 8, 'ease-out-back'), (T['burn1'], 'dive', 6, 'ease-out-back'), (T['burn1'] + 60, 'windmill', 6),
                       (T['back'], 'land', 4, 'ease-out-cubic'), (T['back'] + 16, 'stand', 10),
                       (T['thumbs'], 'thumbs-up', 8, 'ease-out-back'), (T['thumbs'] + 30, 'hands-on-hips', 10),
                       # Laughs at Rook: hand on the helmet, belly, two thigh slaps, belly; frozen mid-laugh when Rook turns red.
                       (T['laugh'], 'laugh-back', 8)] + [(T['laugh'] + 30, 'laugh-belly', 10)] + SLAP(T['laugh'] + 50) + SLAP(T['laugh'] + 66) +
               [(T['stop_pip'], 'stand', 10), (T['press3'], 'press', 4), (T['flee'], 'windmill', 4)],
               [(0, 'smug'), (18, 'grin'), (T['shrug'], 'smug'), (T['burn1'], 'grin'), (T['burn1'] + 60, 'scream'), (T['back'], 'dizzy'), (T['thumbs'], 'grin'),
                (T['thumbs'] + 30, 'smug'), (T['laugh'], 'laugh'), (T['stop_pip'], 'neutral'), (T['stop_pip'] + 12, 'shocked'), (T['flee'], 'scream')],
               laugh=[(T['laugh'], 0), (T['laugh'] + 5, .85), (T['stop_pip'] - 2, .85), (T['stop_pip'], 0)],
               shadow=[(0, .7), (T['burn1'], .7), (T['burn1'] + 8, 0), (T['back'] - 6, 0), (T['back'] + 2, .7), (T['flee'] + 38, .7), (T['flee'] + 44, 0)],
               thrust=[(0, 0), (T['burn1'] - 1, 0), (T['burn1'] + 3, 1), (T['burn1'] + 24, 1), (T['burn1'] + 30, 0),
                       # Pip's pack won't start: three sad puffs while he paddles, then it fires.
                       (T['flee'] - 1, 0), (T['flee'] + 2, .55), (T['flee'] + 5, 0), (T['flee'] + 18, .5), (T['flee'] + 21, 0), (T['flee'] + 28, .45), (T['flee'] + 31, 0),
                       (T['flee'] + 39, 0), (T['flee'] + 41, 1), (T['flee'] + 105, 1)])
    pip.update(tracks_from(pip_pts, 'pip', {'scale': pip_scale, 'rotate': pip_rot}))
    dizzy = gag('dizzy', 'dizzy', SLOTS['pip'], C.FEET - C.FIG_H * 1.08, .15, level=[(0, 0), (T['back'], 0), (T['back'] + 4, 1), (T['thumbs'] - 5, 1), (T['thumbs'] + 20, 0)])

    # --- Rook: laughs hardest, cracks his knuckles, presses his button and burns straight at the hole. Seen from far away he
    # speeds up, then slows and freezes at the horizon (Schwarzschild coordinate time). He turns to wave just before it.
    toward = math.degrees(math.atan2(BHX - rx_, -(BHY - ry_)))
    # "Oooh!" with the others (arms up), then his turn: cracks his knuckles, calls his own SLINGSHOT, dives straight in.
    rook = crew('rook', [(0, 'scared'), (T['ooh'], 'cheer', 8, 'ease-out-back'), (T['ooh'] + 34, 'stand', 10)] +
                [(T['knuckles'], 'knuckles', 8, 'ease-out-back'), (T['knuckles'] + 22, 'chest-out', 8), (T['press2'], 'press', 6, 'ease-out-back'),
                 (T['burn2'], 'dive', 6, 'ease-out-back'), (T['freeze'] - 22, 'thumbs-up', 12, 'smoothstep')] +
                # The button: as the camera loops back, frozen Rook gives one tiny wave ("still waving"), then freezes again.
                [(D - 13, 'wave', 4, 'ease-out-back'), (D - 5, 'thumbs-up', 4)],
                [(0, 'shocked'), (T['ooh'] + 30, 'happy'), (T['knuckles'] - 6, 'grin'), (T['knuckles'], 'smug'), (T['burn2'], 'grin'), (T['freeze'] - 22, 'smug'), (D - 13, 'grin'), (D - 5, 'smug')],
                shadow=[(0, .7), (T['burn2'], .7), (T['burn2'] + 8, 0)],
                thrust=[(0, 0), (T['burn2'] - 1, 0), (T['burn2'] + 3, 1), (T['burn2'] + 18, 1), (T['burn2'] + 24, 0)])
    r0 = fall[0][2]
    pts = [(0, rx_, ry_), (T['burn2'], rx_, ry_)] + \
          [(T['burn2'] + i, x, y, 'linear') for i, (x, y, _) in enumerate(fall[:freeze + 1]) if i and (i % 2 == 0 or i == freeze)]
    rook.update(tracks_from(pts, 'rook', {
        'scale': [(0, 1), (T['burn2'], 1)] + [(T['burn2'] + i, .45 + .55 * (r - rs_disp) / (r0 - rs_disp), 'linear') for i, (_, _, r) in enumerate(fall[:freeze + 1]) if i and i % 4 == 0],
        'rotate': [(0, 0), (T['burn2'] - 2, 0), (T['burn2'] + 8, toward, 'smoothstep'), (T['freeze'] - 24, toward), (T['freeze'] - 4, 0, 'smoothstep')]}))
    # Frozen and still grinning while they laugh; then he reddens (the laugh dies as it lands) and slowly fades.
    rook['tint'] = track((0, 0), (T['red'] - 40, 0), (T['red'] + 4, 1, 'smoothstep'))
    rook['opacity'] = track((0, 1), (T['red'] + 20, 1), (T['red'] + 110, .3, 'smoothstep'), (D - 14, .3), (D - 10, .6), (D - 3, .6), (D - 1, .35))
    rook['kit']['tear'] = [{'frame': 0, 'value': 0}, {'frame': T['red'] - 6, 'value': 0}, {'frame': T['red'] + 22, 'value': 1}]
    edge = fall[freeze][:2]

    # --- Arka and Nova: amazed, laugh, laughter dies one by one, stare; then all three slap their buttons and burn away,
    # each in a different direction, visible for over a second before they leave the frame.
    def flee_tracks(who, angle_deg, t_burn, accel, pre=(), tilt=0, k=60, coast=20):
        # pre: [(frame, dx, dy, ease)] moves before the burn (the panicked lunge and bounce); the burn starts where they end.
        x0, y0 = body(who)
        pts = [(0, x0, y0)] + [(f, x0 + dx, y0 + dy, *e) for f, dx, dy, *e in pre]
        sx, sy = pts[-1][1], pts[-1][2]
        burn = M.thrust_burn((sx, sy), (math.sin(math.radians(angle_deg)), -math.cos(math.radians(angle_deg))), t_burn, k, coast, accel)
        pts += [(t_burn, sx, sy)] + [(f, x, y, 'linear') for f, x, y in burn[2::2]]
        wob = [(t_burn + i, angle_deg + 14 * math.sin(i / 3), 'linear') for i in range(8, k + coast, 4)]
        rot = [(0, 0)] + ([(pre[0][0], 0), (pre[-1][0], tilt, 'ease-out-cubic')] if pre else [])
        rot += ([(t_burn - 1, tilt)] if rot[-1][0] < t_burn - 1 else []) + [(t_burn + 4, angle_deg, 'smoothstep')]
        return tracks_from(pts, who, {'rotate': rot + wob}), (sx, sy)
    # Arka: belly laugh, two thigh slaps, leans over sideways, then holds his belly as it fades.
    arka = crew('arka', [(0, 'scared'), (T['ooh'] + 2, 'cheer', 8, 'ease-out-back'), (T['ooh'] + 40, 'stand', 12),
                         (T['laugh'] + 2, 'laugh-belly', 8)] + SLAP(T['laugh'] + 30) + SLAP(T['laugh'] + 46) +
                [(T['laugh'] + 62, 'laugh-lean', 10), (T['stop_arka'], 'stand', 8), (T['press3'] + 2, 'press', 4), (T['flee'] + 2, 'windmill', 4)],
                [(0, 'shocked'), (T['ooh'] + 36, 'happy'), (T['laugh'] + 2, 'laugh'),
                 (T['stop_arka'], 'neutral'), (T['stop_arka'] + 14, 'shocked'), (T['flee'], 'scream'), (T['flee'] + 9, 'dizzy'), (T['flee'] + 21, 'scream')],
                laugh=[(T['laugh'] + 2, 0), (T['laugh'] + 7, .9), (T['stop_arka'] - 2, .85), (T['stop_arka'], 0)],
                shadow=[(0, .7), (T['flee'] + 2, .7), (T['flee'] + 8, 0)],
                thrust=[(0, 0), (T['flee'] + 1, 0), (T['flee'] + 3, .5), (T['flee'] + 8, 0), (T['flee'] + 23, 0), (T['flee'] + 25, 1), (T['flee'] + 90, 1)])
    # The pile-up: Arka and Nova panic straight into each other, bonk heads, bounce apart, then blast off.
    trk, arka_launch = flee_tracks('arka', 200, T['flee'] + 24, 2.6, pre=[(T['flee'] + 2, 0, 0), (T['flee'] + 8, 44, -62, 'ease-out-cubic'),
                                                                        (T['flee'] + 17, 44, -62), (T['flee'] + 23, -16, -42, 'ease-out-back')], tilt=-18, k=22, coast=8)
    arka.update(trk)
    # Nova: points at Pip, folds over, rocks back with a hand on her helmet, then holds her belly as it fades.
    nova = crew('nova', [(0, 'scared'), (T['ooh'] + 4, 'cheer', 8, 'ease-out-back'), (T['ooh'] + 44, 'stand', 12),
                         (T['laugh'], 'laugh-point-fwd', 8, 'ease-out-back'), (T['laugh'] + 34, 'laugh-double', 10),
                         (T['laugh'] + 62, 'laugh-back', 10), (T['stop_nova'], 'stand', 8), (T['press3'] + 6, 'press', 4), (T['flee'] + 8, 'windmill', 4)],
                [(0, 'shocked'), (T['ooh'] + 40, 'happy'), (T['laugh'], 'laugh'),
                 (T['stop_nova'], 'neutral'), (T['stop_nova'] + 12, 'shocked'), (T['flee'], 'scream'), (T['flee'] + 9, 'dizzy'), (T['flee'] + 21, 'scream')],
                laugh=[(T['laugh'], 0), (T['laugh'] + 5, 1), (T['stop_nova'] - 2, .9), (T['stop_nova'], 0)],
                shadow=[(0, .7), (T['flee'] + 2, .7), (T['flee'] + 8, 0)],
                thrust=[(0, 0), (T['flee'] + 1, 0), (T['flee'] + 3, .5), (T['flee'] + 8, 0), (T['flee'] + 25, 0), (T['flee'] + 27, 1), (T['flee'] + 90, 1)])
    trk, nova_launch = flee_tracks('nova', 120, T['flee'] + 26, 2.6, pre=[(T['flee'] + 2, 0, 0), (T['flee'] + 8, -44, -62, 'ease-out-cubic'),
                                                                        (T['flee'] + 17, -44, -62), (T['flee'] + 25, 20, -42, 'ease-out-back')], tilt=18, k=22, coast=8)
    nova.update(trk)
    # Pip flees down-left: append his burn after the orbit tracks.
    fx, fy = body('pip')
    PB = T['flee'] + 40   # Pip's real launch, after the sputter (the others are long gone)
    burn = M.thrust_burn((fx, fy), (math.sin(math.radians(240)), -math.cos(math.radians(240))), PB, 60, 20, .6)
    hops = [(T['flee'] + 3, -16), (T['flee'] + 7, 0), (T['flee'] + 19, -13), (T['flee'] + 23, 0), (T['flee'] + 29, -9), (T['flee'] + 33, 0)]
    pip['x'] += [{'frame': T['flee'], 'value': 0}, {'frame': PB, 'value': 0}] + [{'frame': f, 'value': round(x - fx, 2), 'ease': 'linear'} for f, x, _ in burn[2::2]]
    pip['y'] += [{'frame': T['flee'], 'value': 0}] + [{'frame': f, 'value': v, 'ease': 'ease-out-cubic' if v else 'smoothstep'} for f, v in hops] + \
                [{'frame': PB, 'value': 0}] + [{'frame': f, 'value': round(y - fy, 2), 'ease': 'linear'} for f, _, y in burn[2::2]]
    last = pip['rotate'][-1]['value']
    pip['rotate'] += [{'frame': T['flee'] - 1, 'value': last}, {'frame': T['flee'] + 10, 'value': last - 8, 'ease': 'smoothstep'}, {'frame': T['flee'] + 24, 'value': last + 8, 'ease': 'smoothstep'},
                      {'frame': PB - 1, 'value': last}, {'frame': PB + 4, 'value': last + 240 - 360, 'ease': 'smoothstep'}] + \
                     [{'frame': PB + i, 'value': round(last - 120 + 14 * math.sin(i / 3), 2), 'ease': 'linear'} for i in range(8, 80, 4)]
    # Exit puffs where each one stood, and stars where Arka and Nova bonked heads.
    puffs = [gag(f'puff-{w}', 'dust', p[0] / W, (p[1] + C.FIG_H * H * .3) / H, .22, color='#cfe2ff', count=12, seed=k + 20,
                 level=[(0, 0), (t, 0), (t + 30, 1)]) for k, (w, p, t) in enumerate([('arka', arka_launch, T['flee'] + 26), ('nova', nova_launch, T['flee'] + 28), ('pip', (fx, fy), PB + 1)])]
    bonk_x = (SLOTS['arka'] + SLOTS['nova']) / 2
    bonk = [gag('bonk-stars', 'dizzy', bonk_x, (body('arka')[1] - 70 - C.FIG_H * H * .38) / H, .14, level=[(0, 0), (T['flee'] + 7, 0), (T['flee'] + 9, 1), (T['flee'] + 33, 1), (T['flee'] + 39, 0)])]
    # Pip's face: the first puff fails (shocked), then the scream when it finally fires.
    pip['kit']['faces'] = sorted(pip['kit']['faces'] + [{'frame': T['flee'] + 8, 'face': 'shocked'}, {'frame': PB, 'face': 'scream'}], key=lambda k: k['frame'])

    # --- Closing gag: after the fact card, Pip zips back in carrying a NO JUMPING sign, plants it beside the hole (bonk),
    # gives a thumbs-up and zips off again. The sign stays for the subscribe line and the loop back to the opening warning.
    G = T['gag']
    # Pip's launch keys run past G while he is already off screen: drop them so the gag's keys follow on.
    for key in ('x', 'y', 'rotate'):
        pip[key] = [k for k in pip[key] if k['frame'] <= G]
    pip['kit']['thrust'] = [k for k in pip['kit']['thrust'] if k['frame'] < G]
    SX, SY = BHX + R * 1.25, BHY + R * 2.05   # board's right edge inside the Shorts safe area (~82 %)
    tgt, start, exit_ = (SX - 215, SY + 40), (-170, SY + 430), (-220, SY + 760)
    off = lambda p: (round(p[0] - fx, 2), round(p[1] - fy, 2))
    for axis, k in (('x', 0), ('y', 1)):
        pip[axis] += [{'frame': G + 1, 'value': off(start)[k]}, {'frame': G + 14, 'value': off(tgt)[k], 'ease': 'ease-out-cubic'},
                      {'frame': G + 40, 'value': off(tgt)[k]}, {'frame': G + 54, 'value': off(exit_)[k], 'ease': 'smoothstep'}]
    pip['rotate'] += [{'frame': G + 1, 'value': 30}, {'frame': G + 12, 'value': 0, 'ease': 'ease-out-cubic'}, {'frame': G + 40, 'value': 0},
                      {'frame': G + 46, 'value': -50, 'ease': 'smoothstep'}]
    pk = pip['kit']
    pk['poses'] += [{'frame': G + 1, 'pose': 'dive', 'blend': 1}, {'frame': G + 12, 'pose': 'land', 'blend': 4, 'ease': 'ease-out-cubic'},
                    {'frame': G + 17, 'pose': 'present', 'blend': 6}, {'frame': G + 26, 'pose': 'thumbs-up', 'blend': 6, 'ease': 'ease-out-back'},
                    {'frame': G + 41, 'pose': 'dive', 'blend': 4}]
    pk['faces'] += [{'frame': G + 1, 'face': 'grin'}, {'frame': G + 24, 'face': 'smug'}]
    pk['thrust'] += [{'frame': G, 'value': 0}, {'frame': G + 2, 'value': 1}, {'frame': G + 11, 'value': 1}, {'frame': G + 14, 'value': 0},
                     {'frame': G + 40, 'value': 0}, {'frame': G + 42, 'value': 1}, {'frame': G + 66, 'value': 1}]
    carry = lambda p: (round(p[0] + 215 - SX, 2), round(p[1] - 40 - SY, 2))
    sign = gag('sign', 'sign', SX / W, SY / H, .28, text='GONE?|or waving?', seed=5,
               # fades out as the camera pushes back into the opening shot (frame 0 has no sign; nothing half off screen)
               opacity=track((0, 0), (G + 1, 0), (G + 2, 1), (D - 14, 1), (D - 6, 0)),
               tx=track((0, carry(start)[0]), (G + 1, carry(start)[0]), (G + 14, 0, 'ease-out-cubic')),
               ty=track((0, carry(start)[1]), (G + 1, carry(start)[1]), (G + 14, 0, 'ease-out-cubic')),
               scale=track((0, 1), (G + 20, 1), (G + 23, 1.18, 'ease-out-cubic'), (G + 30, 1, 'ease-out-back')), anchor={'x': SX, 'y': SY})

    # --- Gaze: everyone watches the action. Before the jump they stare up at the hole; during Pip's swing their eyes follow
    # him; during Rook's dive they follow him and keep staring at the spot where he froze and faded.
    def look(who, target):
        hx, hy = SLOTS[who] * W, (C.FEET - C.FIG_H * .85) * H
        dx, dy = target[0] - hx, target[1] - hy
        d = math.hypot(dx, dy) or 1
        return round(dx / d * .9, 3), round(dy / d * .9, 3)
    pip_at = lambda f: fly[min(len(fly) - 1, max(0, f - T['burn1']))][:2]
    rook_at = lambda f: fall[min(freeze, max(0, f - T['burn2']))][:2]
    def gaze_for(who):
        keys = [(0, *look(who, (BHX, BHY)))]
        if who != 'pip':
            keys += [(T['burn1'] - 4, *look(who, (BHX, BHY)))] + [(f, *look(who, pip_at(f))) for f in range(T['burn1'], T['back'] + 1, 6)]
            keys += [(T['back'] + 10, *look(who, body('pip'))), (T['back'] + 52, 0, 0)]
        else:
            keys += [(T['burn1'] - 2, *look(who, (BHX, BHY))), (T['burn1'] + 2, 0, 0)]
        if who != 'rook':
            keys += [(T['burn2'] - 6, 0, 0)] + [(f, *look(who, rook_at(f))) for f in range(T['burn2'], T['freeze'] + 1, 6)]
            keys += [(T['flee'] - 12, *look(who, edge)), (T['flee'], 0, 0)]
        else:
            keys += [(T['knuckles'] + 22, *look(who, (BHX, BHY))), (T['burn2'] + 2, 0, -.6), (T['freeze'] - 20, 0, -.6), (T['freeze'] - 6, 0, .7)]
        keys.sort(key=lambda k: k[0])
        out, seen = [], set()
        for f, x, y in keys:
            if f in seen: continue
            seen.add(f); out.append({'frame': f, 'x': x, 'y': y})
        return out
    # Double take before the flee: eyes snap to a crewmate, back to frozen Rook, to the crewmate, back to Rook.
    mate = {'pip': 'arka', 'arka': 'nova', 'nova': 'arka'}
    def double_take(who, keys):
        p3 = T['press3']
        keys = [k for k in keys if not (p3 - 16 <= k['frame'] <= T['flee'])]
        mx = (SLOTS[mate[who]] * W, (C.FEET - C.FIG_H * .85) * H)
        for f, tgt in ((p3 - 16, mx), (p3 - 12, edge), (p3 - 8, mx), (p3 - 4, edge)):
            x, y = look(who, tgt); keys.append({'frame': f, 'x': x, 'y': y})
        keys.append({'frame': T['flee'], 'x': 0, 'y': 0})
        return sorted(keys, key=lambda k: k['frame'])
    for layer, who in ((pip, 'pip'), (rook, 'rook'), (arka, 'arka'), (nova, 'nova')):
        layer['kit']['gaze'] = gaze_for(who) if who == 'rook' else double_take(who, gaze_for(who))

    # --- Space, the black hole, the end card.
    # Background depth: stars, a faint nebula and a distant ringed planet sit at depth < 1, so camera moves shift them less
    # than the crew (parallax). The black hole gets a debris stream (busy in the opening, subtle later) and a warm glow that
    # flares when Pip whips past it.
    space = [dict({'id': 'stars', 'kit': {'type': 'sky', 'horizon': 1.0, 'stars': 160, 'seed': 9}}, depth=.25),
             gag('nebula', 'nebula', .3, .62, .95, seed=12, count=9, color='#6a4fc4', depth=.35),
             gag('planet', 'planet', .13, .41, .09, seed=4, color='#5f8fd6', rotation=-14, depth=.5),
             gag('glow', 'glow', *BH, 1.0, seed=2, color='#ffb35c', depth=.9,
                 level=[(0, .35), (peri_frame - 24, .35), (peri_frame, 1), (peri_frame + 30, .35)]),
             dict(gag('bh', 'blackhole', *BH, BH_SIZE, seed=3, count=26, scale=track((0, .96), (14, 1, 'ease-out-back')), anchor={'x': BHX, 'y': BHY})),
             gag('infall', 'infall', *BH, BH_SIZE, seed=8, count=9, level=[(0, 1), (70, 1), (110, .3)])]
    hook = [gag('hook', 'textcard', .46, .125, .064, color='#ffd25e', screen=True, text="DON'T MESS WITH|THE BLACK HOLE", opacity=track((0, 1), (66, 1), (80, 0)))]
    # Closing card, in two beats: a short fact in the story's own terms, then the question that splits viewers (both are true:
    # from outside Rook freezes and fades; from his own view he fell straight through). Read after everyone has fled.
    # v3: no text at the end (the fact and the question live in the pinned comment). Early on, a speech bubble and a
    # dotted flight plan tell the viewer Pip is doing a SLINGSHOT; Rook calls the same move before he misses it.
    plan = [{'x': round(x / W, 4), 'y': round(y / H, 4)} for i, (x, y, _) in enumerate(fly) if i % 4 == 0][:300]
    route = gag('route', 'route', .5, .5, .011, points=plan, level=[(0, 0), (22, 0), (T['press1'] + 2, 1)],
                opacity=track((0, 1), (T['back'] - 30, 1), (T['back'] + 4, 0)))
    # When Rook launches, Pip's route flashes back faintly: he flies straight across it, so the miss is visible.
    ghost = gag('route-ghost', 'route', .5, .5, .011, points=plan, color='#ffffff', level=[(0, 1)],
                opacity=track((0, 0), (T['press2'] - 4, 0), (T['burn2'] + 4, .6), (T['freeze'] + 6, .6), (T['laugh'] + 24, 0)))
    # Speech bubbles sit over the speaker's own helmet, tail pointing down at them; big enough to read on a phone.
    bub = lambda gid, who, a, b, dx, fs=.058: gag(gid, 'bubble', SLOTS[who] + dx, C.FEET - C.FIG_H * 1.3, fs, text='SLINGSHOT!', tail='left',
                                         opacity=track((0, 0), (a - 1, 0), (a + 4, 1), (b - 4, 1), (b, 0)),
                                         scale=track((0, .5), (a - 1, .5), (a + 8, 1, 'ease-out-back')),
                                         anchor={'x': SLOTS[who] * W, 'y': (C.FEET - C.FIG_H * 1.1) * H})
    fact = [route, ghost, bub('say-pip', 'pip', 18, T['burn1'] + 2, .105), bub('say-rook', 'rook', T['knuckles'] + 12, T['burn2'] + 2, 0, .05)]   # Rook's bubble centred: his close-up is zoomed 1.8x
    # The black hole as the straight man: it inhales (tightens, brightens, spins faster) as each jumper nears, spits Pip out
    # with a flare and a ring of sparks, and gives a small satisfied flicker when Rook freezes.
    bh = next(l for l in space if l['id'] == 'bh')
    kv = lambda *ks: [{'frame': int(f), 'value': v} for f, v in ks]
    bh['kit']['mood'] = kv((0, .15), (peri_frame - 40, .15), (peri_frame - 4, 1), (peri_frame + 26, .2), (T['burn2'] + 6, .2),
                           (T['freeze'] - 8, .9), (T['freeze'] + 4, .35), (T['freeze'] + 9, .7), (T['freeze'] + 40, .12))
    bh['kit']['burst'] = kv((0, 0), (peri_frame + 8, 0), (peri_frame + 36, 1))
    layers = space + puffs + [pip, sign, rook, arka, nova, dizzy] + bonk + hook + fact   # subscribe ask → pinned comment
    crew_top = (C.FEET - C.FIG_H * 1.15) * H
    mid = (edge[1] + C.FEET * H) / 2
    # Opening: start tight on the black hole as debris spirals in, then pull back fast to reveal the crew (motion from frame 0).
    shots = [shot(0, 1.9, BHX, BHY + H * .05), shot(30, 1.0, W / 2, H / 2, cut=False, ease='ease-out-cubic'),
             shot(56, 1.05, W / 2, H * .45, cut=False, ease='smoothstep'),
             shot(T['burn1'] - 4, .92, W * .47, H * .45, cut=False, ease='smoothstep'), shot(T['back'] - 10, 1.0, W / 2, H / 2, cut=False, ease='smoothstep'),
             # M4.6 reaction close-ups: Pip back from the swing (dizzy, thumbs up), Rook laughing hardest, the crew's stare.
             shot(T['back'] + 8, 2.3, max(W / 4.6, SLOTS['pip'] * W), C.FEET * H - C.FIG_H * H * .84 * .6),
             # The crew's "oooh!", then Rook's turn in close-up (knuckles, his own SLINGSHOT call), then wide for the dive.
             shot(T['ooh'] + 14, 1.04, W * .48, crew_top + H * .1),
             shot(T['knuckles'] - 4, 1.8, SLOTS['rook'] * W, C.FEET * H - C.FIG_H * H * 1.1 * .62),
             shot(T['press2'] - 6, 1.0, W / 2, H / 2),
             shot(T['freeze'] + 6, 1.15, W / 2, mid, cut=False, ease='smoothstep'),
             # They laugh at frozen Rook (wide, then the crew close), then his close-up as he turns red and the laugh dies.
             shot(T['laugh'] + 28, 1.6, (SLOTS['arka'] + SLOTS['nova']) / 2 * W - W * .08, C.FEET * H - C.FIG_H * H * .7),
             shot(T['rookcu'], 3.0, edge[0], edge[1] - C.FIG_H * H * 1.1 * .45 * .35),
             shot(T['stare'] - 1, 3.5, edge[0], edge[1] - C.FIG_H * H * 1.1 * .45 * .4, cut=False, ease='smoothstep'),
             shot(T['stare'], 1.6, (SLOTS['arka'] + SLOTS['nova']) / 2 * W, C.FEET * H - C.FIG_H * H * .7),
             shot(T['press3'] - 14, 1.0, W / 2, H / 2),
             shot(T['empty'], 1.0, W / 2, H / 2), shot(D - 14, 1.0, W / 2, H / 2),
             # Loop: push back in to the opening framing, so the last frame flows into the first.
             shot(D - 1, 1.9, BHX, BHY + H * .05, cut=False, ease='smoothstep')]
    # Code-made effects only where no recording fits yet (screams, the thruster's sustained hiss, swirl, boing, crickets, boom).
    # Opening impact: a low rumble and a swirl under the pull-back from the hole, so the first second is never silent.
    sounds = [('drone', 0, -4), ('swirl', 0, -6), ('swirl', 34, -12), ('slide-up', peri_frame + 8, -9), ('thruster', T['burn1'], -14), ('swirl', T['burn1'] + 40, -10), ('boing', T['back'] - 4, -8), ('thruster', T['burn2'], -15),
              # The laughter stops dead at the red moment: a low drone and a slow heartbeat under the silent stare.
              ('drone', T['red'] + 2, -15),
              *[(k, T['red'] + 10 + b + d, -11 if k == 'thud' else -13) for b in range(0, T['flee'] - T['red'] - 10, 26) for d, k in ((0, 'thud'), (7, 'thud'))],
              *([] if VARIANT == 'lib' else [('bonk', T['flee'] + 8, 2), ('boing', T['flee'] + 10, -8)]), ('thruster', T['flee'] + 24, -15), ('thruster', T['flee'] + 26, -16), ('thruster', T['flee'] + 41, -14), ('zip', T['gag'] + 2, -5), ('bonk', T['gag'] + 21, -4), ('zip', T['gag'] + 42, -6), ('swirl', D - 16, -8), ('rook-heh', D - 12, -12)]
    # Licensed YouTube Audio Library recordings (docs/MUSIC_SOURCES.md). One man's laugh, pitched up or down, voices each crewmate.
    LIB = 'assets/sfx/audio-library/'
    KNEE, MALE = LIB + 'man-laugh-and-knee-slap.mp3', LIB + 'male-laugh.mp3'
    PX = 'assets/sfx/pixabay/'
    clip = lambda f, a, b, frame, db=0, pitch=0: {'file': f, 'from': a, 'to': b, 'scene': 'short', 'frame': int(frame), 'gainDb': db, 'pitch': pitch}
    # Laughs end exactly when Rook turns red (pitch shifts speed a clip up, so leave a little room).
    lclip = lambda f, a, b, frame, db=0, pitch=0: clip(f, a, round(min(b, a + (T['red'] - frame) / 30 / (2 ** (max(0, pitch) / 12)) - .03), 2), frame, db, pitch)
    # The crew's amazed "oooh!" as Pip lands: the first reaction (0-1.9 s) of freesound_community "Small Crowd Reactions"
    # (Pixabay 6977, Debabrata's pick 30 Nov), as their arms go up.
    OOH = PX + 'small-crowd-reactions.mp3'
    OOH_CLIP = [clip(OOH, .05, 1.9, T['ooh'] + 1, 3)] if (pathlib.Path(__file__).resolve().parents[2] / OOH).exists() else []
    if not OOH_CLIP: print('NOTE: ' + OOH + ' missing: the "oooh!" is silent in this build')
    F = T['flee']
    PIXABAY_ESCAPE = [
        # Cartoon screams (Pixabay cartoon recordings, Debabrata's picks 29 Nov): the group's cartoon "AAAA" opens on the
        # double take and Arka's goofy scream joins; the head bonk chops both dead; half a beat of silence; then
        # "flying" cartoon screams as they zip off (Nova pitched higher). Pip whimpers after each failed puff, and his
        # launch scream (pitched up) falls away in three steps as he rockets off.
        clip(PX + 'funny-cartoon-scream.mp3', .12, .787, T['flee'] - 12, 4), clip(PX + 'funny-male-scream.mp3', .22, .62, T['flee'] - 4, 2),
        clip(PX + 'cartoon-scream.mp3', .05, .92, T['flee'] + 23, 4), clip(PX + 'cartoon-scream.mp3', .05, .92, T['flee'] + 26, 0, 5),
        *[clip(PX + 'funny-cartoon-cry.mp3', .28, .64, T['flee'] + d, 7, 4) for d in (5, 21, 31)],
        clip(PX + 'funny-cartoon-scream.mp3', .12, .8, T['flee'] + 41, 3, 5), clip(PX + 'funny-cartoon-scream.mp3', .8, 1.4, T['flee'] + 61, -2, 3),
        clip(PX + 'funny-cartoon-scream.mp3', 1.4, 1.88, T['flee'] + 79, -8, 0)]
    # Audio Library cut: they run away crying out loud. Arka wails and Nova (pitched up) joins on the double take; the
    # ringing cartoon hit is the bonk; slide whistles zip them away still sobbing; Pip sobs after each failed puff and
    # falls away on a falling whistle.
    CRY, RING, SLIDE, FALL = LIB + 'male-dramatic-crying.mp3', LIB + 'cartoon-ringing-hit.mp3', LIB + 'slide-whistle-up.mp3', LIB + 'falling-whistle.mp3'
    LIB_ESCAPE = [clip(CRY, 4.7, 5.37, F - 12, 10), clip(CRY, 1.8, 2.2, F - 4, 10, 5),
                  clip(RING, 1.45, 2.9, F + 8, 8),
                  clip(SLIDE, .5, 1.4, F + 23, 16), clip(SLIDE, .5, 1.4, F + 26, 14, 4),
                  clip(CRY, 5.37, 6.3, F + 24, 8), clip(CRY, 5.8, 6.25, F + 27, 8, 5),
                  *[clip(CRY, 1.95, 2.3, F + d, 8, 7) for d in (5, 21, 31)],
                  clip(FALL, .9, 3.7, F + 41, 20), clip(CRY, 8.6, 9.6, F + 41, 6, 7)]
    CLIPS = [clip(LIB + 'swoosh.mp3', 0, 1.49, 2, 6),
             clip(LIB + 'button-push.mp3', 20.3, 20.7, T['press1'] + 8, 18), clip(LIB + 'trunk-window-open-hydraulic-hiss.mp3', .38, .85, T['burn1'], 18),
             clip(LIB + 'swoosh.mp3', 0, 1.49, T['burn1'] + 26, -8),
             *OOH_CLIP,
             # Laughs at frozen Rook: Pixabay recordings (Pixabay Content License), one distinct voice per crewmate, all cut
             # off at the red moment.
             lclip(PX + 'group-of-friends-laughing.mp3', 0, 8.1, T['laugh'] + 2, 4),
             lclip(KNEE, 8.7, 12.5, T['laugh'] + 4, -5, 2), lclip(PX + 'female-laughing.mp3', 0, 3.1, T['laugh'] + 9, -1), lclip(PX + 'funny-men-laughing.mp3', 0, 2.09, T['laugh'] + 14, 0, -2),
             lclip(PX + 'laughing-man.mp3', .41, 5.5, T['laugh'] + 6, 16, 3),
             lclip(MALE, 0, 2.1, T['laugh'] + 50, 3, 2), lclip(PX + 'funny-men-laughing.mp3', 0, 2.09, T['laugh'] + 56, -3, -2),
             # Lead scream at the flee: Universfield "Shock Scream" (Debabrata's pick), unpitched; the other two sit under it.
             *(LIB_ESCAPE if VARIANT == 'lib' else PIXABAY_ESCAPE),
             clip(LIB + 'button-push.mp3', 20.3, 20.7, T['press2'] + 6, 18), clip(LIB + 'trunk-window-open-hydraulic-hiss.mp3', .38, .85, T['burn2'], 18),
             clip(LIB + 'swoosh.mp3', 0, 1.49, T['burn2'] + 10, -8),
             clip(LIB + 'button-push.mp3', 20.3, 20.7, T['press3'] + 4, 16), clip(LIB + 'button-push.mp3', 20.3, 20.7, T['press3'] + 9, 16),
             clip(LIB + 'trunk-window-open-hydraulic-hiss.mp3', .38, .85, T['flee'] + 24, 16), clip(LIB + 'trunk-window-open-hydraulic-hiss.mp3', .38, .85, T['flee'] + 26, 15),
             # Pip's sputter: three short, high, weak puffs, then the real burst.
             *[clip(LIB + 'trunk-window-open-hydraulic-hiss.mp3', .38, .58, T['flee'] + d, 4, 7) for d in (2, 18, 28)],
             clip(LIB + 'trunk-window-open-hydraulic-hiss.mp3', .38, .85, T['flee'] + 41, 16)]
    add_scene('short', D, layers, shots, sounds)
    # Licensed YouTube Audio Library music (docs/MUSIC_SOURCES.md): a low, mysterious bed from the first frame that cuts
    # out as Rook freezes (silence through the shock), then a playful chase for the escape, stopping before the final shot.
    global MUSIC
    MUSIC = {'music': 'cues', 'musicGainDb': -12, 'duckRatio': 4, 'targetLufs': -14, 'crossfadeSeconds': .3, 'musicCues': [
        {'source': 'assets/music/6-space-event-horizon.mp3', 'scene': 'short', 'frame': 0, 'until': T['red'], 'offsetSeconds': 10.2, 'gainDb': 12, 'loop': False},
        {'source': 'assets/music/2-playful-a-quirk-n-twerk.mp3', 'scene': 'short', 'frame': T['flee'] - 3, 'until': D, 'offsetSeconds': 11.6, 'gainDb': 2, 'loop': False}],
        'clips': CLIPS}
    print('periapsis', round(peri), 'px (shadow', round(R), ') freeze at', T['freeze'], 'gone', T['gone'])


MUSIC = None
short()
C.write_board(SID, 'Black Hole', MUSIC)
