"""Real-sky kit, timing: word starts from a narration take (ElevenLabs or scratch metadata) -> timing JSON for a
renderer, frame-exact length, and a whole-sentence SRT (whole sentences keep YouTube's auto-dub clean).

  python3 scripts/realsky/timing.py TAKE_DIR MARKS.json OUT_TIMING.json [--srt OUT.srt]

MARKS.json maps names to words (optionally the n-th occurrence): {"except_": "Except", "trillion": "trillion",
"b3": "Guess", "second_moon": ["Moon", 2]}. Output adds end_voice and total (voice end + 0.45 s, rounded up to
whole frames). Use total as the story length: the plan's TOTAL = total - 0.3.
"""
import json, math, re, sys

FPS = 30

def load(take_dir):
    m = json.load(open(f'{take_dir}/audio/narration-metadata.json'))
    a = m['alignment']
    return ''.join(a['characters']), a['character_start_times_seconds'], a['character_end_times_seconds']

def find(text, word, n=1):
    i = -1
    for _ in range(n):
        i = text.find(word, i + 1)
        if i < 0: raise SystemExit(f'"{word}" (#{n}) not in the take text')
    return i

def timing(take_dir, marks, tail=0.45):
    text, st, en = load(take_dir)
    T = {}
    for k, w in marks.items():
        word, n = (w, 1) if isinstance(w, str) else (w[0], w[1])
        T[k] = round(st[find(text, word, n)], 2)
    T['end_voice'] = round(en[-1], 2)
    T['total'] = math.ceil((T['end_voice'] + tail) * FPS) / FPS
    return T

def srt(take_dir, path, hold=0.3, end_limit=None):
    text, st, en = load(take_dir)
    cues = []
    for sm in re.finditer(r'[^.?!]+[.?!]', text):
        a, b = sm.start(), sm.end() - 1
        while text[a] == ' ': a += 1
        cues.append([st[a], en[b], text[a:b + 1]])
    for i in range(len(cues) - 1): cues[i][1] = min(cues[i + 1][0] - 0.02, cues[i][1] + hold)
    cues[-1][1] = cues[-1][1] + hold if end_limit is None else min(end_limit, cues[-1][1] + hold)
    def ts(x):
        ms = int(round(x * 1000)); return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'
    open(path, 'w').write('\n'.join(f'{i + 1}\n{ts(a)} --> {ts(b)}\n{t}\n' for i, (a, b, t) in enumerate(cues)))
    return len(cues)

if __name__ == '__main__':
    take, marks, out = sys.argv[1:4]
    T = timing(take, json.load(open(marks)))
    json.dump(T, open(out, 'w'), indent=1); print(json.dumps(T))
    if '--srt' in sys.argv:
        p = sys.argv[sys.argv.index('--srt') + 1]; print('srt cues', srt(take, p, end_limit=T['total'] - 0.05))
