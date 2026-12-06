"""Frame-0 gate for Shorts (Shorts rule checklist v2, 5 Dec 2026). Fails when the opening breaks the rules that decide
"stayed to watch":
  1. the first caption fades in (caption style fadeInFrames must be 0),
  2. nothing moves in the first 0.5 s (some layer track must change within frames 0-15),
  3. labels, notes or the brand tag are visible before 2 s (allowed: ids listed with --allow, e.g. a year ticker or a
     fixed question bar, which are part of the promise).

Usage: python3 scripts/audit-shorts-open.py storyboards/<id>.json config/caption-styles/<style>.json [--allow year-,bar-]
Exit 1 on failure (use it before preview stills and before any render).
"""
import json, sys

argv = sys.argv[1:]
allow = []
if '--allow' in argv:
    i = argv.index('--allow'); allow = argv[i + 1].split(','); argv = argv[:i] + argv[i + 2:]
args = argv
if len(args) != 2: sys.exit(__doc__)
board = json.load(open(args[0])); style = json.load(open(args[1]))
fps = board['format']['fps']; TWO = 2 * fps; HALF = fps // 2
fails, notes = [], []


def val(track, f):
    if not isinstance(track, list): return track
    ks = sorted([k for k in track if isinstance(k.get('frame'), (int, float))], key=lambda k: k['frame'])   # word anchors resolve at prepare; skip them
    if not ks: return track[0]['value']
    if f <= ks[0]['frame']: return ks[0]['value']
    for a, b in zip(ks, ks[1:]):
        if a['frame'] <= f <= b['frame']:
            t = (f - a['frame']) / max(1, b['frame'] - a['frame']); return a['value'] + (b['value'] - a['value']) * t
    return ks[-1]['value']


def allowed(i): return any(i.startswith(p) for p in allow)


if style.get('fadeInFrames', 3) != 0: fails.append(f"caption style fades in over {style.get('fadeInFrames', 3)} frames; set fadeInFrames 0")

groups = {g['id']: g for g in board.get('groups', [])}
first = board['scenes'][0]
fg = [groups[gid] for gid in ([first.get('group')] if first.get('group') else first.get('groups', [])) if gid in groups] or \
     [g for g in board['groups'] if g['id'] != 'backdrop'][:1]
moving = False
for g in fg:
    for L in g.get('layers', []):
        for k in ('x', 'y', 'scale', 'rotate', 'opacity'):
            tr = L.get(k)
            if isinstance(tr, list) and len(tr) > 1 and abs(val(tr, 0) - val(tr, HALF)) > 1e-3: moving = True
if first.get('camera') and first['camera'].get('preset'): moving = True
if not moving: fails.append('nothing moves in the first 0.5 s of the first scene (add a push-in, drift or rising subject)')

# visible text before 2 s
for g in board.get('groups', []):
    for a in g.get('annotations', []):
        if allowed(a['id']): continue
        op = a.get('opacity'); start = a.get('frame', a.get('start', 0)) or 0
        vis = [f for f in range(0, TWO) if (val(op, f) if op is not None else 1) > .05 and f >= start]
        if vis and g['id'] == 'backdrop': fails.append(f"annotation '{a['id']}' visible from frame {vis[0]} (< {TWO})")
for g in fg:
    for a in g.get('annotations', []):
        if allowed(a['id']): continue
        start = a.get('frame', a.get('start', 0)) or 0
        if start < TWO: fails.append(f"note '{a['id']}' appears at frame {start} in the first scene (< {TWO})")
    for L in g.get('layers', []):
        k = L.get('kit', {})
        if k.get('item') in ('bigword',) and not allowed(L['id']):
            op = L.get('opacity')
            if op is None or val(op, 0) > .05: fails.append(f"word '{L['id']}' visible at frame 0 (allow it with --allow if it is the promise)")

print(json.dumps({'storyboard': args[0], 'pass': not fails, 'failures': fails}, indent=1))
sys.exit(1 if fails else 0)
