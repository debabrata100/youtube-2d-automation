"""Short: "This Is How Small We Are" (5 Dec 2026): zoom out from Earth to the Milky Way over a Gaia Sky flight.
Script and fact check: stories/small-world-script.md. Flight: scripts/gaiasky/flight-small-world.py (camera.json gives the
on-screen positions of Earth, the Moon and the Sun in every frame, so the markers track the real objects).

The whole picture is one footage layer in the backdrop (global frame = footage frame); each beat is a scene with only its
narration and captions. Beat start times are fixed to the flight, so the scratch (and later the paid) narration is padded
to them.

Usage: python3 scripts/authoring/plan-small-world.py --script-only
       python3 scripts/scratch-narration.py stories/small-world.json jobs/small-world-scratch-1
       python3 scripts/authoring/plan-small-world.py assets/footage/small-world/camera.json
Render with --caption-style config/caption-styles/shorts-punch.json.
"""
import json, os, math, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from recipes import *  # noqa: F401,F403

ROOT = pathlib.Path(__file__).resolve().parents[2]
SID = 'small-world'
STORY = ROOT / f'stories/{SID}.json'
FPS = 30
TOTAL = 31.2
G0, G1 = 20.3, 26.6                # galaxy cut (before Gaia's star cloud turns into haze at 20.6 s) and the end of its zoom-out
TITLE = 'This Is How Small We Are'
TOPIC = ("Zooming out from Earth past the Moon (384,400 km, about 30 Earth diameters) and the Sun to the Milky Way; "
         "Gaia DR4 (ESA, 2 Dec 2026) measured nearly two billion stars; the Milky Way holds 100-400 billion stars")
BEATS = [  # (id, start seconds, intent, line)
    ('b1', 0.0, 'hook', "This is everyone you've ever known."),
    ('b2', 2.5, 'hook', 'Every city. Every ocean. Every person who ever lived.'),
    ('b3', 7.0, 'payoff', "That's the Moon. Thirty Earths away."),
    ('b4', 9.8, 'payoff', 'Keep going, and our whole world becomes a dot.'),
    ('b5', 13.8, 'payoff', 'Then the Sun becomes just another star.'),
    ('b6', 17.8, 'payoff', 'Gaia just mapped nearly two billion of them.'),
    ('b7', 22.0, 'payoff', 'All in one galaxy, with hundreds of billions more.'),
    ('b8', 26.8, 'closing', "And somewhere in there... is everyone you've ever known."),
]


def phrases(text, limit=22):
    out, cur = [], ''
    for w in text.split():
        if cur and len(cur) + 1 + len(w) > limit: out.append(cur); cur = w
        else: cur = (cur + ' ' + w).strip()
        if re.search(r'[.!?…:,]$', cur): out.append(cur); cur = ''
    return out + ([cur] if cur else [])


def write_story():
    beats = []
    for bid, start, intent, text in BEATS:
        ph = phrases(text)
        beats.append({'id': bid, 'sceneId': f'sw-{bid}', 'intent': intent, 'narration': ' '.join(ph), 'phrases': ph,
                      'phraseSpeakers': ['narrator'] * len(ph), 'startSeconds': start})
    story = {'schemaVersion': '1.0', 'id': SID, 'title': TITLE, 'topic': TOPIC, 'language': 'en-US',
             'targetAudience': 'English-speaking science-curious viewers aged 16-35', 'durationSeconds': 31.4,
             'padToSeconds': TOTAL, 'storyboard': f'storyboards/{SID}.json', 'candidatesReport': 'stories/small-world-script.md', 'beats': beats}
    STORY.write_text(json.dumps(story, indent=1, ensure_ascii=False) + '\n')
    return story


if __name__ == '__main__' and '--script-only' in sys.argv:
    s = write_story()
    print('wrote', STORY.name, len(s['beats']), 'beats,', sum(len(b['narration'].split()) for b in s['beats']), 'words,',
          sum(len(b['narration']) for b in s['beats']), 'characters')
    sys.exit(0)

# ------------------------------------------------------------------ storyboard
CAM = json.loads(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'assets/footage/small-world/camera.json').read_text())
FR = CAM['frames']
N_FRAMES = len(FR)
N_FILES = len(list((ROOT / 'assets/footage/small-world').glob('f_*.jpg'))) or N_FRAMES   # footage frame v shows camera frame v (aligned on export)
write_story()
ep = Episode(str(STORY), 'tall'); F = ep.F; W, H = F['W'], F['H']
ep.theme = 'photo-night'
ep.F['primary'] = 1.0
ep.deviation_tolerance = .3
GOLD, SKY, LIGHT = '#ffd25e', '#9fd4ff', '#eef1f8'
S = lambda sec: int(round(sec * FPS))


def visible(k, a, b): return [f for f in FR[S(a):S(b) + 1] if f[k]]


def track_path(k, a, b, step=1):
    pts = visible(k, a, b)[::step]
    return [{'frame': f['f'], 'x': round(f[k][0], 1), 'y': round(f[k][1], 1)} for f in pts]


def fade(a, b, inn=.25, out=.3):
    return track((0, 0), (S(a), 0), (S(a + inn), 1), (S(b - out), 1), (S(b), 0))


def distance_text(km):
    ly = km / 9.4607e12
    def sig(v):
        d = max(0, 1 - int(math.floor(math.log10(v))))
        return round(v, d) if d else int(round(v, 2 - len(str(int(v)))))   # two significant digits
    if ly >= .1: v = sig(ly); return f"{v:,} light-years from Earth" if v >= 10 else f"{v} light-years from Earth"
    if km >= 1e9: return f"{sig(km / 1e9):g} billion km from Earth"
    if km >= 1e6: return f"{sig(km / 1e6):g} million km from Earth"
    return f"{sig(km):,} km from Earth"


# The picture: the Gaia Sky flight, frame for frame.
backdrop_layers = [{'id': 'flight', 'footage': {'dir': 'footage/small-world', 'prefix': 'f_', 'digits': 5, 'ext': 'jpg', 'count': N_FILES, 'start': 0},
                    'opacity': track((0, 1), (S(G0), 1), (S(G0 + .5), 0))}]

# B7-B8: the Milky Way. Gaia Sky's galaxy model is foggy, so from 20.3 s the flight crossfades to NASA/JPL-Caltech's
# illustration (PIA10748, rotated 180 degrees so the Sun sits above the centre, clear of the captions) and zooms out from
# the Sun's position (Orion Spur, ~26,700 ly from the centre) until the whole galaxy fills the frame.
ep.asset('milkyway', 'nasa/small-world/milky-way-pia10748-r180.webp', 5600, 5600)
ep.assets[-1].update({'type': 'webp', 'transparent': False})
GC_G = (540, 960)                                  # image centre in group pixels (square image fitted to 1080 wide)
SUN_SRC = (2800, 5600 - 4190)                      # the Sun in the rotated image (source pixels)
SUN_G = (SUN_SRC[0] * 1080 / 5600, 420 + SUN_SRC[1] * 1080 / 5600)
S0, S1, S2 = 7.0, 1.12, 1.06                       # zoom at the cut, when the galaxy is whole, at the end
END_CENTRE = (540, 940)


def galaxy_at(t):
    """(scale, screen position of the galaxy centre) at time t: exponential zoom out, the Sun held at frame centre first."""
    if t <= G0: k = 0.0
    else: k = min(1.0, (t - G0) / (G1 - G0)); k = k * k * (3 - 2 * k)
    sc = math.exp(math.log(S0) + (math.log(S1) - math.log(S0)) * k)
    if t > G1: sc = S1 + (S2 - S1) * min(1.0, (t - G1) / (TOTAL + .2 - G1))
    start_c = (540 - sc * (SUN_G[0] - GC_G[0]), 960 - sc * (SUN_G[1] - GC_G[1]))   # Sun at the frame centre
    c = (start_c[0] + (END_CENTRE[0] - start_c[0]) * k, start_c[1] + (END_CENTRE[1] - start_c[1]) * k)
    return sc, c


keys = [(t / FPS) for t in range(S(G0), S(TOTAL + .2) + 1, 2)]
gal = [galaxy_at(t) for t in keys]
backdrop_layers.append({'id': 'milkyway', 'asset': 'milkyway', 'anchor': {'x': GC_G[0], 'y': GC_G[1]},
                        'opacity': track((0, 0), (S(G0), 0), (S(G0 + .5), 1)),
                        'scale': [{'frame': S(t), 'value': round(sc, 4)} for t, (sc, c) in zip(keys, gal)],
                        'x': [{'frame': S(t), 'value': round(c[0] - GC_G[0], 2)} for t, (sc, c) in zip(keys, gal)],
                        'y': [{'frame': S(t), 'value': round(c[1] - GC_G[1], 2)} for t, (sc, c) in zip(keys, gal)]})
SUN_ON_GALAXY = [{'frame': S(t), 'x': round(c[0] + sc * (SUN_G[0] - GC_G[0]), 1), 'y': round(c[1] + sc * (SUN_G[1] - GC_G[1]), 1)} for t, (sc, c) in zip(keys, gal)]
notes = []
# Progress device: distance from Earth, from 2.5 s (after the hook) to the end; updated every 2 frames.
texts, last = [], None
for f in FR[S(2.5):S(G0) + 1:2]:
    t = distance_text(f['distEarthKm'])
    if t != last: texts.append({'frame': f['f'], 'text': t}); last = t
# On the galaxy illustration the counter shows the distance the picture implies: the visible width of the painting (its
# ~100,000 ly disc is ~5,100 source px wide, so ~19.6 ly per px) seen across the frame's 32.6-degree horizontal view.
# It fades out over the crossfade and comes back with these values (a jump of scale, like the picture's).
LY_PER_PX, HALF_FOV_X = 100_000 / 5100, math.radians(16.3)
for fr in range(S(G0 + .7), S(TOTAL + .2) + 1, 2):
    sc, _ = galaxy_at(fr / FPS)
    width_ly = 1080 / (sc * 1080 / 5600) * LY_PER_PX
    txt = distance_text(width_ly / 2 / math.tan(HALF_FOV_X) * 9.4607e12)
    if txt != last: texts.append({'frame': fr, 'text': txt}); last = txt
notes.append({'id': 'counter', 'text': texts[0]['text'], 'texts': texts, 'x': W / 2, 'y': 205, 'size': 44, 'anchor': 'middle', 'variant': 'plain',
              'color': LIGHT, 'pop': False, 'opacity': track((0, 0), (S(2.5), 0), (S(2.9), .92), (S(G0), .92), (S(G0 + .3), 0), (S(G0 + .7), 0), (S(G0 + 1.0), .92))})
# B3: the Moon (ring) and the chain of 30 Earths from Earth to the Moon.
notes.append({'id': 'moon', 'text': 'MOON', 'x': 540, 'y': 300, 'variant': 'ring', 'size': 40, 'color': LIGHT, 'pop': True,
              'path': track_path('moon', 6.9, 10.2), 'ring': {'radius': 30, 'width': 4}, 'anchor': 'start', 'opacity': fade(7.0, 9.9)})
e_path = track_path('earth', 7.6, 10.0)
notes.append({'id': 'chain', 'text': '30 EARTHS', 'x': 540, 'y': 1400, 'path': e_path, 'size': 40, 'color': SKY, 'anchor': 'end',
              'chain': {'to': track_path('moon', 7.6, 10.0), 'count': 30, 'progress': track((0, 0), (S(8.1), 0), (S(9.3), 1, 'ease-out-cubic')),
                        'fillOpacity': .16, 'labelOffset': -70}, 'opacity': fade(8.1, 9.9, .1)})
# B4: Earth shrinks to a dot (ring); B5: the Sun becomes a star (ring); B8: "You are here".
notes.append({'id': 'earth', 'text': 'EARTH', 'x': 540, 'y': 960, 'variant': 'ring', 'size': 40, 'color': SKY, 'pop': True,
              'path': track_path('earth', 10.8, 13.9), 'ring': {'radius': 34}, 'anchor': 'start', 'opacity': fade(11.0, 13.8)})
notes.append({'id': 'sun', 'text': 'OUR SUN', 'x': 540, 'y': 960, 'variant': 'ring', 'size': 40, 'color': GOLD, 'pop': True,
              'path': track_path('sun', 15.2, 19.9), 'ring': {'radius': 40}, 'anchor': 'start', 'opacity': fade(15.4, 19.6)})
notes.append({'id': 'here', 'text': 'YOU ARE HERE', 'x': 540, 'y': 960, 'variant': 'ring', 'size': 46, 'color': GOLD, 'pop': True,
              'path': SUN_ON_GALAXY, 'ring': {'radius': 26, 'width': 5}, 'anchor': 'start', 'opacity': track((0, 0), (S(28.0), 0), (S(28.4), 1))})
# Credit for the real data, on the galaxy (nothing else at the top then).
notes.append({'id': 'credit', 'text': 'Real star positions: ESA/Gaia DR4 · Gaia Sky', 'x': W / 2, 'y': 266, 'size': 31, 'anchor': 'middle', 'variant': 'plain',
              'color': LIGHT, 'pop': False, 'opacity': fade(17.9, G0 + .3, .4, .4)})
notes.append({'id': 'credit2', 'text': "Milky Way: artist's illustration · NASA/JPL-Caltech", 'x': W / 2, 'y': 266, 'size': 31, 'anchor': 'middle', 'variant': 'plain',
              'color': LIGHT, 'pop': False, 'opacity': track((0, 0), (S(G0 + .8), 0), (S(G0 + 1.3), .7))})
# Series label (12 Dec 2026, Debabrata): "PART 1" from frame 0 (constant, so the loop still matches) and a short
# "Part 2" tease in the last seconds that fades out before the loop point. Part 2 must really follow within a week.
if os.environ.get('SW_PART1'):
    # Big and centred for the first 2.4 s (people decide in that time), then a small corner tag for the rest.
    notes.append({'id': 'part1big', 'text': 'PART 1', 'x': W / 2, 'y': 230, 'size': 64, 'anchor': 'middle', 'variant': 'pill',
                  'color': GOLD, 'pop': False, 'opacity': track((0, 1), (S(2.1), 1), (S(2.4), 0))})
    notes.append({'id': 'part1', 'text': 'PART 1', 'x': 64, 'y': 214, 'size': 38, 'anchor': 'start', 'variant': 'pill',
                  'color': GOLD, 'pop': False, 'opacity': track((0, 0), (S(2.2), 0), (S(2.5), 1))})
    notes.append({'id': 'part2', 'text': 'PART 2: BEYOND THE MILKY WAY', 'x': W / 2, 'y': 400, 'size': 50, 'anchor': 'middle',
                  'variant': 'pill', 'color': GOLD, 'pop': True, 'opacity': track((0, 0), (S(TOTAL - 2.7), 0), (S(TOTAL - 2.4), 1),
                                                                                     (S(TOTAL - .5), 1), (S(TOTAL - .2), 0))})
for n in notes:
    for k in ('path',):
        if k in n and not n[k]: raise SystemExit(f"{n['id']}: object never on screen in its window")
    if 'path' in n: n['x'], n['y'] = n['path'][0]['x'], n['path'][0]['y']
ep._backdrop = {'id': 'backdrop', 'width': W, 'height': H, 'layers': backdrop_layers, 'annotations': notes}

# Music: Event Horizon from 8.5 s: quiet pad under the first line, its hit (track 11.0 s) on "Every city" (2.5 s), its big
# swell (track 30.1 s) at 21.6 s as the galaxy zoom-out gets going; it dips for the last line so the loop starts quiet again.
# Render WITHOUT --music (that flag replaces these cues with the whole track from 0).
ep.music([('b1', 'assets/music/6-space-event-horizon.mp3', 8.5)], dropouts=[('b8', 0, 4.0)], gain_db=-3, target_lufs=-14, duck_ratio=2.2)
ep._audio['dropoutFloorDb'] = -14
ep._audio['musicCues'][0]['loop'] = False


def blank(bid):
    """Each beat is a scene with no picture of its own (the flight plays in the backdrop)."""
    return explain([], [Prop(prop(f'hold-{bid}', 'bigword', .5, .5, .01, text='.', color='#000000', opacity=track((0, 0))), None)], [], camera_preset=None)


# Sound design stays sparse (contemplative): a soft riser into the music hit, one whoosh on the galaxy crossfade.
SOUNDS = {'b1': [('whoosh', S(1.9), -22)], 'b6': [('whoosh', S(G0 - 17.8) - 3, -22)]}
for bid, *_ in BEATS:
    plan = blank(bid); plan['sounds'] = SOUNDS.get(bid, [])
    ep.scene(bid, plan)

if __name__ == '__main__':
    path, board = ep.write(sys.argv[2] if len(sys.argv) > 2 else None)
    board['backdrop'] = {'group': 'backdrop'}
    board['background'] = '#000000'
    for sc in board['scenes']:   # drop the recipe's automatic whoosh at every scene change; keep only SOUNDS
        bid = sc['id'].removeprefix('sw-')
        sc['sounds'] = [{'sound': n, 'frame': f, 'gainDb': g} for n, f, g in SOUNDS.get(bid, [])]   # black around the square galaxy image (it fades to black at its edges)
    path.write_text(json.dumps(board, indent=2, ensure_ascii=False) + '\n')
    print('wrote', path.name, sum(s['durationFrames'] for s in board['scenes']), 'frames;', N_FRAMES, 'footage frames')
