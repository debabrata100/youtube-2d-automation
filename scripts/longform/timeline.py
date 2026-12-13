"""The film's clock: narration line timings plus a tiny anchor language, so a spec can say *when* without code.

Anchors (strings, optionally followed by offsets such as "+0.6" or "-1.2-0.3"):
  L9            start of line 9                 E11         end of line 11
  W11:hangs     the moment the word "hangs" (first match from the left) is spoken in line 11
  S:s1 / SE:s1  start / end of section "s1"     title, total   the title hit and the film's length
  12.5          an absolute time in seconds
Numbers in JSON are taken as absolute seconds too.
"""
import re

_OFF = re.compile(r'^(.*?)((?:\s*[+-]\s*\d+(?:\.\d+)?)*)\s*$')


class Timeline:
    def __init__(self, timing, lines):
        """timing: the JSON written by the sound build ({total, title, lines:[{i, start, end, cofs?}], sections});
        lines: the script, [{text, ...}] or [(section, text, pause, mark)] in the same order."""
        self.T = timing
        self.total = float(timing['total'])
        self.title = float(timing.get('title', 0.0))
        self.L = {x['i']: x for x in timing['lines']}
        self.text = [l['text'] if isinstance(l, dict) else l[1] for l in lines]
        self.sections = {k: tuple(v) for k, v in timing.get('sections', {}).items()}

    def ls(self, i): return self.L[i]['start']
    def le(self, i): return self.L[i]['end']

    def word(self, i, word):
        """Time the first occurrence of `word` in line i is spoken: exact from the narration's character alignment
        when present, otherwise interpolated through the line by character position."""
        txt = self.text[i]; k = max(0, txt.find(word)); L = self.L[i]
        if 'cofs' in L: return L['start'] + L['cofs'][min(k, len(L['cofs']) - 1)]
        return L['start'] + (L['end'] - L['start']) * k / len(txt)

    def at(self, a):
        """Resolve an anchor (see module docstring) to seconds."""
        if a is None: return None
        if isinstance(a, (int, float)): return float(a)
        m = _OFF.match(str(a)); base, offs = m.group(1).strip(), m.group(2)
        off = sum(float(x.replace(' ', '')) for x in re.findall(r'[+-]\s*\d+(?:\.\d+)?', offs))
        if base == '': return off
        if base == 'title': t = self.title
        elif base == 'total': t = self.total
        elif base.startswith('W'):
            i, w = base[1:].split(':', 1); t = self.word(int(i), w)
        elif base.startswith('SE:'): t = self.sections[base[3:]][1]
        elif base.startswith('S:'): t = self.sections[base[2:]][0]
        elif base[0] == 'L': t = self.ls(int(base[1:]))
        elif base[0] == 'E': t = self.le(int(base[1:]))
        else: t = float(base)
        return t + off
