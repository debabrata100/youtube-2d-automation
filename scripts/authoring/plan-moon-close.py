"""Short: "Our Moon Used to Be This Close" (5 Dec 2026). The first Short planned with the gahanarka-shorts skill
(claude/shorts-rule-checklist-v2.md; plan in claude/next-short-moon-used-to-be-close.md).

Engine: awe + loss. Frame 0: a real dusk horizon (NASA/Bill Ingalls, Syr Darya river, 2016) with a giant real Moon rising
behind the land (composite, labelled "illustration" after 2 s). Progress device: a year ticker at the top. The Moon shrinks
at every stop; the ending is the untouched real photo with tonight's Moon, then the giant Moon swells back (loop).

Usage: python3 scripts/authoring/plan-moon-close.py --script-only
       python3 scripts/scratch-narration.py stories/moon-used-to-be-close.json jobs/moon-close-scratch-1   (free review voice)
       python3 scripts/authoring/plan-moon-close.py [duration_seconds]
Render with --caption-style config/caption-styles/shorts-punch.json.
"""
import json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from recipes import *  # noqa: F401,F403
import recipes
LIGHT = '#eef1f8'
recipes.INK = LIGHT

ROOT = pathlib.Path(__file__).resolve().parents[2]
SID = 'moon-used-to-be-close'
STORY = ROOT / f'stories/{SID}.json'
N = 'narrator'
SHOTS = []


def line(bid, text, intent='explanation'):
    SHOTS.append((bid, intent, text))


TITLE = 'Our Moon Used to Be This Close'
TOPIC = ("The Moon formed about 4.5 billion years ago from impact debris much closer to Earth and has been receding since "
         "(lunar laser ranging: about 3.8 cm a year, using Apollo retroreflectors since 1969); Earth's day was a few hours long "
         "early on, about 19 h 1.4 billion years ago (Meyers & Malinverno 2018) and about 23.5 h 70 million years ago (de Winter et al. 2020)")
line('c1', 'This was our Moon.', intent='hook')
line('c2', 'Right after it formed, it was far closer, and many times bigger.', intent='hook')
line('c3', 'Its pull raised enormous tides.')
line('c4', 'And a day lasted only a few hours.')
line('c5', 'One point four billion years ago, a day was about nineteen hours.', intent='payoff')
line('c6', 'When dinosaurs looked up, a day was half an hour shorter than ours.', intent='payoff')
line('c7', 'In nineteen sixty-nine, Apollo left mirrors up there. We still bounce lasers off them.', intent='payoff')
line('c8', 'The Moon drifts away almost four centimetres every year.', intent='payoff')
line('c9', 'Our Moon is still leaving.', intent='closing')


def phrases(text, limit=22):
    out, cur = [], ''
    for w in text.split():
        if cur and len(cur) + 1 + len(w) > limit: out.append(cur); cur = w
        else: cur = (cur + ' ' + w).strip()
        if re.search(r'[.!?…:,]$', cur): out.append(cur); cur = ''
    return out + ([cur] if cur else [])


def write_story(duration):
    beats = []
    for bid, intent, text in SHOTS:
        ph = phrases(text)
        beats.append({'id': bid, 'sceneId': f'mc-{bid}', 'intent': intent, 'narration': ' '.join(ph), 'phrases': ph, 'phraseSpeakers': [N] * len(ph)})
    story = {'schemaVersion': '1.0', 'id': SID, 'title': TITLE, 'topic': TOPIC, 'language': 'en-US',
             'targetAudience': 'English-speaking science-curious viewers aged 16-35', 'durationSeconds': duration,
             'storyboard': f'storyboards/{SID}.json', 'candidatesReport': 'stories/moon-close-script.md', 'beats': beats}
    STORY.write_text(json.dumps(story, indent=1, ensure_ascii=False) + '\n')
    return story


if __name__ == '__main__' and '--script-only' in sys.argv:
    s = write_story(32)
    print('wrote', STORY.name, len(s['beats']), 'beats,', sum(len(b['narration'].split()) for b in s['beats']), 'words,', sum(len(b['narration']) for b in s['beats']), 'characters')
    sys.exit(0)

# ------------------------------------------------------------------ storyboard (9:16, real photos)
DURATION = int(sys.argv[1]) if len(sys.argv) > 1 else 32
write_story(DURATION)
ep = Episode(str(STORY), 'tall'); F = ep.F; W, H = F['W'], F['H']
ep.pop_db, ep.deviation_tolerance = -24, .3
ep.theme = 'photo-night'          # no ink boil on photos
ep.F['primary'] = 1.0
ep.backdrop(stars=0)
ep.music([('c1', 'assets/music/6-space-singularity.mp3', 10)], dropouts=[('c7', 0, .5)], gain_db=-17, target_lufs=-14)
GOLD, SKY = '#ffd25e', '#a9d8ff'
MOON = (540, 700)                 # the Moon layer's disc centre (1000 px wide at scale 1)
REAL = (648, 191, 109)            # tonight's Moon in the real photo: centre x, y and radius
G_SCALE, G_DY = 1.45, 380         # the giant Moon of frame 0: 1450 px wide, centre below mid-sky so it rises behind the land


def P(layer): return Prop(layer, None)
def end(word, **k): return A(word, edge='end', **k)


def photo(aid, file, anchor=(W / 2, H / 2), **tr):
    ep.asset(aid, f'nasa/moon-close/{file}.png', 1080, 1920)
    L = {'id': aid, 'asset': aid, 'anchor': {'x': anchor[0], 'y': anchor[1]}}
    for k, v in tr.items():
        if v is not None: L[k] = v if isinstance(v, list) else track((0, v))
    return P(L)


def sky(bright=None): return photo('sky', 'sky-clean', scale=track((0, 1.02)), brightness=bright)
def land(bright=None): return photo('land', 'land-fg', scale=track((0, 1.02)), brightness=bright)
def moon(scale, dy, bright=None, dx=None): return photo('moon', 'moon-haze', anchor=MOON, scale=scale, y=dy, x=dx, brightness=bright)


def word(pid, text, y, size, color, opacity, at=None):
    k = {'opacity': opacity}
    return P(prop(pid, 'bigword', .5, y, size, text=text, color=color, **k))


def tick(text, frm=None, till=None, y=.725, size=.06, color=GOLD, pid='year'):
    """The year ticker: on from `frm` (scene frame or anchor; None = whole shot) to `till`."""
    keys = [(0, 1)] if frm is None else [(0, 0), (plus(frm, -1), 0), (frm, 1)]
    if till is not None: keys += [(plus(till, -1), 1), (till, 0)]
    return word(f'{pid}-{text[:6]}', text, y, size, color, track(*keys))


def day(text, frm=None, till=None): return tick(text, frm, till, y=.77, size=.045, color=SKY, pid='day')


# c1 hook: frame 0 is the promise. The giant Moon is already rising behind the land; the ticker is the only text.
e1 = end('Moon.', beat='c1')
ep.scene('c1', explain([], [sky(), moon(track((0, G_SCALE), (e1, G_SCALE * 1.02)), track((0, G_DY + 40), (e1, G_DY))), land(),
                            tick('4.5 BILLION YEARS AGO')], [], camera_preset=None, sounds=[('boom', 0, -14)]))
# c2: far closer, many times bigger; the honest label comes in after the hook (>= 2 s).
ep.scene('c2', explain([], [sky(), moon(track((0, G_SCALE * 1.02), (end('bigger.'), G_SCALE * 1.08, 'smoothstep')), track((0, G_DY), (end('bigger.'), G_DY - 60, 'smoothstep'))), land(),
                            tick('4.5 BILLION YEARS AGO'),
                            word('illus', 'ILLUSTRATION · REAL PHOTOS: NASA', .2, .026, LIGHT, track((0, 0), (10, 0), (16, .8)))],
                       [], camera_preset=None))
# c3: enormous tides: the water rises over the land (camera shake + rumble).
T = A('tides.')
tide = photo('tide', 'tide', anchor=(W / 2, 1700), scale=track((0, 1), (plus(T, -12), 1), (plus(T, 10), 2.3, 'ease-out-cubic')), opacity=track((0, 0), (plus(T, -12), 0), (plus(T, -4), 1)))
ep.scene('c3', explain([], [sky(), moon(track((0, G_SCALE * 1.08)), track((0, G_DY - 60))), land(), tide, tick('4.5 BILLION YEARS AGO')], [],
                       camera_preset=None, sounds=[('rumble', plus(T, -10), -14)], shake=[(plus(T, -6), 18, .02)]))
# c4: a day of a few hours: sunlight flickers day-night-day quickly (brightness pulses on every layer).
fl = [(0, 1)]
for k in range(5):
    b = 6 + k * 9
    fl += [(b, 1), (b + 4, .5), (b + 8, 1)]
fl = track(*fl)
ep.scene('c4', explain([], [sky(fl), moon(track((0, G_SCALE * 1.08), (60, G_SCALE)), track((0, G_DY - 60), (60, G_DY - 120)), fl), land(fl),
                            tick('4.4 BILLION YEARS AGO'), day('A DAY: A FEW HOURS', A('day'))], [], camera_preset=None, sounds=[('tick', A('few'), -18)]))
# c5: 1.4 billion years ago: the Moon shrinks; day about 19 h.
S5 = A('One')
ep.scene('c5', explain([], [sky(), moon(track((0, G_SCALE), (plus(S5, 18), .85, 'smoothstep')), track((0, G_DY - 120), (plus(S5, 18), -40, 'smoothstep'))), land(),
                            tick('1.4 BILLION YEARS AGO'), day('A DAY: ~19 HOURS', A('nineteen'))], [], camera_preset=None, sounds=[('whoosh', S5, -18)]))
# c6: dinosaurs: smaller again; day 23.5 h.
S6 = A('dinosaurs')
ep.scene('c6', explain([], [sky(), moon(track((0, .85), (plus(S6, 18), .55, 'smoothstep')), track((0, -40), (plus(S6, 18), -220, 'smoothstep'))), land(),
                            tick('70 MILLION YEARS AGO'), day('A DAY: 23½ HOURS', A('half'))], [], camera_preset=None, sounds=[('whoosh', S6, -18)]))
# c7: pattern interrupt: cut to the real Apollo 11 retroreflector on the Moon (1969), slow push-in.
ep.scene('c7', explain([], [photo('mirror', 'apollo-mirror', anchor=(540, 700), scale=track((0, 1.05), (90, 1.15))), tick('1969', color=LIGHT),
                            word('a11', 'APOLLO 11 · REAL PHOTO', .2, .026, LIGHT, track((0, .8)))], [], camera_preset=None, sounds=[('ding', A('mirrors'), -18)]))
# c8-c9: today: the untouched real photo with tonight's Moon; "+3.8 cm / year"; then the giant Moon swells back (loop).
ep.scene('c8', explain([], [photo('real', 'sky-real', scale=track((0, 1.02), (90, 1.06))), tick('TODAY'), day('A DAY: 24 HOURS'),
                            word('cm', '+3.8 CM EVERY YEAR', .25, .05, GOLD, track((0, 0), (plus(A('four'), -1), 0), (A('four'), 1)))],
                       [], camera_preset=None, sounds=[('tick', A('four'), -16)]))
EL = end('leaving.', beat='c9')
swell = [(0, 0), (plus(EL, 2), 0), (plus(EL, 9), 1)]
ep.scene('c9', explain([], [photo('real', 'sky-real', scale=track((0, 1.06), (EL, 1.1))),
                            sky(), moon(track((0, .22), (plus(EL, 2), .22), (plus(EL, 12), G_SCALE, 'smoothstep')), track((0, -509), (plus(EL, 2), -509), (plus(EL, 12), G_DY + 40, 'smoothstep')), dx=track((0, 108), (plus(EL, 2), 108), (plus(EL, 12), 0, 'smoothstep'))),
                            land(), tick('TODAY', till=plus(EL, 6)), tick('4.5 BILLION YEARS AGO', frm=plus(EL, 6))],
                       [], camera_preset=None, sounds=[('whoosh', plus(EL, 2), -16)]))
# The composite layers in c9 sit hidden until the swell: fade them in with the swell.
for pr in ep.plans['c9']['props']:
    if pr.layer.get('id') in ('sky', 'moon', 'land'): pr.layer['opacity'] = track(*swell)

tag = note('brand-tag', 'GAHANARKA', 200, 250, 0, size=40, color=GOLD)   # top-left: the year ticker owns the bottom
tag.pop('opacity', None); tag['pop'] = False; tag['opacity'] = track((0, 0), (60, 0), (72, .85))   # rule v2: brand after the hook
ep._backdrop.setdefault('annotations', []).append(tag)

if __name__ == '__main__':
    path, board = ep.write(sys.argv[2] if len(sys.argv) > 2 else None)
    print('wrote', path.name, sum(s['durationFrames'] for s in board['scenes']), 'frames')
