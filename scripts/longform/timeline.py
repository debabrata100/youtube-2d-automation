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

    # A Short's lines are pieces of a long video's take: {t0, a, src_start, src_end} map source time to Short time
    # (t0 + source time - a), the piece starting at source time a (the line start, or a word inside it).
    def ls(self, i):
        L = self.L[i]
        return L['t0'] + (max(L['a'], L['src_start']) - L['a']) if 't0' in L else L['start']

    def le(self, i):
        L = self.L[i]
        return L['t0'] + (L['src_end'] - L['a']) if 't0' in L else L['end']

    def word(self, i, word):
        """Time the first occurrence of `word` in line i is spoken: exact from the narration's character alignment
        when present, otherwise interpolated through the line by character position."""
        txt = self.text[i]; k = max(0, txt.find(word)); L = self.L[i]
        if 't0' in L: return L['t0'] + (L['src_start'] + L['cofs'][min(k, len(L['cofs']) - 1)] - L['a'])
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


def cut_from(src_timing, src_lines, segments, pre=.06, lead=.04, post=.08):
    """A Short's narration as pieces of a long video's take. segments: [[line, from_word or null, pause after], ...].
    Returns (timing, lines, plan): the Short's own timing (lines renumbered 0..n-1) and the cut list for the sound."""
    src = Timeline(src_timing, src_lines); t = 0.0; out, lines, plan = [], [], []
    for k, (i, w, pause) in enumerate(segments):
        L = src.L[i]; a = (src.word(i, w) - pre) if w else L['start'] - lead; b = L['end'] + post
        out.append(dict(i=k, src=i, t0=t, a=a, b=b, src_start=L['start'], src_end=L['end'], cofs=L.get('cofs'), word=w,
                        start=t + (L['start'] - a), end=t + (L['end'] - a)))
        lines.append(src_lines[i]); plan.append(dict(line=i, a=a, b=b, t0=t, word=w)); t += (b - a) + pause
    return dict(total=t, title=0.0, lines=out, sections={}), lines, plan
