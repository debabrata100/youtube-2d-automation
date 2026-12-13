"""Text outputs from the spec + timing: captions (SRT), the YouTube description (hook, chapters, sources, credits),
and the final master (picture + mix, loudness-normalised to -14 LUFS).

Spec "notes": {hook, chapters [[anchor, title]], sources [..], credits [..], hashtags, footer?}
Captions are whole sentences (long ones split at a comma or dash), at most 2 lines of ~42 characters, timed from the
narration's character alignment, so auto-translation and auto-dubbing get clean sentences.
"""
import os, re, sys, json, textwrap, subprocess
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from longform.film import rpath
from longform.timeline import Timeline

MAX = 84


def _load(spec, timing=None):
    S = json.load(open(spec)); T = json.load(open(timing or os.environ.get('LONGFORM_TIMING') or rpath(S['timing'])))
    return S, T, Timeline(T, S['lines'])


# ------------------------------------------------------------------ captions
def fits(s): return len(textwrap.wrap(s, 42)) <= 2


def pieces(txt):
    """Sentences; a sentence that won't fit 2 caption lines is split at the last comma/dash that leaves a first part
    that fits, else at the last space that does."""
    out = []
    for s in re.findall(r'[^.?!]+[.?!]*\s*', txt):
        s = s.strip()
        while not fits(s):
            cuts = [m.end() for m in re.finditer(r'[,–—:;] ', s) if fits(s[:m.end()])]
            cut = max(cuts) if cuts else max(k + 1 for k in range(len(s)) if s[k] == ' ' and fits(s[:k]))
            out.append(s[:cut].strip()); s = s[cut:].strip()
        if s: out.append(s)
    return out


def stamp(t):
    ms = int(round(t * 1000)); return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'


def caption_cues(S, T):
    cues = []
    for L in T['lines']:
        txt = S['lines'][L['i']]['text']; cofs = L.get('cofs'); pos = 0; ps = pieces(txt)
        for p in ps:
            k = txt.find(p, pos); pos = k + len(p)
            a = L['start'] + (cofs[min(k, len(cofs) - 1)] if cofs else (L['end'] - L['start']) * k / len(txt))
            cues.append([a, None, p])
        for j in range(len(cues) - len(ps), len(cues) - 1): cues[j][1] = cues[j + 1][0] - 0.02
        cues[-1][1] = L['end'] + 0.15
    return cues


def captions(spec, out, timing=None):
    S, T, _ = _load(spec, timing); cues = caption_cues(S, T)
    with open(out, 'w') as f:
        for n, (a, b, p) in enumerate(cues, 1):
            f.write(f'{n}\n{stamp(a)} --> {stamp(b)}\n' + '\n'.join(textwrap.wrap(p, 42)) + '\n\n')
    print(len(cues), 'cues ->', out)


# ------------------------------------------------------------------ description
def mmss(t): t = int(t); return f'{t // 60}:{t % 60:02d}'


def chapters(S, tl):
    """[(seconds, title)] from the spec's chapter anchors (floored to whole seconds, as YouTube reads them)."""
    return [(int(tl.at(a)), name) for a, name in S.get('notes', {}).get('chapters', [])]


def description(S, tl):
    N = S.get('notes', {}); out = [N.get('hook', '').strip(), '']
    ch = chapters(S, tl)
    if ch: out += [f'{mmss(t)} {name}' for t, name in ch] + ['']
    if N.get('sources'): out += ['Science sources'] + [f'- {s}' for s in N['sources']] + ['']
    if N.get('credits'): out += [N.get('credits_title', 'Image and video credits')] + [f'- {c}' for c in N['credits']] + ['']
    if N.get('hashtags'): out += [N['hashtags']]
    if N.get('footer'): out += ['', N['footer']]
    return '\n'.join(out).strip() + '\n'


def notes(spec, out, timing=None):
    S, T, tl = _load(spec, timing)
    txt = f"# {S.get('title', '')}\n\n## Description\n\n" + description(S, tl)
    open(out, 'w').write(txt); print('wrote', out)


# ------------------------------------------------------------------ master
def master(video, mix, out, lufs=-14.0, tp=-1.5, lra=11):
    """Mux picture + mix with two-pass linear loudness normalisation (no pumping): measure, then apply."""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', mix, '-af', f'loudnorm=I={lufs}:TP={tp}:LRA={lra}:print_format=json', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    m = json.loads(r[r.rfind('{'):r.rfind('}') + 1])
    af = (f"loudnorm=I={lufs}:TP={tp}:LRA={lra}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', video, '-i', mix, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-af', af,
                    '-ar', '48000', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', out], check=True)
    print('wrote', out)
