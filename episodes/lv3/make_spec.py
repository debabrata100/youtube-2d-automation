"""Writes episodes/lv3/spec.json (long video 3: what happens when an asteroid hits our Moon).
Run from the repo root: python3 episodes/lv3/make_spec.py
Lines come from stories/lv3-moon-impact.json (script v3, locked 16 Dec 2026) via lines.py; shots, devices, sound
and notes are laid out here. Real NASA files that are not on disk yet fall back to a labelled placeholder
(see plugins.real), so the film always builds."""
import json, sys, os, re
sys.path.insert(0, os.path.dirname(__file__)); import lines as LN
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'scripts'))

S = dict(title='What Happens When an Asteroid Hits Our Moon', canvas=dict(w=1920, h=1080, fps=30),
         timing='episodes/lv3/timing.json', assets=['assets/nasa/lv3', 'assets/footage/lv3', 'assets/nasa', 'assets/nasa/moon-photos'],
         plugins='episodes/lv3/plugins.py', text=dict(adaptive=True))
S['lines'] = [dict(section=LN.SEC[i], text=t, pause=LN.PAUSE.get(i, 0.45), mark=LN.MARK.get(i)) for i, t in enumerate(LN.TEXT)]


def P(fn, to, frm=None, args=None, **kw):
    d = dict(type='plugin', fn=fn, to=to); d.update(kw)
    if frm is not None: d['from'] = frm
    if args: d['args'] = {k: ({'rel': v} if isinstance(v, str) and re.match(r'^(L\d|E\d|W\d|S:|SE:|title|total)', v) else v) for k, v in args.items()}
    return d


NASA = 'NASA'; LRO = 'NASA/GSFC/Arizona State University'; SVS = "NASA's Scientific Visualization Studio"; MSFC = 'NASA Marshall Space Flight Center (Meteoroid Environment Office)'
SKY = 'Stars: Yale Bright Star Catalogue'
exec(open(os.path.join(os.path.dirname(__file__), 'shots.py')).read())   # defines `shots` (kept apart: it is long)
S['shots'] = shots

C = lambda text, frm, to, y=880, size=86, color=(255, 214, 150), name='bebas', x='50%': dict(text=text, **{'from': frm}, to=to, x=x, y=y, **{'in': [frm, f'{frm}+0.35'], 'out': [f'{to}-0.3', to]}, style=dict(name=name, size=size, weight=None if name == 'bebas' else 600, color=list(color)))
S['devices'] = dict(
    overlays=[dict(fn='size_bar')],
    steps=[dict(at=a, n=n, title=t, sub=s, word='ROCK', dur=1.8, out=1.4) for a, n, t, s in [
        ('L7-0.05', 1, '30 CENTIMETRES', 'REAL · 17 MARCH 2013'), ('L14-0.05', 2, '60 METRES', 'WHAT IF · THE SIZE OF 2024 YR4'),
        ('L23-0.05', 3, '2 KILOMETRES', 'THE MONKS OF 1178'), ('L33-0.05', 4, 'ABOUT 6 KILOMETRES', 'REAL · TYCHO, 108 MILLION YEARS AGO'),
        ('L41-0.05', 5, 'ABOUT 260 KILOMETRES', 'REAL · THE FAR SIDE, 4.25 BILLION YEARS AGO'), ('L48-0.05', 6, 'A PLANET', 'THEIA · THE LEADING THEORY')]],
    sting={'from': 'title+0.6', 'to': 'L7-0.4', 'out': ['L7-0.9', 'L7-0.4'], 'wipe': 'title+1.8', 'text': 'GAHANARKA', 'y': 752, 'half': 380, 'rule': 150},
    callouts=[
        C('25 KM/S · ×25 A RIFLE BULLET', 'W8:twenty-five', 'E8+0.3', y=900, size=64),
        C('ABOUT 5 TONNES OF TNT', 'W9:five tonnes', 'E9+0.4', y=900, size=72),
        C('6.5 MILLION TONNES OF TNT', 'W15:six and', 'E15+0.5', y=880, size=80),
        C('ONE STUDY (PREPRINT, 2026)', 'W16:brighter', 'E16+0.6', y=960, size=34, name='oswald', color=(255, 255, 255)),
        C('UP TO 100,000 TONNES ESCAPE', 'W18:hundred', 'W18:tenth-0.1', y=900, size=64),
        C('UP TO 10% REACHES EARTH', 'W18:tenth', 'E18+0.4', y=900, size=64),
        C('10,000,000 TONNES TOWARD EARTH', 'W27:ten million', 'E27+0.4', y=900, size=64),
        C('85 KM WIDE · 4.7 KM DEEP', 'W35:eighty-five', 'E35+0.4', y=900, size=64),
        C('RAYS UP TO 1,500 KM', 'W36:fifteen', 'E36+0.4', y=900, size=64),
        C('2,500 KM ACROSS · 8 KM DEEP', 'W43:two and', 'E43+0.4', y=900, size=64),
        C('1 IN 5 PIECES HITS EARTH', 'W46:one in five', 'E46+0.4', y=900, size=64),
        C('UP TO 10 YEARS OF DUST IN DAYS', 'W20:ten years', 'E20+0.4', y=960, size=56),
        C('×1,000 FIREBALLS · FOR ABOUT 10 MONTHS', 'W31:thousand', 'E31+0.4', y=960, size=56),
        C('4.25 BILLION YEARS AGO', 'W42:four and', 'E42+0.4', y=900, size=64),
        C('4.5 BILLION YEARS AGO', 'W49:four and', 'E49+0.4', y=900, size=64),
        C('1 IN 5 PIECES HITS EARTH', 'W46:one in five', 'E46+0.4', y=900, size=64) if False else None,
    ])

S['sound'] = dict(
    sr=48000, lead=0.4, voice_peak=0.5, title='E6+0.3', seed=31,
    tracks=dict(drag='assets/music/1-curious-b-frame-dragging.mp3', vac='assets/music/4-tense-a-false-vacuum-decay.mp3',
                eh='assets/music/6-space-event-horizon.mp3', som='assets/music/3-eerie-b-surface-of-the-moon.mp3',
                lan='assets/music/8-space-laniakea.mp3', rud='assets/music/7-space-rapid-unscheduled-disassembly.mp3',
                spag='assets/music/8-space-spaghettification.mp3', defy='assets/music/5-uplifting-b-defying-gravity.mp3'),
    music=dict(xfade=1.2, cues=[
        {'track': 'drag', 'from': 'L0-0.4', 'to': 'E6+0.2', 'gain': -4, 'anchor': [6.0, 'L0-0.4'], 'why': 'curious pulse under the real flash and the YR4 near miss'},
        {'track': 'vac', 'from': 'L7-0.6', 'to': 'W16:minutes+0.3', 'gain': -3, 'anchor': [20.0, 'L7-0.6'], 'why': 'tension builds through rocks 1 and 2; drops out on the flash'},
        {'track': 'eh', 'from': 'E16+1.4', 'to': 'S:r3-0.6', 'gain': -4, 'anchor': [30.0, 'E16+1.4'], 'why': 'after the breath: ejecta, meteors, satellites'},
        {'track': 'som', 'from': 'S:r3-0.6', 'to': 'E31+0.4', 'gain': -3, 'anchor': [10.0, 'S:r3-0.6'], 'why': 'eerie, old: the monks and the missing storm'},
        {'track': 'lan', 'from': 'L32-0.6', 'to': 'S:r5-0.6', 'gain': -3, 'anchor': [20.0, 'L32-0.6'], 'why': 'wonder: Tycho in your own sky, the dinosaurs'},
        {'track': 'rud', 'from': 'S:r5-0.6', 'to': 'E47+0.2', 'gain': -3, 'anchor': [60.0, 'S:r5-0.6'], 'why': 'slow heavy build across the far side'},
        {'track': 'spag', 'from': 'L48-0.8', 'to': 'E51+0.5', 'gain': -2, 'anchor': [40.0, 'L48-0.8'], 'why': 'the giant impact'},
        {'track': 'defy', 'from': 'L52-0.6', 'to': 'total', 'gain': -4, 'anchor': [30.0, 'L52-0.6'], 'why': 'warm resolve over the ending and the end screen'},
    ]),
    silences=[],
    voice_fx=dict(hp=80, mud=[250, -3, 1.0], presence=[3000, 5, 0.9], air=[8000, 2], comp=dict(thr_db=-18, ratio=3, window=0.012)),
    duck=dict(bed_db=-12, floor=0.25, knee=0.02, power=1.3, window=0.3, mid_dip_db=-6),
    breaths=dict(marks=['breath', 'title', 'end'], gain=1.6, ramp=0.4, after=0.15, before=0.25),
    end_fade=dict(seconds=4, power=1.5),
    ambience=dict(file='assets/sfx/outdoor-summer-ambience.mp3', offset=20.0, dur=60, beds=[
        {'from': 'L4-0.2', 'to': 'E4+0.4', 'gain': -30}, {'from': 'L19-0.2', 'to': 'E19+0.3', 'gain': -30},
        {'from': 'L37-0.2', 'to': 'E38+0.3', 'gain': -30}, {'from': 'L55-0.3', 'to': 'E55+2.0', 'gain': -28}]),
    samples={'boom': dict(file='assets/sfx/big-explosion-distant.mp3', offset=0.75, fade=[0.01, 0.6]), 'rumble': dict(file='assets/sfx/rolling-thunder.mp3', dur=6.0, fade=[0.3, 1.5])},
    sfx=[
        {'sfx': 'riser', 'args': [2.6], 'at': 'title-2.6', 'gain': -12}, {'sfx': 'impact', 'args': [2.6], 'at': 'title', 'gain': -8},
        {'marks': {'step': [{'sfx': 'riser', 'args': [1.8], 'rel': 'start', 'off': -2.0, 'gain': -16}, {'sfx': 'impact', 'args': [2.0], 'rel': 'start', 'off': -0.05, 'gain': -12}]}},
        {'sample': 'boom', 'at': ['W10:new star-0.1', 'W16:flash-0.15'], 'gain': -14},
        {'sample': 'rumble', 'at': ['W17:shakes-0.2', 'W39:opens-0.2', 'W49:collision-0.2'], 'gain': -14},
        {'sfx': 'whoosh', 'args': [1.4, 0.7], 'at': ['W2:far bigger-0.4', 'L40-0.3', 'W50:debris-0.4'], 'gain': -15},
        # v2: hits on the new visual beats (impact flashes, teaser cuts, the far-side hit, Theia)
        {'sample': 'boom', 'at': ['W9:heat+0.38', 'L15+0.65', 'L43-2.6', 'L49+2.95'], 'gain': -13},
        {'sfx': 'impact', 'args': [0.9], 'at': ['L5', 'L5+0.81', 'L5+1.63', 'L5+2.44', 'L5+3.25', 'L5+4.07'], 'gain': -21},
        {'sfx': 'whoosh', 'args': [0.9, 0.6], 'at': ['E22+0.1', 'E39+0.1'], 'gain': -18},
    ])

S['notes'] = dict(
    hook="A rock the size of a beach ball hit the Moon in 2013, and NASA filmed the flash. So what happens when bigger ones hit? "
         "We hit our Moon six times, each rock bigger than the last, and look at each one from your own roof. The last one is the reason the Moon exists at all.",
    chapters=[[0, 'A real explosion on the Moon'], ['L7', 'Rock 1: 30 cm (real, 2013)'], ['L14', 'Rock 2: 60 m, the size of 2024 YR4'],
              ['L23', 'Rock 3: 2 km, and the monks of 1178'], ['L33', "Rock 4: Tycho, the one you've already seen"],
              ['L40', 'Rock 5: the scar on the far side'], ['L47', 'Rock 6: the hit that made the Moon'], ['L52', 'Our Moon is still being hit']],
    sources=['NASA SVS 4242 and NASA Marshall Meteoroid Environment Office: the 17 March 2013 lunar impact flash (30-40 cm, 40 kg, 25 km/s, ~5 t TNT); LROC: the new 18 m crater',
             'NASA Planetary Defense, 5 March 2026: Webb observations rule out a 2024 YR4 lunar impact in 2032',
             'Wiegert et al. 2025, arXiv 2506.11217: lunar ejecta from a possible 2024 YR4 impact and satellites',
             'He et al. 2026, arXiv 2601.10666 (preprint): flash brightness and moonquake from a possible YR4 impact',
             'Withers 2001, Meteoritics & Planetary Science 36, 525: the 1178 Canterbury account and Giordano Bruno',
             'Jedicke et al. 2025, arXiv 2504.17985: Earth impact rate after a lunar impact',
             'Kreslavsky & Asphaug 2014 (LPSC 45): direct delivery of lunar ejecta to Earth',
             'Castro-Cisneros, Malhotra & Rosengren 2025, Icarus (arXiv 2504.15502): 22.6% of lunar ejecta reach Earth',
             'Wakita et al. 2026, Science Advances: the South Pole-Aitken impactor; Chang\'e-6 samples date the basin (2025)',
             'Kegerreis et al. 2022, ApJL 937, L40 (NASA Ames / Durham): the Moon may have formed within hours of the giant impact',
             'Collins, Melosh & Marcus 2005, Meteoritics & Planetary Science 40, 817: crater scaling (our Tycho impactor estimate, 4-7 km)',
             'Moser, Suggs et al. 2015, NASA/TM (NTRS 20150021386): positions of 300 lunar impact flashes, 2005-2014',
             'NASA LRO LOLA topography (CGI Moon Kit height map): Tycho and South Pole-Aitken profiles'],
    credits_title='Image and video credits (CC BY items are modified: zoomed, graded, cropped)',
    credits=['2013 lunar impact flash: NASA Marshall Space Flight Center; visualization: NASA\'s Scientific Visualization Studio',
             'Lunar Reconnaissance Orbiter images: NASA/GSFC/Arizona State University', 'Moon colour and height maps: NASA\'s Scientific Visualization Studio (CGI Moon Kit)',
             '2024 YR4: NASA, ESA, CSA, STScI, Andrew Rivkin (APL)', 'Lunar impact flash positions: NASA Marshall Meteoroid Environment Office',
             'Earth: NASA Earth Observatory (Blue Marble: Next Generation, Reto Stöckli)', 'Stars in our sky views: Yale Bright Star Catalogue (Hoffleit & Warren)',
             'Impacts, meteors, size comparisons, the 1178 scene, the dinosaur scene and the giant impact: our own illustrations',
             'Music: YouTube Audio Library (The Grey Room / Density & Time, John Patitucci)'],
    hashtags='#space #moon #asteroid')
S['devices']['callouts'] = [c for c in S['devices']['callouts'] if c]
S['audit'] = {
    '1': {'thirty centimetres': 'step'}, '5': {'six times': 'teaser'}, '7': {'thirty centimetres': 'step', 'forty kilograms': 'size_scene'},
    '8': {'twenty-five kilometres': 'callout:25 KM/S', 'twenty-five times': 'callout:25 KM/S'}, '9': {'five tonnes': 'callout:ABOUT 5 TONNES'},
    '10': {'one second': 'footage'}, '11': {'eighteen metres': 'lro_pair'},
    '12': {'three hundred': 'flash_map'}, '14': {'sixty metres': 'step', 'twenty-storey': 'size_scene'},
    '15': {'six and a half million': 'callout:6.5 MILLION'}, '17': {'a kilometre': 'impact_r2'},
    '18': {'hundred thousand': 'callout:UP TO 100,000', 'a tenth': 'callout:UP TO 10%'}, '20': {'ten years': 'callout:UP TO 10 YEARS'},
    '23': {'two kilometres': 'step'}, '24': {'1178': 'monks_scene'}, '26': {'twenty-two kilometres': 'gb_crater'},
    '27': {'ten million': 'callout:10,000,000', 'week-long': 'earth_storm'}, '29': {'ten million years': 'age_ruler'},
    '31': {'thousand times': 'callout:×1,000'}, '33': {'six kilometres': 'step'}, '34': {'hundred and eight million': 'dino_sky'},
    '35': {'eighty-five kilometres': 'callout:85 KM', 'five kilometres': 'callout:85 KM'}, '36': {'fifteen hundred': 'callout:RAYS'},
    '41': {'two hundred and sixty': 'step'}, '42': {'billion': 'callout:4.25 BILLION'}, '43': {'thousand kilometres': 'callout:2,500 KM', 'eight kilometres': 'callout:2,500 KM'},
    '44': {'2024': 'basin_lola', '6': 'basin_lola'}, '46': {'one in five': 'callout:1 IN 5'}, '49': {'billion': 'callout:4.5 BILLION'}}
S['version'] = 'v2 (16 Dec 2026): every visual speaks; same take lv3-narration-v1 (request NBHou0KALVhAWd32BFIR)'
json.dump(S, open('episodes/lv3/spec.json', 'w'), indent=1)
print('shots', len(shots))
