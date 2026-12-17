"""Long video 3 script v4 (68 lines, narration take lv3-narration-v4, 16 Dec 2026): sections, pauses after each line, marks.

Line numbers (0-based) used across shots4.py and make_spec4.py:
  cold 0-8 (0 teaser, 1 real flash, 3 leaving, 8 the guess + title) | r1 9-16 | r2 17-27 (21 closer/farther pick)
  r3 28-38 (30 monks prediction) | r4 39-46 | r5 47-56 (52 the answer) | r6 57-63 (60-61 core) | end 64-67
"""
import json
_story = json.load(open('stories/lv3-moon-impact-v4.json'))
TEXT = [b['narration'] for b in _story['beats']]
SEC = ['cold'] * 9 + ['r1'] * 8 + ['r2'] * 11 + ['r3'] * 11 + ['r4'] * 8 + ['r5'] * 10 + ['r6'] * 7 + ['end'] * 4
assert len(SEC) == len(TEXT) == 68, (len(SEC), len(TEXT))
PAUSE = {0: 0.9,                                   # teaser -> cut to black -> the real flash
         1: 0.5, 2: 0.6, 3: 0.7, 4: 0.6, 5: 0.5, 6: 0.6, 7: 0.6, 8: 5.4,   # 8: the guess (2 s to answer), then the title
         9: 0.5, 11: 0.6, 12: 0.9, 13: 0.6, 14: 0.8, 15: 0.6, 16: 2.2,
         17: 0.5, 18: 0.6, 19: 0.6, 20: 0.7, 21: 2.0, 22: 0.7, 23: 0.8, 24: 0.6, 25: 0.6, 26: 0.6, 27: 1.4,
         28: 0.5, 29: 0.6, 30: 2.0, 31: 0.6, 32: 0.6, 33: 0.7, 34: 0.7, 35: 0.8, 36: 0.7, 37: 0.8, 38: 1.4,
         39: 0.5, 40: 0.7, 41: 0.6, 42: 0.6, 43: 0.7, 44: 0.8, 45: 0.8, 46: 2.2,
         47: 0.5, 48: 0.6, 49: 0.6, 50: 0.7, 51: 1.0, 52: 0.7, 53: 1.8, 54: 0.8, 55: 1.0, 56: 1.6,
         57: 0.5, 58: 0.6, 59: 0.7, 60: 0.6, 61: 0.8, 62: 0.8, 63: 1.6,
         64: 0.6, 65: 0.9, 66: 1.2, 67: 14.0}
MARK = {8: 'title', 9: 'step', 17: 'step', 28: 'step', 39: 'step', 47: 'step', 57: 'step',
        16: 'breath', 21: 'breath', 30: 'breath', 46: 'breath', 53: 'breath', 56: 'breath', 63: 'breath', 67: 'end'}
