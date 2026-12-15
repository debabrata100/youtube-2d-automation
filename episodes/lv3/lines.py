"""Long video 3 script v3 (56 lines, locked 16 Dec 2026): sections, pauses after each line, marks."""
import json
_story = json.load(open('stories/lv3-moon-impact.json'))
TEXT = [b['narration'] for b in _story['beats']]
SEC = ['cold'] * 7 + ['r1'] * 7 + ['r2'] * 9 + ['r3'] * 10 + ['r4'] * 7 + ['r5'] * 8 + ['r6'] * 4 + ['end'] * 4
assert len(SEC) == len(TEXT) == 56
PAUSE = {0: 0.5, 1: 0.6, 2: 0.4, 3: 0.6, 4: 0.6, 5: 0.4, 6: 3.4,           # title after 6
         7: 0.5, 9: 0.5, 10: 0.9, 11: 0.6, 12: 0.5, 13: 1.3,
         14: 0.5, 15: 0.6, 16: 2.4, 17: 0.6, 18: 0.5, 19: 0.6, 20: 0.7, 21: 0.6, 22: 1.3,
         23: 0.5, 24: 0.5, 25: 0.8, 26: 0.5, 27: 0.6, 28: 0.7, 29: 0.5, 30: 0.6, 31: 0.9, 32: 1.3,
         33: 0.5, 34: 0.6, 35: 0.5, 36: 0.6, 37: 0.6, 38: 0.9, 39: 1.3,
         40: 0.6, 41: 0.5, 42: 0.5, 43: 0.6, 44: 0.6, 45: 0.8, 46: 0.6, 47: 2.6,
         48: 0.6, 49: 0.6, 50: 0.6, 51: 1.6, 52: 0.6, 53: 0.7, 54: 1.0, 55: 14.0}
MARK = {6: 'title', 7: 'step', 14: 'step', 23: 'step', 33: 'step', 41: 'step', 48: 'step', 16: 'breath', 47: 'breath', 51: 'breath', 55: 'end'}
