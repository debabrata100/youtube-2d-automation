"""Captions (.srt) for long video 1 from the final timing JSON: whole sentences, timed from the narration alignment.

python3 scripts/lv1/captions.py TIMING.json OUT.srt
A cue is one sentence (long sentences split at a comma or dash), at most 2 lines of about 42 characters.
"""
import json, re, sys, textwrap

sys.path.insert(0, __import__('os').path.dirname(__file__))
from full_lines import LINES

MAX = 84

def pieces(txt):
    out = []
    for s in re.findall(r'[^.?!]+[.?!]*\s*', txt):
        s = s.strip()
        while len(s) > MAX:
            cut = max((m.end() for m in re.finditer(r'[,–—:;] ', s[:MAX])), default=0) or s.rfind(' ', 0, MAX) + 1
            out.append(s[:cut].strip()); s = s[cut:].strip()
        if s: out.append(s)
    return out

def stamp(t):
    ms = int(round(t * 1000)); return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'

def main(timing, out):
    T = json.load(open(timing)); cues = []
    for L in T['lines']:
        txt = LINES[L['i']][1]; cofs = L.get('cofs'); pos = 0; ps = pieces(txt)
        for j, p in enumerate(ps):
            k = txt.find(p, pos); pos = k + len(p)
            a = L['start'] + (cofs[min(k, len(cofs) - 1)] if cofs else (L['end'] - L['start']) * k / len(txt))
            cues.append([a, None, p])
        for j in range(len(cues) - len(ps), len(cues) - 1): cues[j][1] = cues[j + 1][0] - 0.02
        cues[-1][1] = L['end'] + 0.15
    with open(out, 'w') as f:
        for n, (a, b, p) in enumerate(cues, 1):
            f.write(f'{n}\n{stamp(a)} --> {stamp(b)}\n' + '\n'.join(textwrap.wrap(p, 42)) + '\n\n')
    print(len(cues), 'cues ->', out)

if __name__ == '__main__': main(*sys.argv[1:3])
