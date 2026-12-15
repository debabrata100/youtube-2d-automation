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
    """A Short's narration as pieces of a long video's take. segments: [[line, from_word or null, pause after], ...]
    or [line, from_word, pause, until_word]: the piece then stops just before until_word (its text is cut there too).
    Returns (timing, lines, plan): the Short's own timing (lines renumbered 0..n-1) and the cut list for the sound."""
    src = Timeline(src_timing, src_lines); t = 0.0; out, lines, plan = [], [], []
    for k, seg in enumerate(segments):
        i, w, pause = seg[:3]; w2 = seg[3] if len(seg) > 3 else None
        sh = 0.0
        if w and '@' in w: w, sh = w.split('@')[0], float(w.split('@')[1])      # 'word@-0.1': start that much earlier/later
        L = src.L[i]; a = (src.word(i, w) - pre + sh) if w else L['start'] - lead
        ln = src_lines[i]; end = L['end']
        if w2:                                            # stop before a word: cut in the pause before it (alignment
            ci = ln['text'].index(w2); end = src.word(i, w2) - .3; ln = dict(ln, text=ln['text'][:ci].rstrip())   # onsets can run early)
        b = end + (post if not w2 else 0.0)
        out.append(dict(i=k, src=i, t0=t, a=a, b=b, src_start=L['start'], src_end=end, cofs=L.get('cofs'), word=w,
                        start=t + (L['start'] - a), end=t + (end - a)))
        lines.append(ln); plan.append(dict(line=i, a=a, b=b, t0=t, word=w)); t += (b - a) + pause
    return dict(total=t, title=0.0, lines=out, sections={}), lines, plan



def estimate(lines, cps=12.5, lead=0.4):
    """Scratch timing before any narration exists: each line lasts len(text)/cps seconds (our narrator reads ~12.5
    characters/s), then its pause. Lets a video be laid out and checked as stills before the paid take."""
    t = lead; out = []; secs = {}
    for i, ln in enumerate(lines):
        d = len(ln['text']) / cps; out.append(dict(i=i, sec=ln.get('section', 'main'), mark=ln.get('mark'), start=round(t, 3), end=round(t + d, 3)))
        secs.setdefault(out[-1]['sec'], [t, None]); t += d + ln.get('pause', 0.0)
    keys = list(secs)
    for k, n in zip(keys, keys[1:] + [None]): secs[k][1] = secs[n][0] if n else t
    return dict(total=round(t, 3), title=0.0, lines=out, sections=secs, estimated=True)


def from_take(meta, lines, lead=0.0, tail=0.6, fps=30):
    """Timing for a Short (or film) with its own narration take: each line located in the take's character alignment
    (ElevenLabs narration-metadata.json, dict or path), with per-character offsets (cofs) for exact word anchors.
    lead: where the take starts on the film's clock; tail: hold after the last word (the loop or end beat)."""
    import json as _j, math as _m
    M = _j.load(open(meta)) if isinstance(meta, str) else meta; A = M['alignment']
    text = ''.join(A['characters']); st, en = A['character_start_times_seconds'], A['character_end_times_seconds']
    out, secs, pos = [], {}, 0
    for i, ln in enumerate(lines):
        t = ln['text'] if isinstance(ln, dict) else ln[1]; k = text.find(t, pos)
        if k < 0: raise ValueError(f'line {i} not found in the take: {t!r}')
        pos = k + len(t); s0 = st[k] + lead
        out.append(dict(i=i, sec=ln.get('section', 'main') if isinstance(ln, dict) else ln[0], start=round(s0, 3),
                        end=round(en[k + len(t) - 1] + lead, 3), cofs=[round(st[k + j] - st[k], 3) for j in range(len(t))]))
        secs.setdefault(out[-1]['sec'], [s0, None])
    total = _m.ceil((en[-1] + lead + tail) * fps) / fps
    keys = list(secs)
    for a, b in zip(keys, keys[1:] + [None]): secs[a][1] = secs[b][0] if b else total
    return dict(total=round(total, 4), title=0.0, lines=out, sections=secs, voice_end=round(en[-1] + lead, 3), lead=lead)
