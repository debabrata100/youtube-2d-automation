"""Writes episodes/lv3/spec4.json (v3 build, script v4) (long video 3: what happens when an asteroid hits our Moon).
Run from the repo root: python3 episodes/lv3/make_spec.py
Lines come from stories/lv3-moon-impact.json (script v3, locked 16 Dec 2026) via lines.py; shots, devices, sound
and notes are laid out here. Real NASA files that are not on disk yet fall back to a labelled placeholder
(see plugins.real), so the film always builds."""
import json, sys, os, re
sys.path.insert(0, os.path.dirname(__file__)); import lines4 as LN
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'scripts'))

S = dict(title='Our Moon Is Leaving. Can an Asteroid Bring It Back?', canvas=dict(w=1920, h=1080, fps=30),
         timing='episodes/lv3/timing4.json', assets=['assets/nasa/lv3', 'assets/footage/lv3', 'assets/nasa', 'assets/nasa/moon-photos'],
         plugins='episodes/lv3/plugins.py', text=dict(adaptive=True))
S['lines'] = [dict(section=LN.SEC[i], text=t, pause=LN.PAUSE.get(i, 0.45), mark=LN.MARK.get(i)) for i, t in enumerate(LN.TEXT)]


def P(fn, to, frm=None, args=None, **kw):
    d = dict(type='plugin', fn=fn, to=to); d.update(kw)
    if frm is not None: d['from'] = frm
    if args: d['args'] = {k: ({'rel': v} if isinstance(v, str) and re.match(r'^(L\d|E\d|W\d|S:|SE:|title|total)', v) else v) for k, v in args.items()}
    return d


NASA = 'NASA'; LRO = 'NASA/GSFC/Arizona State University'; SVS = "NASA's Scientific Visualization Studio"; MSFC = 'NASA Marshall Space Flight Center (Meteoroid Environment Office)'
SKY = 'Stars: Yale Bright Star Catalogue'
exec(open(os.path.join(os.path.dirname(__file__), 'shots4.py')).read())   # defines `shots` (kept apart: it is long)
S['shots'] = shots

C = lambda text, frm, to, y=880, size=86, color=(255, 214, 150), name='bebas', x='50%': dict(text=text, **{'from': frm}, to=to, x=x, y=y, **{'in': [frm, f'{frm}+0.35'], 'out': [f'{to}-0.3', to]}, style=dict(name=name, size=size, weight=None if name == 'bebas' else 600, color=list(color)))
S['rocks'] = dict(on='L9-0.2', off='E63+0.8', steps=[9, 17, 28, 39, 47, 57], q3='L27', run6='L56',
                 togo=[('E27', 'L28-0.1', '4 TO GO · EACH ONE BIGGER'), ('E46', 'L47-0.3', '2 TO GO')])
S['devices'] = dict(
    overlays=[dict(fn='size_bar')],
    steps=[dict(at=a, n=n, title=t, sub=s, word='ROCK', dur=1.8, out=1.4) for a, n, t, s in [
        ('L9-0.05', 1, '30 CENTIMETRES', 'REAL · 17 MARCH 2013'), ('L17-0.05', 2, '60 METRES', 'WHAT IF · THE SIZE OF 2024 YR4'),
        ('L28-0.05', 3, '2 KILOMETRES', 'THE MONKS OF 1178'), ('L39-0.05', 4, 'ABOUT 6 KILOMETRES', 'REAL · TYCHO, 108 MILLION YEARS AGO'),
        ('L47-0.05', 5, 'ABOUT 260 KILOMETRES', 'REAL · THE FAR SIDE, 4.25 BILLION YEARS AGO'), ('L57-0.05', 6, 'A PLANET', 'THEIA · THE LEADING THEORY')]],
    sting={'from': 'title+0.6', 'to': 'L9-0.4', 'out': ['L9-0.9', 'L9-0.4'], 'wipe': 'title+1.8', 'text': 'GAHANARKA', 'y': 752, 'half': 380, 'rule': 150},
    callouts=[
        C('25 KM/S · ×25 A RIFLE BULLET', 'W10:twenty-five', 'E10+0.3', y=900, size=64),
        C('ABOUT 5 TONNES OF TNT', 'W11:five tonnes', 'E11+0.4', y=900, size=72),
        C('6.5 MILLION TONNES OF TNT', 'W18:six and', 'W18:more than-0.1', y=880, size=80),
        C('≈ 430 HIROSHIMA BOMBS', 'W18:more than', 'E18+0.5', y=880, size=80),
        C('ONE STUDY (PREPRINT, 2026)', 'W19:brighter', 'E19+0.6', y=960, size=34, name='oswald', color=(255, 255, 255)),
        C('UP TO 100,000 TONNES ESCAPE', 'W24:hundred', 'W24:tenth-0.1', y=900, size=64),
        C('UP TO 10% REACHES EARTH', 'W24:tenth', 'E24+0.4', y=900, size=64),
        C('UP TO 10 YEARS OF DUST IN DAYS', 'W26:ten years', 'E26+0.4', y=960, size=56),
        C('10,000,000 TONNES TOWARD EARTH', 'W32:ten million', 'E32+0.4', y=900, size=64),
        C('×1,000 FIREBALLS · FOR ABOUT 10 MONTHS', 'W36:thousand', 'E36+0.4', y=960, size=56),
        C('85 KM WIDE · 4.7 KM DEEP', 'W41:eighty-five', 'E41+0.4', y=900, size=64),
        C('RAYS UP TO 1,500 KM', 'W42:fifteen', 'E42+0.4', y=900, size=64),
        C('2,500 KM ACROSS · 8 KM DEEP', 'W49:two and', 'E49+0.4', y=900, size=64),
        C('4.25 BILLION YEARS AGO', 'W50:about four', 'E50+0.4', y=900, size=64),
        C('4.5 BILLION YEARS AGO', 'W58:four and', 'E58+0.4', y=900, size=64),
    ])

S['sound'] = dict(
    sr=48000, lead=0.4, voice_peak=0.5, title='E8+2.0', seed=31,
    tracks=dict(score='out/score-v34.wav', fifth='assets/music/12-lv2-fifth-quadrant.mp3', bts='assets/music/10-curio-between-the-spaces.mp3',
                oti='assets/music/10-curio-outside-the-universe.mp3', ds9='assets/music/11-danger-deep-space-sector-9.mp3',
                inb='assets/music/11-danger-in-battery.mp3', lj='assets/music/3-eerie-a-lake-jupiter.mp3',
                cn='assets/music/11-danger-cosmic-nightmares.mp3', ac='assets/music/11-danger-ancient-civilisations.mp3',
                ci='assets/music/12-lv2-commander-impulse.mp3', sto='assets/music/4-tense-b-standoff.mp3',
                m12='assets/music/10-curio-majestic-12.mp3', rit='assets/music/12-lv2-ripples-in-time.mp3',
                defy='assets/music/5-uplifting-b-defying-gravity.mp3'),
    # v3.1 score (16 Dec): a pulse for curiosity, low bass for danger, escalating (measured: pulse / bass share per track)
    # v3.3 (17 Dec): an original score composed to the narration (episodes/lv3/score_v33.py): curious, danger, anxious, relief
    music=dict(xfade=0.5, cues=[{'track': 'score', 'from': 'L0-0.4', 'to': 'total', 'gain': 0, 'anchor': [0.0, 'L0-0.4'], 'why': 'original score v3.4'}]),
    # the prediction pauses: the music falls away, a clock ticks over a heartbeat; a hush before the answer
    silences=[],                                  # v3.3: the hushes are composed into the score
    voice_fx=dict(hp=80, mud=[250, -3, 1.0], presence=[3000, 5, 0.9], air=[8000, 2], comp=dict(thr_db=-18, ratio=3, window=0.012)),
    duck=dict(bed_db=-10.2, floor=0.24, knee=0.02, power=1.3, window=0.3, mid_dip_db=-6),
    breaths=dict(marks=['breath', 'title', 'end'], gain=1.6, ramp=0.4, after=0.15, before=0.25),
    end_fade=dict(seconds=4, power=1.5),
    ambience=dict(file='assets/sfx/outdoor-summer-ambience.mp3', offset=20.0, dur=60, beds=[
        {'from': 'L2-0.2', 'to': 'E2+0.4', 'gain': -30}, {'from': 'L20-0.2', 'to': 'E20+0.3', 'gain': -30},
        {'from': 'L40-0.2', 'to': 'E40+0.4', 'gain': -28}, {'from': 'L44-0.2', 'to': 'E44+0.3', 'gain': -30},
        {'from': 'L67-0.3', 'to': 'E67+2.0', 'gain': -28}]),
    samples={'boom': dict(file='assets/sfx/big-explosion-distant.mp3', offset=0.75, fade=[0.01, 0.6]), 'rumble': dict(file='assets/sfx/rolling-thunder.mp3', dur=6.0, fade=[0.3, 1.5])},
    sfx=[
        {'sfx': 'riser', 'args': [2.6], 'at': 'title-2.6', 'gain': -12}, {'sfx': 'impact', 'args': [2.6], 'at': 'title', 'gain': -8},
        {'marks': {'step': [{'sfx': 'riser', 'args': [1.8], 'rel': 'start', 'off': -2.0, 'gain': -16}, {'sfx': 'impact', 'args': [2.0], 'rel': 'start', 'off': -0.05, 'gain': -12}]}},
        # the teaser: a hit on every cut, the big ones as booms
        {'sfx': 'impact', 'args': [0.9], 'at': ['W0:One barely-0.55', 'W0:One barely-0.05', 'W0:One shoves-0.05', 'W0:And one-0.05', 'W0:exists-0.2'], 'gain': -15},
        {'sample': 'boom', 'at': ['W0:our Moon', 'W0:And one-0.05+0.3'], 'gain': -12},
        {'sample': 'boom', 'at': ['W11:heat+0.4', 'L18+0.7', 'L48+1.4', 'L52+0.9', 'W40:really hit', 'W58:collision'], 'gain': -13},
        {'sample': 'boom', 'at': ['L24+0.4'], 'gain': -19},
        {'sfx': 'impact', 'args': [1.2], 'at': ['W22:Head-on', 'W22:From behind'], 'gain': -15},
        {'sfx': 'thump', 'at': ['W58:collision+0.38', 'W58:collision+0.8'], 'gain': -10},
        {'sample': 'rumble', 'at': ['W20:shakes-0.2', 'W58:collision-0.2'], 'gain': -14},
        {'sfx': 'whoosh', 'args': [1.4, 0.7], 'at': ['W58:molten-0.4'], 'gain': -16},
        {'sfx': 'whoosh', 'args': [0.8, 0.5], 'at': ['L0-0.1', 'L0+0.15', 'L0+0.45', 'L0+0.7', 'L0+1.0', 'L0+1.25'], 'gain': -19},   # v3.4: the six rocks fly in
        {'sfx': 'whoosh', 'args': [0.9, 0.6], 'at': ['E27+0.1', 'E46+0.1'], 'gain': -18},
        # v3.1: clocks for the predictions, a riser into the answer, small hits on the reveals
        {'sfx': 'tick', 'at': ['E8+0.2', 'E8+0.7', 'E8+1.2', 'E21+0.2', 'E21+0.7', 'E21+1.2', 'E21+1.7', 'E30+0.2', 'E30+0.7', 'E30+1.2', 'E30+1.7',
                                'E66+0.2', 'E66+0.7'], 'gain': -10},
        {'sfx': 'thump', 'at': ['E8+0.2', 'E8+1.2', 'E21+0.2', 'E21+1.2', 'E30+0.2', 'E30+1.2'], 'gain': -8},
        {'sfx': 'riser', 'args': [2.6], 'at': 'L52-2.6', 'gain': -11}, {'sfx': 'impact', 'args': [2.2], 'at': 'L52', 'gain': -10},
        {'sfx': 'impact', 'args': [1.2], 'at': ['W14:So, not', 'W53:Did you'], 'gain': -18},
        {'sfx': 'whoosh', 'args': [0.9, 0.6], 'at': ['W22:Head-on', 'W22:From behind', 'L63-0.2', 'L3-0.2'], 'gain': -17},
    ])

S['notes'] = dict(
    hook="Our Moon is drifting away from us, about 3.8 cm every year. Could an asteroid knock it back toward us, or push it away faster? "
         "We hit our Moon six times, each rock bigger than the last, and watch two things: where the Moon goes, and what you'd see from your roof.",
    chapters=[[0, 'Six rocks, and a Moon that is leaving'], ['L9', 'Rock 1: 30 cm (real, 2013)'], ['L17', 'Rock 2: 60 m, the size of 2024 YR4'],
              ['L28', 'Rock 3: 2 km, and the monks of 1178'], ['L39', "Rock 4: Tycho, the one you've already seen"],
              ['L47', 'Rock 5: the far side, and the answer'], ['L57', 'Rock 6: the hit that made the Moon'], ['L64', 'Would you pull it back?']],
    sources=['NASA: the Moon moves about 3.8 cm farther from Earth each year (lunar laser ranging)',
             'NASA SVS 4242 and NASA Marshall Meteoroid Environment Office: the 17 March 2013 lunar impact flash (30-40 cm, 40 kg, 25 km/s, ~5 t TNT); LROC: the new 18 m crater',
             'NASA Planetary Defense, 5 March 2026: Webb observations rule out a 2024 YR4 lunar impact in 2032',
             'Wiegert et al. 2025, arXiv 2506.11217: lunar ejecta from a possible 2024 YR4 impact and satellites',
             'He et al. 2026, arXiv 2601.10666 (preprint): flash brightness and moonquake from a possible YR4 impact',
             'Withers 2001, Meteoritics & Planetary Science 36, 525: the 1178 Canterbury account and Giordano Bruno',
             'Jedicke et al. 2025, arXiv 2504.17985: Earth impact rate after a lunar impact',
             'Castro-Cisneros, Malhotra & Rosengren 2025, Icarus (arXiv 2504.15502): lunar ejecta reaching Earth',
             'Wakita et al. 2026, Science Advances: the South Pole-Aitken impactor; Chang\'e-6 samples date the basin (2025)',
             'Kegerreis et al. 2022, ApJL 937, L40 (NASA Ames / Durham): the Moon may have formed within hours of the giant impact',
             'Briaud et al. 2023, Nature: the Moon has a solid inner core about 500 km across inside a fluid outer core (radius ~362 km), from lunar laser ranging',
             'Kola Superdeep Borehole: 12,262 m, the deepest hole on Earth (1989)',
             'Our orbit estimates: change in orbit size = 2 a Δv / v (a = 384,400 km, v = 1.022 km/s), impact momentum with ejecta boost 1-3; '
             'Ceres (~940 km) and Ganymed (~35 km, the largest near-Earth asteroid) for scale',
             'Collins, Melosh & Marcus 2005, Meteoritics & Planetary Science 40, 817: crater scaling (our Tycho impactor estimate, 4-7 km)',
             'Moser, Suggs et al. 2015, NASA/TM (NTRS 20150021386): positions of 300 lunar impact flashes, 2005-2014',
             'NASA LRO LOLA topography (CGI Moon Kit height map): Tycho and South Pole-Aitken profiles'],
    credits_title='Image and video credits (CC BY items are modified: zoomed, graded, cropped)',
    credits=['2013 lunar impact flash: NASA Marshall Space Flight Center; visualization: NASA\'s Scientific Visualization Studio',
             'Lunar Reconnaissance Orbiter images: NASA/GSFC/Arizona State University', 'Moon colour and height maps: NASA\'s Scientific Visualization Studio (CGI Moon Kit)',
             '2024 YR4: NASA, ESA, CSA, STScI, Andrew Rivkin (APL)', 'Lunar impact flash positions: NASA Marshall Meteoroid Environment Office',
             'Earth: NASA Earth Observatory (Blue Marble: Next Generation, Reto Stöckli)', 'Stars in our sky views: Yale Bright Star Catalogue (Hoffleit & Warren)',
             'Dinosaur scenes: AI illustrations (OpenAI gpt-image-2), animated by us; the Moon in them is NASA\'s',
             'Impacts, orbits, size comparisons, the 1178 scene, the cutaways and the giant impact: our own illustrations',
             'Building photo: Zain Ali / Pexels (photo 14894521)',
             'Music: original score made for this video'],
    hashtags='#space #moon #asteroid')
S['devices']['callouts'] = [c for c in S['devices']['callouts'] if c]
S['audit'] = {
    '1': {'tiny flash': 'real_flash_open'}, '2': {'beach ball': 'size_scene'}, '3': {'four centimetres': 'fab_orbit'}, '5': {'2024 YR4': 'webb', '2032': 'yr4_plot'},
    '7': {'six times': 'teaser'}, '8': {'one to six': 'guess_card'}, '9': {'thirty centimetres': 'step', 'forty kilograms': 'size_scene'},
    '10': {'twenty-five kilometres': 'callout:25 KM/S', 'twenty-five times': 'callout:25 KM/S'}, '11': {'five tonnes': 'callout:ABOUT 5 TONNES'},
    '12': {'one second': 'real_flash_open'}, '13': {'eighteen metres': 'lro_pair'}, '14': {'atom': 'zoom_nudge'}, '15': {'three hundred': 'flash_map'},
    '17': {'sixty metres': 'step', 'twenty-storey': 'yr4_vs_tower'}, '18': {'six and a half million': 'callout:6.5 MILLION', 'four hundred': 'callout:≈ 430 HIROSHIMA'},
    '20': {'a kilometre': 'impact_r2'}, '23': {'hair': 'zoom_nudge', 'every day': 'zoom_nudge'},
    '24': {'hundred thousand': 'callout:UP TO 100,000', 'a tenth': 'callout:UP TO 10%'}, '26': {'ten years': 'callout:UP TO 10 YEARS'},
    '28': {'two kilometres': 'step'}, '29': {'1178': 'monks_scene'}, '31': {'twenty-two kilometres': 'gb_crater'},
    '32': {'ten million': 'callout:10,000,000', 'week-long': 'earth_storm'}, '34': {'ten million years': 'age_ruler'},
    '36': {'thousand times': 'callout:×1,000'}, '37': {'few metres': 'zoom_nudge', 'lifetime': 'zoom_nudge'}, '39': {'six kilometres': 'step'},
    '40': {'hundred and eight million': 'dino_ai_herd2'}, '41': {'eighty-five kilometres': 'callout:85 KM', 'Grand Canyons': 'callout:85 KM'},
    '42': {'fifteen hundred': 'callout:RAYS'}, '45': {'football pitch': 'zoom_nudge', 'thousands of kilometres': 'zoom_nudge'},
    '47': {'two hundred and sixty': 'step'}, '49': {'thousand kilometres': 'callout:2,500 KM', 'eight kilometres': 'callout:2,500 KM'},
    '50': {'2025': 'basin_lola', 'billion': 'callout:4.25 BILLION'}, '52': {'thousands of kilometres': 'fab_answer'}, '53': {'fifty million': 'fab_answer'},
    '55': {'Ceres': 'ceres_scale', 'thirty-five': 'ceres_scale'}, '58': {'billion': 'callout:4.5 BILLION'},
    '61': {'fourteen hundred': 'depth_gauge', 'twelve': 'depth_gauge'}, '62': {'ten times': 'newborn_moon2'}}
S['version'] = 'v3 (16 Dec 2026): script v4 (orbit angle, teaser, Moon core); take lv3-narration-v4 (recovered from the saved paid response)'
json.dump(S, open('episodes/lv3/spec4.json', 'w'), indent=1)
print('shots', len(shots))
