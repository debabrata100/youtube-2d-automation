"""Unit tests for the long-video toolkit (no media needed): python3 -m unittest scripts/longform/test_longform.py -v"""
import os, sys, json, tempfile, textwrap, unittest
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from longform.timeline import Timeline
from longform import outputs, qa, api as A
from longform.sound import Synth

LINES = [{'section': 'a', 'text': 'Hello there, world.', 'pause': .2, 'mark': None},
         {'section': 'b', 'text': 'Ten million stars crowd into a ball just six light-years wide.', 'pause': .3, 'mark': 'step'}]
TIMING = {'total': 12.0, 'title': 2.5, 'sections': {'a': [0.4, 4.0], 'b': [4.0, 12.0]},
          'lines': [{'i': 0, 'start': 0.4, 'end': 2.0, 'cofs': [round(.08 * k, 3) for k in range(19)]},
                    {'i': 1, 'start': 4.0, 'end': 9.0}]}


class TimelineTest(unittest.TestCase):
    def setUp(self): self.tl = Timeline(TIMING, LINES)

    def test_anchors(self):
        at = self.tl.at
        self.assertEqual(at('L1'), 4.0); self.assertEqual(at('E1'), 9.0); self.assertEqual(at(3), 3.0)
        self.assertAlmostEqual(at('E0+0.6'), 2.6); self.assertAlmostEqual(at('title-1.2-0.3'), 1.0)
        self.assertAlmostEqual(at('S:b-0.5'), 3.5); self.assertEqual(at('SE:a'), 4.0); self.assertEqual(at('total'), 12.0)

    def test_word_times(self):
        self.assertAlmostEqual(self.tl.at('W0:world'), 0.4 + .08 * 13)              # exact, from the alignment
        k = LINES[1]['text'].find('six'); self.assertAlmostEqual(self.tl.at('W1:six'), 4.0 + 5.0 * k / len(LINES[1]['text']))
        self.assertAlmostEqual(self.tl.at('W1:six light-years+0.2'), self.tl.at('W1:six') + .2)


class CaptionsTest(unittest.TestCase):
    def test_every_cue_fits_two_lines(self):
        long = ('Within about sixty light-years, one supernova could badly damage our ozone layer. '
                'Stars pass close to each other, and a close pass can fling a planet right out of its orbit around its star.')
        for p in outputs.pieces(long): self.assertLessEqual(len(textwrap.wrap(p, 42)), 2, p)
        self.assertEqual(''.join(outputs.pieces(long)).replace(' ', ''), long.replace(' ', ''))

    def test_cues_cover_lines(self):
        cues = outputs.caption_cues({'lines': LINES}, TIMING)
        self.assertEqual(cues[0][0], 0.4); self.assertLess(cues[-1][0], cues[-1][1])


class CreditsTest(unittest.TestCase):
    def test_owners(self):
        self.assertEqual(qa.owners('Milky Way illustration: NASA/JPL-Caltech/R. Hurt'), ['NASA', 'JPL-Caltech', 'Hurt'])
        self.assertEqual(qa.owners("Animation: NASA's Goddard Space Flight Center"), ['NASA'])
        self.assertEqual(qa.owners('Stars: Yale Bright Star Catalogue · Milky Way glow: ESA/Gaia/DPAC (CC BY-SA 3.0 IGO)'), ['Yale', 'ESA', 'Gaia', 'DPAC'])
        self.assertEqual(qa.owners('Pexels'), ['Pexels'])

    def test_numbers_found(self):
        hits = [m.group(0) for m in qa.NUM.finditer(LINES[1]['text'])]
        self.assertIn('Ten million', hits); self.assertIn('six light-years', hits)
        self.assertEqual([m.group(0) for m in qa.NUM.finditer('Question one: answered, one step at a time.')], [])


class FilmTest(unittest.TestCase):
    """A tiny film: two stills and a plug-in shot, a counter, a callout; checks frames, crossfade and QA."""
    def setUp(self):
        self.d = tempfile.mkdtemp()
        for name, col in (('a.png', (40, 40, 40)), ('b.png', (200, 200, 200))):
            cv2.imwrite(os.path.join(self.d, name), np.full((360, 640, 3), col, np.uint8))
        open(os.path.join(self.d, 'plug.py'), 'w').write(
            'import numpy as np\nfrom longform.api import W, H\ndef red(t, d):\n    f = np.zeros((H, W, 3), np.uint8); f[..., 2] = 200; return f\n')
        json.dump(TIMING, open(os.path.join(self.d, 'timing.json'), 'w'))
        self.spec = os.path.join(self.d, 'spec.json')
        json.dump({'canvas': {'w': 320, 'h': 180, 'fps': 30}, 'timing': os.path.join(self.d, 'timing.json'), 'assets': [self.d],
                   'plugins': os.path.join(self.d, 'plug.py'), 'lines': LINES, 'grade': False,
                   'shots': [{'type': 'still', 'file': 'a.png', 'from': 0, 'to': 'L1', 'credit': 'Pexels'},
                             {'type': 'plugin', 'fn': 'red', 'to': 'E1'},
                             {'type': 'still', 'file': 'b.png', 'to': 'total', 'credit': 'Pexels', 'zoom': [1, 1]}],
                   'devices': {'progress': {'keys': [[0, 1000, 0], ['L1', 0, 1]], 'on': [0, 0.1], 'off': [11, 11.5],
                                            'counter': {'title': 'DIST', 'unit': 'LY', 'round': 100}},
                               'callouts': [{'from': 'L1', 'to': 'E1', 'text': 'TEN MILLION', 'x': '50%', 'y': 100}]},
                   'audit': {'1': {'ten million stars': 'callout:TEN MILLION', 'six light-years': 'red'}},
                   'notes': {'hook': 'x', 'chapters': [[0, 'One'], ['L1', 'Two']], 'credits': ['Stock footage: Pexels']}},
                  open(self.spec, 'w'))
        from longform.film import Film
        self.F = Film(self.spec)

    def test_frames_and_crossfade(self):
        F = self.F
        self.assertEqual(F.frame(1.0).shape, (180, 320, 3))
        self.assertGreater(F.frame(6.0)[60:120, 100:220, 2].mean(), 150)                 # the plug-in shot
        mid = F.frame(4.0 - .05)                                                            # crossfading into it
        self.assertGreater(mid[150:170, 10:40, 2].mean(), 45)
        self.assertEqual(F.dev.stage(F.tl.at('L1'))[0], 0.0)

    def test_qa(self):
        R = qa.Report(); qa.check_spec(self.F, R); qa.check_numbers(self.F, R); qa.check_credits(self.F, R)
        self.assertEqual(R.fails(), [], R.rows)
        S = json.load(open(self.spec)); S['audit'] = {}; json.dump(S, open(self.spec, 'w'))
        from longform.film import Film
        R = qa.Report(); qa.check_numbers(Film(self.spec), R); self.assertTrue(R.fails())


class TextTest(unittest.TestCase):
    def test_adaptive_backing_only_on_bright(self):
        A.configure(640, 360)
        for adaptive, bg, expect_darker in ((True, 230, True), (True, 10, False), (False, 230, False)):
            A.TEXT_ADAPTIVE = adaptive
            img = np.full((360, 640, 3), bg, np.uint8); A.put(img, 'HELLO', 320, 150, align='c', size=60)
            ring = img[136:152, 270:370]                                    # just above the letters (inside the backing)
            self.assertEqual(bool(ring.mean() < bg - 8), expect_darker, (adaptive, bg, ring.mean()))
        A.TEXT_ADAPTIVE = True


class SynthTest(unittest.TestCase):
    def test_repeatable(self):
        a, b = Synth(7), Synth(7)
        self.assertTrue(np.array_equal(a.whoosh(.3), b.whoosh(.3)))
        self.assertFalse(np.array_equal(a.whoosh(.3), Synth(8).whoosh(.3)))


class ShortTest(unittest.TestCase):
    """A Short cut from the tiny long video: pieces, timing, burned-in captions, and the Shorts QA."""
    def setUp(self):
        self.d = tempfile.mkdtemp()
        T = dict(TIMING); T['lines'] = [dict(TIMING['lines'][0]), dict(TIMING['lines'][1], cofs=[round(.075 * k, 3) for k in range(len(LINES[1]['text']))])]
        json.dump(T, open(os.path.join(self.d, 'timing.json'), 'w'))
        json.dump({'timing': os.path.join(self.d, 'timing.json'), 'lines': LINES, 'shots': []}, open(os.path.join(self.d, 'long.json'), 'w'))
        open(os.path.join(self.d, 'plug.py'), 'w').write(
            'import numpy as np\nfrom longform import api\nfrom longform.api import W, H\n'
            'def sky(t, d):\n    f = np.zeros((H, W, 3), np.uint8); f[..., 0] = int(40 + 60 * api.NOW) % 255; return f\n')
        self.spec = os.path.join(self.d, 'short.json')
        json.dump({'layout': 'short', 'canvas': {'w': 270, 'h': 480, 'fps': 30}, 'grade': False, 'plugins': os.path.join(self.d, 'plug.py'),
                   'source': {'spec': os.path.join(self.d, 'long.json'), 'segments': [[1, 'six', .3], [0, None, .2]]},
                   'shots': [{'type': 'plugin', 'fn': 'sky', 'from': 0, 'to': 'total', 'label': 'ILLUSTRATION'}],
                   'devices': {'captions': {'keys': ['six'], 'y': 330, 'size': 28}, 'pointer': {'text': 'MORE', 'seconds': 1.0, 'y': 420, 'arrow': [40, 440, 470]}},
                   'audit': {'0': {'six light-years': 'sky'}}, 'notes': {'credits': []}}, open(self.spec, 'w'))

    def test_cut_and_timing(self):
        from longform.timeline import cut_from
        tm, lines, plan = cut_from(json.load(open(os.path.join(self.d, 'timing.json'))), LINES, [[1, 'six', .3], [0, None, .2]])
        k = LINES[1]['text'].find('six'); a = 4.0 + .075 * k - .06
        self.assertAlmostEqual(plan[0]['a'], a); self.assertEqual(plan[0]['t0'], 0.0)
        self.assertAlmostEqual(plan[1]['t0'], (9.0 + .08 - a) + .3)
        tl = Timeline(tm, lines)
        self.assertAlmostEqual(tl.at('W0:six'), .06)                       # the cut starts 60 ms before the word
        self.assertAlmostEqual(tl.at('L1'), plan[1]['t0'] + .04)
        self.assertAlmostEqual(tm['total'], plan[1]['t0'] + (2.0 + .08 - (0.4 - .04)) + .2)

    def test_short_frames_and_qa(self):
        from longform.film import Film
        F = Film(self.spec)
        self.assertEqual(F.dev.cues[0][0], 0.0)                              # a caption from frame 0
        self.assertTrue(F.dev.cues[0][2].startswith('six'))
        fr = F.frame(0.0); self.assertEqual(fr.shape, (480, 270, 3))
        self.assertGreater(fr[300:370].max(), 200)                          # caption letters drawn
        R = qa.Report(); qa.F_PLUG[0] = F.plugins; qa.check_short(F, R)
        txt = '\n'.join(r[2] for r in R.rows)
        self.assertIn('caption is on screen from frame 0', txt); self.assertIn('no other text overlaps', txt)
        self.assertTrue(any(r[0] == 'OK' and 'first 0.5 s' in r[2] for r in R.rows), R.rows)   # the sky brightens: it moves


if __name__ == '__main__':
    unittest.main()


class DualClockTest(unittest.TestCase):
    def test_format_and_reset(self):
        from longform.devices import Devices
        Y = 365.25 * 86400
        self.assertEqual([Devices.fmt_dur(x) for x in (0.0089, 5.5, 162, 9.9 * 3600, 56 * Y, 10807 * Y)],
                         ['0.009 S', '5.5 S', '2.7 MIN', '9.9 H', '56 YEARS', '10,807 YEARS'])
        class TL:
            def at(self, x): return float(x)
        D = Devices({'dualclock': {'on': [0, .1], 'keys': [[0, 0, 0], [2, 10, 10], [3, 0, 0, 'reset'], [5, 8 * 3600, 56 * Y]]}}, TL())
        self.assertAlmostEqual(D.dual_values(2)[0], 10, 3)
        self.assertEqual(D.dual_values(3.0), (0.0, 0.0))            # new trip starts at zero, no slide back
        y, e = D.dual_values(5); self.assertAlmostEqual(e / Y, 56, 3); self.assertAlmostEqual(y, 8 * 3600, 0)
        y, e = D.dual_values(4); self.assertTrue(0 < e < 56 * Y and e > y)
