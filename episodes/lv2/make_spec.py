"""Writes episodes/lv2/spec.json (long video 2: time dilation). Run from the repo root: python3 episodes/lv2/make_spec.py
Lines come from lines.py + the approved script v3; shots, devices, sound and notes are laid out here."""
import json, sys, os, re
sys.path.insert(0, os.path.dirname(__file__)); import lines as LN

Y = 365.25 * 86400
S = json.load(open('episodes/lv2/spec.json'))
L = S['lines']
for i, ln in enumerate(L): ln.update(section=LN.SEC[i], pause=LN.PAUSE.get(i, 0.4), mark=LN.MARK.get(i))

def P(fn, to, frm=None, args=None, **kw):
    d = dict(type='plugin', fn=fn, to=to); d.update(kw)
    if frm is not None: d['from'] = frm
    if args: d['args'] = {k: ({'rel': v} if isinstance(v, str) and re.match(r'^(L\d|E\d|W\d|S:|SE:|title|total)', v) else v) for k, v in args.items()}
    return d

PHONE = any(os.path.exists(os.path.join(d, 'phone-maps.mp4')) for d in os.environ.get('LONGFORM_ASSETS', '').split(':') if d)   # Debabrata's own clip, when filmed
NASA = 'NASA'; SDO = 'NASA/SDO'; PEX = 'Pexels'
shots = [
    # cold open
    P('footstep', 'L1-0.1', frm=0, label='ILLUSTRATION'),
    dict(type='clip', file='desert-stars-timelapse_pexels-29408930.mp4', start=19.0, speed=0.6, zoom=1.0, to='L2-0.1', credit=PEX),
    P('rule_card', 'L3-0.1', args=dict(t2='W2:indestructible', t3='W2:Everything')),
    P('trip_tiles', 'L4-0.1', uses=['Space station photo: NASA', 'Sun: NASA/SDO']),
    P('predict', 'L5-0.1', args=dict(tq='L4', tm='W4:month', tw='W4:week', tdy='W4:day', ts='W4:sleep', tp='W4:Pick'), credit='Earth: NASA'),
    P('big_questions', 'title', args=dict(head='TWO MORE ON THE WAY', q1='CAN ANYTHING BEAT THAT?', t1='W5:can', q2='WHERE DOES TIME RUN SLOWEST?', t2='W5:where')),
    P('title_card', 'L6-0.2', hud=False),
    # 1 - it's already happening to you
    P('bh_plain', 'W6:or at-0.1', args=dict(name='bhA.mp4', start=2.0, quiet=True)),
    P('ride', 'W6:But-0.15', args=dict(b0=0.9, b1=0.9999, quiet=True)),
    P('head_feet', 'L7-0.1', args=dict(th='W6:head'), credit=PEX),
    P('atomic_clocks', 'L8-0.1', args=dict(tg='W7:Gravity', ts='W7:So does'), label='ILLUSTRATION'),
    *([P('phone', 'W8:GPS-0.1', credit='Filmed for Gahanarka')] if PHONE else []),
    P('gps', 'L9-0.1', args=dict(tn='W8:thirty-eight'), credit='Earth: NASA'),
    P('map_drift', 'L10-0.1', label='ILLUSTRATION · NOT A REAL CITY'),
    P('nts2', 'W10:twenty-0.3', label='REAL PHOTO · NTS-2, 1977', credit='U.S. Navy (NRL) photo, public domain'),
    P('drift_graph', 'L11-0.05', args=dict(tm='W10:drifted')),
    P('trip_tiles', 'L12-0.1', args=dict(every=0.0, hi=0)),
    # 2 - one year: the space station
    P('iss', 'L14-0.1', args=dict(tg='W13:weaker', ts='W13:racing'), label='REAL FOOTAGE · FROM THE SPACE STATION', credit="NASA's Goddard Space Flight Center"),
    dict(type='still', file='nasa-iss068e068975.jpg', zoom=[1.0, 1.15], centre=[[.5, .5], [.55, .5]], to='L15-0.1', label='REAL PHOTO', credit='NASA (ISS068-E-68975)'),
    dict(type='still', file='iss066e086970_lrg.jpg', zoom=[1.05, 1.2], centre=[[.5, .5], [.45, .52]], to='L16+1.8', label='REAL PHOTO', credit='NASA (ISS066-E-86970)'),
    P('sun_171', 'L17-0.1', xf=0.05, label='REAL IMAGE · THE SUN', credit=SDO),
    # 3 - one month: the Sun
    P('sun_scale', 'L18-0.1', args=dict(t109=3.5), label='TRUE SCALE', credit='Sun: NASA/SDO · Earth: NASA'),
    P('sun_surface', 'L19-0.1', label='REAL IMAGE · THE SUN', credit=SDO),
    dict(type='still', file='sdo-sun-aia304-4096.jpg', zoom=[1.0, 1.18], centre=[[.5, .5], [.5, .42]], to='L20-0.1', label='REAL IMAGE · THE SUN', credit=SDO),
    P('redshift', 'L21-0.1', args=dict(tm='W20:Moon', numbers=['MEASURED 639 ± 14 M/S', 'PREDICTED 633 M/S'], nsub='SUNLIGHT REFLECTED BY THE MOON · 2020'), credit='Sun: NASA/SDO · Moon: NASA'),
    P('crush', 'L22-0.1', args=dict(star='sun'), label='ILLUSTRATION'),
    # 4 - one week: Sirius B
    P('sirius_sky', 'L23-0.1'),
    dict(type='still', file='esa-hubble-heic0516a-sirius-ab.jpg', zoom=[1.0, 1.05], fit='contain', to='W23:A white', label='REAL PHOTO · HUBBLE', credit='NASA, ESA, H. Bond (STScI), M. Barstow (U. Leicester)'),
    P('sirius_b', 'L24-0.1', label='TRUE SCALE', credit='Earth: NASA'),
    P('teaspoon', 'L25-0.1'),
    P('wd_glow', 'L26-0.1'),
    P('redshift', 'L27-0.1', args=dict(star='wd'), label='ILLUSTRATION'),
    P('crush', 'L28-0.1', args=dict(star='wd'), label='ILLUSTRATION'),
    # 5 - one day: a neutron star
    dict(type='clip', file='nasa-pulsar-simulation-GSFC_20181010_m13058.mp4', start=4.0, speed=0.8, to='L29-0.1', label='SIMULATION · A NEUTRON STAR', credit="NASA's Goddard Space Flight Center"),
    P('ns_city', 'L30-0.1'),
    P('ns_compare', 'L31-0.1', args=dict(tb='W30:bends', ton='W30:more than')),
    P('ns_full', 'L32-0.1', label='OUR RENDER · REAL LIGHT BENDING'),
    dict(type='still', file='nasa-iss069e020459.jpg', zoom=[1.0, 1.18], centre=[[.5, .5], [.5, .45]], to='W32:watching', label='REAL PHOTO · NICER ON THE SPACE STATION', credit='NASA (ISS069-E-20459)'),
    P('ns_full', 'L33-0.1', args=dict(t0=8.0), label='OUR RENDER · HOT SPOTS AT THE MAGNETIC POLES'),
    P('trip_tiles', 'L34-0.1', args=dict(every=0.0, hi=3)),                     # trip 4 done: the progress, not 3 s of black
    # 6 - one night's sleep: a black hole
    P('capsule', 'L35-0.1', args=dict(name='bhA.mp4', start=0.0), label='ILLUSTRATION'),
    P('bh_orbit', 'L37-0.1', args=dict(name='bhA.mp4', start=6.0, to='W36:your orbit')),
    P('bh_plain', 'L39-0.1', args=dict(name='bhB.mp4', start=0.0)),
    P('capsule', 'L40-0.05', args=dict(name='bhB.mp4', start=21.0, dim_from='W39:asleep', dim_to='W39:asleep+1.6', wake='W39:wake'), label='ILLUSTRATION'),
    P('fifty_six', 'L41-0.1', xf=0.05),
    P('capsule', 'W41:friends-0.2', args=dict(name='bhA.mp4', start=12.0, push=0.15), label='ILLUSTRATION'),
    P('rooftop', 'W41:eighties+0.3', args=dict(start=2.0), credit=PEX, label='STOCK FOOTAGE'),
    dict(type='clip', file='elderly-couple-walking_pexels-5642849.mp4', start=0.5, to='W41:phone-0.1', credit=PEX, label='STOCK FOOTAGE'),
    P('capsule', 'L42-0.1', args=dict(name='bhA.mp4', start=17.0, push=0.25), label='ILLUSTRATION'),
    P('answer_card', 'L43-0.1', args=dict(t1='W42:One')),
    P('eht', 'L44-0.1', label='REAL IMAGE · EVENT HORIZON TELESCOPE, 2022', credit='EHT Collaboration; ESO (CC BY 4.0)'),
    P('big_questions', 'W44:There-0.1', args=dict(head='QUESTION 2 · STILL OPEN', q1='CAN ANYTHING BEAT THAT?', t1='W44:can')),
    P('trip_tiles', 'L45-0.1', args=dict(every=0.0, hi=5)),
    # 7 - one step: the Oh-My-God particle
    P('black', 'L46-0.1'),
    P('particle_hit', 'L47-0.1', args=dict(thit='W46:caught', tball='W46:cricket')),
    P('ball_to_point', 'L48-0.1', label='ILLUSTRATION'),
    P('void_sky', 'L49-0.1'),
    P('nines', 'L50-0.1'),
    P('ride', 'L51-0.1', args=dict(b0=0.0, b1=0.99)),
    P('ride', 'L52-0.05', args=dict(b0=0.99, b1=0.9999999, fov=90, blaze='W51:blazing-0.6')),
    P('black', 'L53-0.1'),
    P('history', 'L54-0.1', label='ILLUSTRATION'),
    P('summary', 'L55-0.1'),
    # 8 - coming home
    P('rooftop', 'L56-0.1', args=dict(start=8.0), credit=PEX, label='STOCK FOOTAGE'),
    P('earth_core', 'L57-0.1', args=dict(tc="W56:Earth's")),
    P('earth_core', 'L58-0.1', args=dict(tc=0.0, younger='W57:two and', opened=True)),
    P('three_clocks', 'L59-0.1'),
    P('two_clocks', 'E60+0.8', args=dict(q='W60:would', bh='bhA.mp4')),
    P('end_screen', 'total', hud=False),
]
S['shots'] = shots

C = lambda text, frm, to, y=880, size=86, color=(255, 214, 150), name='bebas', x='50%': dict(text=text, **{'from': frm}, to=to, x=x, y=y, **{'in': [frm, f'{frm}+0.35'], 'out': [f'{to}-0.3', to]}, style=dict(name=name, size=size, weight=None if name == 'bebas' else 600, color=list(color)))
S['devices'] = dict(
    dualclock=dict(
        windows=[[0.7, 1.1, 'L1-0.6', 'L1-0.2'], ['L3+6.0', 'L3+6.5', 'L5-0.4', 'L5'], ['L12+0.6', 'L12+1.1', 'E16+0.2', 'E16+0.6'],
                 ['L18', 'L18+0.5', 'E21', 'E21+0.4'], ['L23', 'L23+0.5', 'E27', 'E27+0.4'], ['L30', 'L30+0.5', 'E33+1.0', 'E33+1.4'],
                 ['L39-0.5', 'L39', 'E40+1.5', 'E40+2.0'], ['L49', 'L49+0.5', 'E53+0.5', 'E53+0.9']],
        keys=[[0.9, 0, 0, 'reset'], ['W0:years', 1, 1e4 * Y], ['L3+6.0', 0, 0, 'reset'],   # 10,000 Y lands on 'years' and holds while the line ends
              ['L12+0.6', 0, 0, 'reset'], ['L14+1.0', Y, Y + 0.01],
              ['L17', 0, 0, 'reset'], ['E19-0.2', 2629800, 2629805.5],
              ['L22', 0, 0, 'reset'], ['E25-0.2', 604800, 604962],
              ['L28', 0, 0, 'reset'], ['E31-0.2', 86400, 121863],
              ['L34', 0, 0, 'reset'], ['L39', 0, 0], ['L40-0.05', 28800, 28800 + 56 * Y],
              ['L45', 0, 0, 'reset'], ['W52:second', 0, 0], ['W52:second+0.3', 1, 1], ['E53-0.8', 1, 1e4 * Y]],
        labels=['YOU', 'EARTH'], y=96, r=48, gap=440, tiles=[]),
    steps=[dict(at=a, n=n, title=t, sub=s, word='TRIP') for a, n, t, s in [
        ('L12-0.05', 1, 'ONE YEAR', 'THE SPACE STATION · 400 KM UP'), ('L17-0.05', 2, 'ONE MONTH', "THE SUN · 333,000 × EARTH'S MASS"),
        ('L22-0.05', 3, 'ONE WEEK', 'SIRIUS B · A WHITE DWARF'), ('L28-0.05', 4, 'ONE DAY', 'A NEUTRON STAR'),
        ('L34-0.05', 5, "ONE NIGHT'S SLEEP", 'A BLACK HOLE'), ('L45-0.05', 6, 'ONE STEP', 'THE FASTEST PARTICLE EVER SEEN')]],
    checklist=dict(questions=['HOW SHORT A TRIP?', 'CAN ANYTHING BEAT IT?', 'WHERE IS TIME SLOWEST?'],
                   windows=[['L42-0.2', 'E42+1.0', 0], ['L55', 'E55+0.6', 2]],
                   ans_x=560, ans_align='l', answers=[dict(q=0, text='1 NIGHT', **{'from': 'W42:One'}, tick=['W42:One', 'W42:One+0.3']),
                            dict(q=1, text='YES', **{'from': 'E54'}, tick=['E54', 'E54+0.3']),
                            dict(q=2, text='CORE', **{'from': 'W57:centre'}, tick=['W57:centre', 'W57:centre+0.3'])]),
    sting={'from': 'title+0.6', 'to': 'L6-0.2', 'out': ['L6-0.7', 'L6-0.2'], 'wipe': 'title+1.8', 'text': 'GAHANARKA', 'y': 752, 'half': 380, 'rule': 150},
    callouts=[
        C('SLOW BY 2 PARTS IN A MILLION', 'W19:two parts', 'W19:After', y=900, size=64),
        C('SIRIUS B: THE TINY DOT, LOWER LEFT', 'W23:hidden', 'W23:A white', y=900, size=56),
        C('MEASURED BY HUBBLE · 80.65 KM/S', 'L26+1.0', 'E26+0.4', y=880, size=70),
        C("YOUR CLOCK ≈ 70% OF EARTH'S", 'W31:seventy', 'E31+0.4', y=900, size=66),
        C('1 HOUR = 7 YEARS', 'W37:one hour', 'E37+0.4', y=760, size=130, color=(255, 255, 255)),
        C("KIP THORNE'S CALCULATION", 'W37:one hour+0.4', 'E37+0.4', y=900, size=34, name='oswald', color=(255, 214, 150)),
        C('THE LIMIT PHYSICS ALLOWS', 'L38', 'E38+0.4', y=780, size=90),
        C('NO SUCH BLACK HOLE FOUND YET', 'L38+0.4', 'E38+0.4', y=900, size=34, name='oswald', color=(255, 255, 255)),
        C('YOU +1 SECOND', 'W52:second', 'E52+0.25', y=480, size=140, color=(150, 214, 255)),
    ])

S['sound'] = dict(
    sr=48000, lead=0.4, voice_peak=0.5, title='E5+0.3', seed=11,
    tracks=dict(lark='assets/music/12-lv2-lark-in-the-dark.mp3', fifth='assets/music/12-lv2-fifth-quadrant.mp3',
                rud='assets/music/7-space-rapid-unscheduled-disassembly.mp3', batt='assets/music/11-danger-in-battery.mp3',
                haunt='assets/music/12-lv2-haunted-forest.mp3', stb='assets/music/12-lv2-spacetime-blues.mp3',
                cmd='assets/music/12-lv2-commander-impulse.mp3', rip='assets/music/12-lv2-ripples-in-time.mp3'),
    music=dict(xfade=1.2, cues=[
        {'track': 'lark', 'from': 'L0-0.4', 'to': 'L1-2.0', 'gain': -12, 'anchor': [0.45, 'L0-0.4'], 'why': 'a quiet bed from the first frame: never total silence in the hook'},
        {'track': 'lark', 'from': 'L1-0.8', 'to': 'S:ch1-0.6', 'gain': -2, 'anchor': [0.45, 'L0-0.4'], 'why': 'the same bed rises (same alignment, so the crossfade is seamless): curious D-minor pulse under the setup and the question'},
        {'track': 'fifth', 'from': 'S:ch1-0.6', 'to': 'L16+1.6', 'gain': -3, 'anchor': [8.0, 'S:ch1'], 'why': 'same key, more drive: GPS, then the station'},
        {'track': 'rud', 'from': 'L16+1.6', 'to': 'S:ch5-0.6', 'gain': 1, 'anchor': [100.0, 'L16+1.7'], 'why': 'slow, heavy build across the Sun and Sirius B'},
        {'track': 'batt', 'from': 'S:ch5-0.6', 'to': 'E33+0.1', 'gain': -1, 'anchor': [20.0, 'S:ch5'], 'why': 'darker drive for the neutron star; drops out on "Now it stops being a number"'},
        {'track': 'haunt', 'from': 'L35-1.0', 'to': 'E39+0.2', 'gain': -2, 'anchor': [12.0, 'L35-1.0'], 'why': 'deep drone under the black hole and the Thorne card'},
        {'track': 'stb', 'from': 'L41-0.4', 'to': 'E44+0.4', 'gain': -3, 'anchor': [28.0, 'L41'], 'why': 'sad, soft: the friends in their eighties, the answer, the real image'},
        {'track': 'cmd', 'from': 'L46-0.6', 'to': 'E51+0.15', 'gain': 0, 'anchor': [118.0, 'L51'], 'why': 'mystery dip under the particle, peak on "At its full speed"'},
        {'track': 'rip', 'from': 'L53-0.3', 'to': 'total', 'gain': 0, 'anchor': [150.0, 'L58'], 'why': 'warm resolve; lift on "everything keeps its own time"'},
    ]),
    silences=[],
    voice_fx=dict(hp=80, mud=[250, -3, 1.0], presence=[3000, 5, 0.9], air=[8000, 2], comp=dict(thr_db=-18, ratio=3, window=0.012)),   # carry on phone/laptop speakers
    duck=dict(bed_db=-12, floor=0.25, knee=0.02, power=1.3, window=0.3, mid_dip_db=-6),
    breaths=dict(marks=['breath', 'end'], gain=1.6, ramp=0.4, after=0.15, before=0.25),
    end_fade=dict(seconds=4, power=1.5),
    ambience=dict(file='assets/sfx/outdoor-suburb-ambience.mp3', offset=39.0, dur=53, beds=[{'from': 'L6-0.3', 'to': 'L7', 'gain': -30}, {'from': 'L55-0.3', 'to': 'L56+0.5', 'gain': -28}]),
    samples={},
    sfx=[
        {'sfx': 'riser', 'args': [2.6], 'at': 'title-2.6', 'gain': -12}, {'sfx': 'impact', 'args': [2.6], 'at': 'title', 'gain': -8},
        {'marks': {'step': [{'sfx': 'riser', 'args': [2.0], 'rel': 'start', 'off': -2.2, 'gain': -15}, {'sfx': 'impact', 'args': [2.2], 'rel': 'start', 'off': -0.05, 'gain': -11}]}},
        {'sfx': 'whoosh', 'args': [1.6, 0.8], 'at': ['L21+3.0', 'L27+3.0'], 'gain': -12},
        {'sfx': 'whoosh', 'args': [1.0, 0.6], 'at': ['L4-0.4', 'W30:Gravity-0.5', 'L50-0.3'], 'gain': -16},
        {'sfx': 'riser', 'args': [5.0], 'at': 'L51-5.0', 'gain': -11},
        {'pulse': {'sfx': 'thump', 'from': 'W37:Physicist', 'to': 'E38', 'every': 1.0, 'gain': -15, 'ramp': [5, 3], 'second': {'sfx': 'thump', 'args': [50], 'delay': 0.28, 'gain': -19}, 'why': 'heartbeat under the Thorne card'}},
        {'plugin': 'clock_sfx'},
    ])

S['notes'] = dict(
    hook="Take one step and ten thousand years pass on Earth. No trick, no wormhole: just Einstein, and a particle that really hit us in 1991. "
         "We leave Earth six times, each trip shorter than the last, and count how much of Earth's time is gone when we come back. Guess in the comments: how short can a trip be before everyone you know is gone?",
    chapters=[[0, 'One step, ten thousand years'], ['L6', "It's already happening to you (GPS)"], ['L12', 'Trip 1: a year on the space station'],
              ['L17', 'Trip 2: a month at the Sun'], ['L22', 'Trip 3: a week at Sirius B'], ['L28', 'Trip 4: a day on a neutron star'],
              ['L34', "Trip 5: one night's sleep by a black hole"], ['L45', 'Trip 6: one step on the fastest particle'], ['L55', 'Where on Earth time runs slowest']],
    sources=['Chou et al. 2010, "Optical clocks and relativity", Science 329, 1630 (NIST, 33 cm)',
             'Ashby 2003, "Relativity in the Global Positioning System", Living Reviews in Relativity 6, 1; NTS-2 (1977): arXiv gr-qc/0507121',
             'González Hernández et al. 2020, solar gravitational redshift from HARPS sunlight reflected by the Moon, A&A 643, A146',
             'Joyce et al. 2018, gravitational redshift of Sirius B (Hubble STIS), MNRAS 481, 2361',
             'Fonseca et al. 2021 and Riley et al. 2021 (NICER), PSR J0740+6620: 2.08 solar masses, ~12.4 km radius',
             'Thorne 2014, "The Science of Interstellar" (1 hour = 7 years near a near-maximally spinning black hole)',
             'Bird et al. 1995, the Fly\'s Eye "Oh-My-God" particle (3.2 × 10^20 eV); Telescope Array Collaboration 2023, Science 382, 903 (Amaterasu)',
             'Uggerhøj, Mikkelsen & Faye 2016, "The young centre of the Earth", Eur. J. Phys. 37, 035602',
             'EHT Collaboration 2022, first image of Sagittarius A*, ApJL 930'],
    credits_title='Image and video credits (CC BY items are modified: zoomed, graded, cropped)',
    credits=['Space station footage and the pulsar simulation: NASA\'s Goddard Space Flight Center', 'Space station photos (ISS068-E-68975, ISS066-E-86970, ISS069-E-20459): NASA',
             'Sun: NASA/SDO (AIA and HMI)', 'Sirius A and B: NASA, ESA, H. Bond (STScI) and M. Barstow (University of Leicester)',
             'Sagittarius A*: EHT Collaboration; ESO (CC BY 4.0)', 'Phone shot: Filmed for Gahanarka', 'NTS-2 satellite photo: U.S. Navy (NRL), public domain', 'Earth and Moon: NASA', 'Stock footage: Pexels',
             'Stars in our sky views: Yale Bright Star Catalogue (Hoffleit & Warren); Milky Way glow: ESA/Gaia/DPAC (CC BY-SA 3.0 IGO)',
             'Black hole, neutron star and relativistic star field: our own renders (ray-traced light paths in real gravity)',
             'Music: YouTube Audio Library (Lebo Lebowitz & Tone Seeker, The Grey Room / Density & Time, TrackTribe, Loopop, DivKid, Asher Fulero)'],
    hashtags='#space #relativity #blackhole')

S['audit'] = {
    '0': {'ten thousand years': 'dualclock'}, '3': {'six times': 'trip_tiles'}, '7': {'2010': 'atomic_clocks', 'a third of a metre': 'atomic_clocks'},
    '8': {'twenty thousand kilometres': 'gps', 'thirty-eight millionths': 'gps'}, '9': {'eleven kilometres': 'map_drift'},
    '10': {'1977': 'drift_graph', 'twenty days': 'drift_graph'}, '12': {'four hundred kilometres': 'step'},
    '13': {'eight kilometres a second': 'iss'}, '14': {'a hundredth of a second': 'dualclock'},
    '17': {'three hundred and thirty thousand': 'sun_scale'}, '19': {'two parts in a million': 'callout:SLOW BY', 'five and a half seconds': 'dualclock'},
    '20': {'2020': 'redshift'}, '21': {'five seconds': 'dualclock'}, '24': {'twelve tonnes': 'teaspoon'}, '25': {'three minutes': 'dualclock'},
    '27': {'three minutes': 'dualclock'}, '28': {'one day': 'step'},
    '29': {'twenty-five kilometres': 'ns_city'}, '31': {'ten hours': 'dualclock', 'seventy percent': 'callout:YOUR CLOCK'},
    '33': {'ten hours': 'dualclock'}, '34': {'eight hours': 'step'},
    '37': {'one hour': 'callout:1 HOUR', 'seven years': 'callout:1 HOUR'}, '39': {'Eight hours': 'dualclock'}, '40': {'fifty-six years': 'fifty_six'},
    '41': {'twenty-five': {'none': 'spoken example'}, 'eighties': {'none': 'stock footage of an elderly couple'}},
    '43': {'2022': 'eht'}, '45': {'one second': 'step'}, '46': {'1991': 'particle_hit', 'ninety kilometres an hour': 'particle_hit'},
    '48': {'2021': 'void_sky'}, '49': {'five parts in a million billion billion': 'nines'}, '52': {'One second': 'callout:YOU +1'},
    '53': {'ten thousand years': 'history'}, '54': {'a hundredth of a second': 'summary', 'ten thousand years': 'summary'},
    '56': {'four and a half billion years': {'none': 'spoken'}}, '57': {'two and a half years': 'earth_core'},
    '60': {'fifty-six years': {'none': 'spoken in the final question'}}}
S['version'] = 'v3 (14 Dec 2026): narration re-voiced with Gahanarka R1 on Eleven v4 (take lv2-eleven-v4-1); own phone footage; the more-than-half star shot made clearer; v2 review fixes and the clearer voice mix'
json.dump(S, open('episodes/lv2/spec.json', 'w'), indent=1)
print('shots', len(shots))
